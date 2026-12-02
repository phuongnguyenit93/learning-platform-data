# Kiểm thử phát lại OTP và xác minh đồng thời trên cùng thử thách

## 1. Bài toán an toàn phải chứng minh

OTP được gọi là “một lần” không phải vì mã trông ngẫu nhiên hay chỉ hết hạn nhanh, mà vì **một lần xác minh thành công không được cho phép tái sử dụng cùng chứng cứ** trong phạm vi mà giao thức yêu cầu. Hai request đến đồng thời, nhiều instance ứng dụng, retry từ mạng di động hoặc webhook trùng có thể vượt một kiểm tra được lập trình theo kiểu “đọc trạng thái rồi ghi trạng thái” thiếu tính nguyên tử.

Bài này hướng dẫn kiểm thử chống replay của HOTP/TOTP/OTP được phát hành cho thử thách, race condition, tiêu thụ nguyên tử, ràng buộc phiên, idempotence và ảnh hưởng của đồng hồ. Chỉ thử trong lab với tài khoản và secret giả, không thử dò mã của người thật hay tấn công dịch vụ đang vận hành.

## 2. Phân biệt hai loại tính duy nhất

**Tính duy nhất của thử thách:** OTP gửi theo email/SMS hoặc mã do máy chủ phát hành được gắn với challenge ID, tài khoản, phiên, hành động và TTL; khi đã xác minh thành công, challenge chuyển sang consumed. **Tính duy nhất của giá trị TOTP:** cùng mã TOTP có thể được sinh trong một bước thời gian cho một secret; nhiều request gửi cùng mã trong cửa sổ hợp lệ không được tự động tạo nhiều lần xác thực thành công nếu hệ thống yêu cầu chống replay theo time-step.

Với HOTP, bộ đếm được đồng bộ và tăng an toàn sau khi xác minh. Với TOTP, cần lưu dấu time-step hoặc replay state và chính sách chấp nhận lệch đồng hồ. Hai bài toán có triển khai khác nhau; không được coi TTL là cơ chế duy nhất để ngăn replay.

Một response HTTP 200 lần thứ hai do **trả lại cùng kết quả idempotent đã được tạo hợp lệ** có thể chấp nhận tùy thiết kế, nhưng không được tạo thêm token, nâng quyền hay tiêu thụ thử thách lần thứ hai. Phân biệt “duplicate transport response” với “second authentication success”.

## 3. Threat model và bất biến

Kịch bản cần thử:
- Kẻ tấn công biết OTP qua phishing gửi lại trong TTL.
- Thiết bị người dùng nhấn xác minh hai lần do mạng chậm.
- Hai API worker xác minh cùng challenge trên hai nút khác nhau.
- Retry tự động sau khi đã commit trạng thái consumed nhưng response thất lạc.
- Thời gian hệ thống lệch và cửa sổ TOTP chồng nhau.
- Phiên A gửi mã hợp lệ cho phiên B hoặc tài khoản B.
- Lỗi DB/Redis giữa bước verify và bước cấp session.

Bất biến quan trọng: **một chứng cứ chỉ tiêu thụ đúng một lần**, không cấp hai phiên độc lập chỉ từ một challenge khi policy cấm, số lần thử bị giới hạn, và việc kiểm tra phải gắn identity + purpose + session + TTL. Tính nguyên tử phải đặt ở nguồn trạng thái chung, không chỉ trong khóa tiến trình cục bộ.

## 4. Mẫu sai và mẫu đúng về trạng thái

Mẫu sai:

~~~text
record = db.find(challengeId)
if record.status == PENDING and verifyOtp(input):
    db.updateStatus(challengeId, CONSUMED)
    issueSession()
~~~

Hai request có thể cùng đọc PENDING trước khi một request ghi CONSUMED. Lock trong một server không giải quyết được khi có nhiều replica.

Một cách thiết kế chặt hơn là cập nhật có điều kiện, trong cùng transaction logic của việc chấp nhận challenge:

~~~sql
UPDATE mfa_challenge
SET status = 'CONSUMED', consumed_at = :now
WHERE id = :challenge_id
  AND user_id = :user_id
  AND session_id = :session_id
  AND purpose = :purpose
  AND status = 'PENDING'
  AND expires_at > :now;
-- Chỉ request cập nhật đúng một hàng mới được chuyển sang bước cấp quyền.
~~~

Đoạn SQL chỉ minh họa nguyên tắc compare-and-swap. Trong hệ thống thật cần xem transaction isolation, ràng buộc token/session, trạng thái lỗi một phần, cách retry idempotent và nơi lưu kết quả. Nếu DB commit thành công nhưng cấp token lỗi, phải có state machine rõ và khả năng phục hồi; không “reset consumed” theo cách tái sử dụng mã.

Với TOTP, bảng replay theo user/authenticator và time-step được chấp nhận phải cập nhật nguyên tử. Nếu cho phép bước thời gian trước/sau, cần định nghĩa chính xác bước nào đã dùng; không đơn thuần lưu “lastOTPString” dễ sai khi trùng mã ngẫu nhiên hoặc thay secret.

## 5. Thiết kế test đồng thời

Tạo fixture gồm tài khoản giả, challenge mới, mã hợp lệ đã tính trước và hai session khác nhau. Dùng barrier để hàng chục luồng đồng thời gửi request verify cùng lúc, lặp trên nhiều instance và nhiều lần khởi tạo DB sạch. Các chỉ tiêu cần kiểm tra không chỉ response code mà còn số bản ghi consumed, số token/session mới, audit event và thời điểm commit.

Ví dụ pseudocode harness:

~~~text
challenge = createChallenge(userA, sessionA, action="login")
code = testProvider.getValidCode(challenge)
barrier = Barrier(20)

results = parallel(20, () => {
    barrier.wait()
    return verify(challenge.id, userA, sessionA, code)
})

assert countNewlyGranted(results) == 1
assert db.challenge(challenge.id).status == "CONSUMED"
assert countDistinctAuthEvents(challenge.id, "new_success") == 1
assert retryWithSameProof(challenge).doesNotGrantNewSession()
~~~

Điều kiện một lần grant phù hợp cho hệ thống có policy tiêu thụ challenge một lần. Nếu API thiết kế idempotency key trả lại kết quả cũ, phải kiểm tra kết quả trùng không phát sinh quyền mới. Chạy thêm trường hợp hai request khác idempotency key.

## 6. Ma trận kiểm thử cần có

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| R01 | Cùng OTP, gửi tuần tự hai lần | Chỉ lượt đầu tiêu thụ thành công |
| R02 | Cùng challenge, 20 request song song | Một lần chuyển trạng thái PENDING → CONSUMED |
| R03 | Hai replica, cùng shared DB | Không có hai grant dù khác instance |
| R04 | Replay sau TTL | Từ chối kể cả chưa consumed |
| R05 | OTP đúng nhưng sai user | Từ chối, không làm lộ user tồn tại |
| R06 | OTP đúng nhưng sai session/action | Từ chối, challenge không bị gắn nhầm |
| R07 | User nhập sai nhiều lần | Rate limit và lock policy hoạt động nhất quán |
| R08 | DB lỗi sau verify trước grant | Fail closed, có state/evidence khôi phục an toàn |
| R09 | TOTP thời gian lệch trong cửa sổ | Chính sách skew rõ ràng, time-step đã dùng không chấp nhận lại |
| R10 | HOTP counter cũ sau sync | Không chấp nhận lại counter đã dùng |
| R11 | Callback trả trùng vì retry | Không tạo nhiều MFA-success events có quyền độc lập |
| R12 | Hai challenge khác nhau cùng user | Không tiêu thụ sai đối tượng, policy session riêng được thực thi |

Không dùng “requests đều 200” làm tiêu chí PASS. Ghi rõ số phiên được cấp và trạng thái bảo đảm sau test.

## 7. Kiểm thử TOTP và HOTP có chiều sâu

**TOTP:** kiểm tra epoch, bước thời gian và dung sai skew; giả lập hai nút lệch đồng hồ, đổi giờ hệ điều hành, restart, thời điểm sát ranh giới bước. Phải kiểm tra vừa tính hợp lệ của mã vừa tính duy nhất sau thành công. Một thời điểm không có nghĩa mọi OTP cùng số ký tự đều là cùng chứng cứ; so sánh cần bám authenticator identity và time-step.

**HOTP:** xác minh counter hiện tại, look-ahead window có giới hạn, thủ tục đồng bộ lại và xử lý hai request cùng counter. Tính duy nhất phụ thuộc cập nhật counter nguyên tử. Kiểm thử cả secret vừa rotate và secret đã thu hồi; secret cũ không được tiếp tục xác thực chỉ vì cache replica chưa cập nhật.

**OTP phát hành riêng:** nếu nhà cung cấp chuyển kênh từ SMS sang email nhưng cùng challenge, chính sách phải xác định mã cũ còn hiệu lực hay không. Không chấp nhận đồng thời mọi mã đã phát hành chỉ vì “có thể người dùng chưa nhận được”.

## 8. Kiểm thử lỗi phân tán và phục hồi

Thực hiện fault injection ở ranh giới: trước commit, sau commit trước response, sau response trước audit async, giữa replica A/B, sau cache invalidation và khi hàng đợi callback gửi trùng. Mục tiêu chứng minh:
- Nguồn sự thật về consumed được chia sẻ nhất quán.
- Cache không tạo quyết định cấp quyền trái với DB.
- Retry chỉ có thể biết kết quả cũ hoặc bắt đầu challenge mới theo policy, không hồi sinh challenge đã dùng.
- Audit có correlation ID và không ghi raw OTP hay secret.
- Rate limit phân tán không bị reset khi đổi replica.

Nếu sử dụng outbox/event-driven, kiểm tra consumer idempotence theo event/challenge ID. Thành công gửi notification không đồng nghĩa thành công xác thực.

## 9. Bằng chứng và chấp nhận

Kết quả test phải lưu thông số concurrency, số instance, cấu hình TTL/skew, DB isolation, ID fixture giả, kết quả phản hồi, số bản ghi consumed, số token được cấp, audit trace và độ trễ. Không lưu OTP thật của người dùng; mã fixture trong lab cũng chỉ giữ theo vòng đời test.

Gate PASS khi test race được chạy lặp, không có double-grant, replay ở đúng phạm vi bị từ chối, ràng buộc user/session/purpose giữ nguyên và lỗi phân tán được xử lý an toàn. Một lần test 20 luồng không đủ chứng minh tuyệt đối; nên có property-based/fuzz testing và đưa test vào CI trước thay đổi liên quan đến challenge store.

## 10. Bài tập

1. Viết state machine cho PENDING → CONSUMED/EXPIRED/REVOKED và xác định chuyển trạng thái nào chỉ được thực hiện một lần.
2. Giải thích tại sao khóa mutex trong một pod không ngăn double-consume giữa hai pod khác nhau.
3. Thiết kế test ở hai bên ranh giới 30 giây của TOTP, có skew cho phép, và phát lại time-step đã tiêu thụ.
4. Xây bảng failure mode khi transaction commit nhưng response HTTP bị mất; mô tả cơ chế retry an toàn.
5. Kiểm tra xem một lần TOTP thành công có thể vô tình nâng assurance cho hai session khác nhau không.

**Nguyên tắc nhớ:** “OTP một lần” là cam kết về quản lý trạng thái và ranh giới xác thực ở server, không phải thuộc tính của chuỗi sáu chữ số.
