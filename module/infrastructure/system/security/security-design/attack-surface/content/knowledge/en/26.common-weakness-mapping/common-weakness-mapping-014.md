# Business logic abuse

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Common weakness mapping**. Bài học hướng dẫn cách nhận diện việc lạm dụng quy tắc nghiệp vụ, trình tự quy trình và các điều kiện vận hành của ứng dụng. Một endpoint có thể xác thực và kiểm tra đầu vào đúng định dạng nhưng vẫn cho phép người dùng tạo ra kết quả mà nghiệp vụ không mong muốn. Vì vậy, cần mô hình hóa các bất biến nghiệp vụ, kiểm soát trạng thái ở phía máy chủ và kiểm thử cả những chuỗi thao tác hợp lệ về mặt kỹ thuật nhưng bị sử dụng sai mục đích.

## 1. Business logic abuse là gì?

**Business logic abuse** là việc lợi dụng cách ứng dụng thực hiện quy tắc, điều kiện, giới hạn hoặc quy trình nghiệp vụ để đạt lợi ích trái phép, gây thiệt hại hoặc làm sai lệch trạng thái hệ thống. Kẻ tấn công có thể sử dụng chức năng hợp lệ theo cách mà nhà thiết kế không dự kiến: gọi thao tác sai thứ tự, lặp thao tác, thay đổi tham số, kết hợp nhiều tính năng hoặc khai thác khoảng thời gian giữa hai lần kiểm tra.

Khác với lỗi cú pháp hay injection, request lạm dụng nghiệp vụ có thể hoàn toàn hợp lệ về HTTP, JSON, kiểu dữ liệu và credential. Ví dụ, API nhận một mã coupon hợp lệ, xác thực người dùng thành công và trả HTTP 200, nhưng hệ thống cho phép áp dụng cùng coupon nhiều lần bằng cách gửi đồng thời nhiều request.

Các mục tiêu thường bị lạm dụng gồm:

- Giá, chiết khấu, phí, số dư, hạn mức và số lượng hàng.
- Coupon, điểm thưởng, referral, credit, quà tặng và chương trình dùng thử.
- Quy trình đăng ký, xác minh danh tính, phê duyệt và cấp quyền.
- Chuyển tiền, thanh toán, hoàn tiền, hủy đơn và giao hàng.
- Quyền sở hữu tài nguyên, trạng thái tài khoản và thao tác quản trị.
- Hạn mức API, quota, tài nguyên miễn phí và quy trình tính phí.

Business logic abuse có thể xuất phát từ người dùng bình thường, tài khoản bị chiếm, đối tác tích hợp hoặc nhân viên có quyền nội bộ. Phân tích cần xem xét cả thao tác đơn lẻ và chuỗi hành động qua nhiều endpoint.

## 2. Nhận diện các mẫu lạm dụng phổ biến

| Mẫu lạm dụng | Cách thực hiện | Hậu quả |
|---|---|---|
| Thay đổi giá trị | Sửa giá, phí, số lượng hoặc mức chiết khấu trong request | Mất doanh thu hoặc sai lệch số dư |
| Bỏ qua thứ tự | Gọi bước hoàn tất trước khi xác minh hoặc phê duyệt | Quy trình được hoàn thành khi chưa đủ điều kiện |
| Replay thao tác | Gửi lại request nhận thưởng, hoàn tiền hoặc tạo giao dịch | Phát sinh lợi ích hoặc side effect nhiều lần |
| Race condition | Gửi đồng thời nhiều request dựa trên cùng số dư hoặc hạn mức | Double spending, vượt quota hoặc cấp thưởng trùng |
| Lạm dụng coupon/referral | Kết hợp tài khoản, thiết bị hoặc mã giới thiệu để nhận ưu đãi nhiều lần | Chi phí khuyến mãi vượt dự kiến |
| Sửa trạng thái | Gửi trường `approved`, `paid`, `verified` hoặc `role` do client kiểm soát | Bỏ qua bước kiểm tra hoặc nâng quyền |
| Lạm dụng hoàn tiền | Hủy, trả hàng và yêu cầu hoàn tiền theo chuỗi không được kiểm soát | Hoàn tiền vượt giá trị đã thanh toán |
| Lạm dụng tài nguyên | Tạo nhiều tài khoản, job hoặc yêu cầu tốn kém trong giới hạn từng request | Cạn tài nguyên hoặc chi phí vận hành tăng |
| Lạm dụng nhiều tính năng | Kết hợp API riêng lẻ hợp lệ để đạt kết quả trái quy tắc | Vượt qua kiểm soát phân tán giữa nhiều dịch vụ |

Một giới hạn có thể đúng khi xét từng request nhưng sai khi xét tổng thể. Ví dụ, API cho phép rút tối đa 1 triệu đồng mỗi lần; nếu không có hạn mức tổng theo ngày và kiểm soát đồng thời, người dùng có thể gửi nhiều lệnh để rút vượt số tiền được phép.

## 3. Mô hình hóa quy tắc và bất biến nghiệp vụ

Để phát hiện lạm dụng, trước tiên cần mô tả trạng thái hợp lệ và điều kiện chuyển trạng thái. Với mỗi nghiệp vụ quan trọng, xác định:

- **Actor:** ai có thể bắt đầu hoặc phê duyệt thao tác?
- **Asset:** tiền, hàng tồn kho, điểm thưởng, dữ liệu, quyền hoặc dịch vụ nào bị tác động?
- **Precondition:** điều kiện nào phải đúng trước khi thao tác?
- **Action:** thao tác nào được phép thực hiện?
- **Invariant:** điều kiện nào phải luôn đúng sau mọi thao tác?
- **Limit:** giới hạn theo người dùng, tenant, thời gian, thiết bị hoặc tổng hệ thống là gì?
- **Evidence:** hệ thống ghi nhận gì để đối soát và điều tra?

Ví dụ bất biến cho đơn hàng:

1. Tổng tiền được tính từ giá và quy tắc khuyến mãi do server quản lý.
2. Đơn hàng chỉ chuyển sang `PAID` khi có bằng chứng thanh toán hợp lệ.
3. Đơn đã hoàn tiền toàn bộ không thể tiếp tục hoàn tiền thêm.
4. Số lượng hàng đã giữ hoặc xuất kho không được vượt tồn kho khả dụng theo quy tắc đã định.
5. Một mã coupon chỉ được sử dụng theo số lần và phạm vi được phê duyệt.

Các bất biến cần được thực thi ở lớp nghiệp vụ và bảo vệ bằng transaction hoặc cập nhật nguyên tử khi có truy cập đồng thời. Chỉ kiểm tra ở giao diện hoặc gateway không đủ vì nhiều endpoint có thể cùng thay đổi một tài sản.

## 4. Phân tích workflow và state transition

Hãy mô hình hóa quy trình như một máy trạng thái. Mỗi trạng thái có các hành động hợp lệ và điều kiện chuyển tiếp cụ thể. Ví dụ quy trình đơn hàng:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submit và kiểm tra đơn
    PENDING_PAYMENT --> PAID: xác minh thanh toán
    PENDING_PAYMENT --> CANCELLED: hủy hợp lệ
    PAID --> FULFILLING: tạo yêu cầu xử lý
    FULFILLING --> COMPLETED: xác nhận giao hàng
    PAID --> REFUND_PENDING: yêu cầu hoàn tiền hợp lệ
    REFUND_PENDING --> REFUNDED: xác nhận hoàn tiền
    CANCELLED --> [*]
    COMPLETED --> [*]
    REFUNDED --> [*]
```

Sơ đồ chỉ là ví dụ. Quy trình thật có thể có trạng thái giao hàng, hoàn tiền một phần, tranh chấp hoặc xử lý thủ công. Điều quan trọng là không cho phép client tự chọn trạng thái tiếp theo. Server phải xác định trạng thái hiện tại từ nguồn dữ liệu có thẩm quyền, kiểm tra quyền của actor và điều kiện chuyển tiếp.

Với mỗi endpoint, lập bảng chuyển trạng thái:

| Trạng thái hiện tại | Hành động | Điều kiện | Trạng thái tiếp theo |
|---|---|---|---|
| DRAFT | Submit | Đơn hợp lệ, hàng có thể giữ | PENDING_PAYMENT |
| PENDING_PAYMENT | Confirm payment | Kết quả thanh toán được xác minh | PAID |
| PENDING_PAYMENT | Cancel | Chưa thanh toán và chính sách cho phép | CANCELLED |
| PAID | Request refund | Quyền phù hợp, số tiền còn có thể hoàn | REFUND_PENDING |
| REFUND_PENDING | Confirm refund | Nhà cung cấp xác nhận giao dịch hoàn | REFUNDED |

Từ chối chuyển trạng thái không hợp lệ với phản hồi phù hợp và ghi nhận sự kiện. Không dựa vào việc nút giao diện bị ẩn hoặc client chỉ hiển thị đúng các bước dự kiến.

## 5. Kiểm soát các giá trị và giới hạn nghiệp vụ

### Tính toán ở phía server

Client nên gửi thông tin cần thiết để yêu cầu thao tác, chẳng hạn mã sản phẩm, số lượng và địa chỉ giao hàng. Server lấy giá, phí, thuế, chiết khấu, trạng thái tồn kho và quy tắc khuyến mãi từ nguồn dữ liệu có thẩm quyền. Không tin tổng tiền, số dư, quyền hoặc trạng thái do client gửi.

### Giới hạn theo nhiều chiều

Đặt giới hạn phù hợp theo tài khoản, tenant, IP, thiết bị, phương thức thanh toán, khoảng thời gian và tổng ngân sách chiến dịch. Không chỉ giới hạn số lần gọi endpoint. Ví dụ, một coupon có thể giới hạn một lần trên mỗi tài khoản và một tổng ngân sách toàn chiến dịch; một tài khoản mới không nên tự động được coi là một người dùng mới độc lập nếu chương trình có quy tắc chống lạm dụng phù hợp.

### Quy tắc chống gửi trùng

Với thao tác tạo đơn, thanh toán, chuyển tiền, cấp thưởng hoặc hoàn tiền, dùng idempotency key hoặc định danh giao dịch duy nhất. Key cần gắn với principal và phạm vi thao tác; cùng key với payload khác phải được xử lý theo chính sách rõ ràng. Lưu kết quả đã xử lý đủ lâu để ngăn retry hoặc replay tạo tác động lặp.

### Tách quyền khởi tạo và phê duyệt

Với giao dịch hoặc thay đổi có tác động lớn, áp dụng separation of duties. Người tạo yêu cầu không nhất thiết được tự phê duyệt. Có thể cần xác thực tăng cường, phê duyệt độc lập, giới hạn theo vai trò hoặc bước kiểm tra bổ sung khi giá trị vượt ngưỡng.

## 6. Race condition và TOCTOU

**Race condition** xảy ra khi nhiều thao tác cùng đọc hoặc thay đổi trạng thái trong khoảng thời gian gần nhau và kết quả phụ thuộc vào thứ tự thực thi. **TOCTOU (time-of-check to time-of-use)** là trường hợp điều kiện được kiểm tra ở một thời điểm nhưng trạng thái thay đổi trước khi thao tác thực sự sử dụng điều kiện đó.

Ví dụ, tài khoản có 100 điểm thưởng. Hai request đồng thời cùng đọc số dư 100, mỗi request kiểm tra đủ 80 điểm, rồi cả hai cùng trừ điểm và cấp quà. Nếu thao tác không nguyên tử, người dùng có thể nhận hai phần thưởng dù chỉ có đủ điểm cho một lần.

Biện pháp kỹ thuật gồm:

- Dùng transaction để nhóm kiểm tra và cập nhật liên quan trong cùng đơn vị nguyên tử.
- Dùng row lock hoặc cơ chế optimistic concurrency với version/ETag để phát hiện cập nhật cạnh tranh.
- Dùng conditional update, ví dụ chỉ trừ điểm khi số dư hiện tại vẫn lớn hơn hoặc bằng chi phí.
- Áp dụng unique constraint cho event ID, coupon redemption hoặc giao dịch không được lặp.
- Thiết kế idempotent handler và xử lý retry có giới hạn.
- Đảm bảo side effect bên ngoài được điều phối qua outbox, saga hoặc cơ chế đối soát phù hợp.

Không nên chỉ khóa ở giao diện hoặc dùng một biến trong bộ nhớ của một instance, vì ứng dụng có thể chạy nhiều process hoặc nhiều node.

## 7. Ví dụ: lạm dụng điểm thưởng

Giả sử khách hàng có thể đổi 80 điểm lấy một voucher. Endpoint nhận `rewardId`, nhưng server phải xác định chi phí điểm từ catalog và lấy số dư từ database. Một thiết kế yếu đọc số dư, kiểm tra đủ điểm rồi cập nhật sau ở hai câu lệnh riêng biệt. Hai request đồng thời có thể cùng vượt qua kiểm tra.

Luồng xử lý an toàn cần xác minh principal, quyền đổi thưởng, trạng thái chương trình và điều kiện tài khoản. Sau đó thực hiện thao tác trừ điểm, ghi nhận redemption duy nhất và tạo voucher trong transaction hoặc một quy trình nhất quán có thể phục hồi.

```text
redeem_reward(principal, reward_id, request_key):
    reward = load_active_reward(reward_id)
    authorize(principal, "reward:redeem", reward)

    begin_transaction()
    if redemption_exists(principal.id, request_key):
        return stored_result(principal.id, request_key)

    updated = conditional_debit_points(
        account_id = principal.reward_account_id,
        amount = reward.points_cost,
        condition = "balance >= points_cost"
    )

    if not updated:
        rollback_transaction()
        return insufficient_points()

    redemption = insert_unique_redemption(
        principal_id = principal.id,
        reward_id = reward.id,
        request_key = request_key
    )
    voucher = create_voucher_for(redemption)
    commit_transaction()
    return voucher
```

Đây là pseudocode. Trong triển khai thật, cần xác định ràng buộc unique, cách lưu kết quả idempotency, transaction boundary và xử lý khi tạo voucher cần gọi dịch vụ bên ngoài. Nếu có external side effect, dùng outbox hoặc saga để tránh tình trạng đã trừ điểm nhưng chưa tạo voucher, hoặc tạo voucher nhiều lần khi retry.

## 8. Phát hiện abuse qua chuỗi hành vi

Một request đơn lẻ có thể trông bình thường. Dấu hiệu lạm dụng thường xuất hiện khi xem chuỗi hành vi trong một khoảng thời gian hoặc qua nhiều tài khoản:

- Nhiều lần thử coupon, referral hoặc hoàn tiền trong thời gian ngắn.
- Nhiều tài khoản dùng chung thiết bị, phương thức thanh toán hoặc mẫu thông tin bất thường.
- Tỷ lệ hủy, đổi trả, chargeback hoặc giao dịch thất bại tăng đột biến.
- Request chuyển trạng thái liên tục hoặc gọi endpoint theo thứ tự hiếm gặp.
- Nhiều giao dịch sát hạn mức hoặc chia nhỏ để tránh ngưỡng kiểm tra.
- Hoạt động tăng mạnh ngoài khung giờ hoặc khác xa hành vi nền của tenant.

Giám sát nên kết hợp rule nghiệp vụ, rate limit, phân tích chuỗi sự kiện và điều tra thủ công. Một tín hiệu bất thường không tự động chứng minh gian lận; cần xem bối cảnh, tránh khóa nhầm người dùng hợp lệ. Với quyết định có ảnh hưởng lớn, ghi lại lý do và bằng chứng để hỗ trợ khiếu nại.

## 9. Kiểm thử business logic abuse

Kiểm thử cần xuất phát từ quy tắc nghiệp vụ và các trạng thái, không chỉ từ danh sách endpoint. Xây dựng abuse case cho từng tài sản có giá trị và thử cả request đơn, request lặp, request đồng thời cùng chuỗi nhiều bước.

Các tình huống nên có:

1. Thay giá, phí, số lượng, số dư, trạng thái hoặc quyền trong body và xác nhận server tính lại hoặc từ chối.
2. Gọi bước sau trước bước trước, ví dụ hoàn tất đơn khi chưa thanh toán; trạng thái phải giữ nguyên.
3. Gửi lặp cùng request key và gửi cùng key với payload khác; kết quả phải theo chính sách idempotency.
4. Gửi đồng thời nhiều request đổi thưởng, dùng coupon, rút tiền hoặc đặt hàng; bất biến số dư và quota phải được giữ.
5. Thử vượt giới hạn theo tài khoản, tenant, thiết bị, chiến dịch và tổng ngân sách.
6. Thử kết hợp nhiều endpoint hợp lệ để xem có thể bỏ qua quy tắc được kiểm tra phân tán không.
7. Thu hồi quyền hoặc thay đổi trạng thái tài khoản trong lúc workflow đang chờ; xác nhận hành động tiếp theo kiểm tra đúng chính sách.
8. Thử hoàn tiền, hủy, giao hàng và hoàn tất theo thứ tự bất thường; không được tạo trạng thái mâu thuẫn.
9. Kiểm tra retry, timeout và lỗi dịch vụ ngoài để bảo đảm không mất hoặc nhân đôi side effect.
10. Xác nhận audit ghi đủ actor, giao dịch, trạng thái trước/sau và lý do từ chối.

Sau kiểm thử, đối chiếu số dư, tồn kho, tổng tiền, quota, redemption, giao dịch và trạng thái workflow. Một phản hồi HTTP thành công không đủ chứng minh nghiệp vụ đúng; cần kiểm tra kết quả cuối trong nguồn dữ liệu có thẩm quyền.

## 10. Checklist giảm thiểu business logic abuse

- [ ] Quy tắc nghiệp vụ và bất biến được mô tả rõ ràng.
- [ ] Mỗi workflow có state machine và danh sách chuyển trạng thái hợp lệ.
- [ ] Server tự tính giá, số dư, quyền, quota và trạng thái từ nguồn có thẩm quyền.
- [ ] Quyền được kiểm tra theo actor, tài nguyên, tenant và hành động.
- [ ] Giới hạn được áp dụng theo từng tài khoản và tổng thể chiến dịch/hệ thống.
- [ ] Thao tác có side effect hỗ trợ idempotency và chống replay phù hợp.
- [ ] Các cập nhật cạnh tranh được bảo vệ bằng transaction, lock hoặc conditional update.
- [ ] Tác vụ nhạy cảm có xác thực tăng cường hoặc phê duyệt độc lập khi cần.
- [ ] Retry, queue, outbox và external side effect có quy trình phục hồi.
- [ ] Có giám sát chuỗi hành vi, cảnh báo bất thường và audit có thể điều tra.
- [ ] Abuse case được kiểm thử với request lặp, đồng thời, sai thứ tự và kết hợp endpoint.
- [ ] Có quy trình rà soát quy tắc khi chương trình khuyến mãi, giá hoặc workflow thay đổi.

## Kết luận

Business logic abuse xảy ra khi ứng dụng cho phép một chuỗi thao tác tạo ra kết quả trái với quy tắc nghiệp vụ dù từng request có thể hợp lệ về kỹ thuật. Hãy mô hình hóa trạng thái và bất biến, giữ quyết định quan trọng ở phía server, xử lý thao tác đồng thời một cách nguyên tử, giới hạn lợi ích có thể nhận và kiểm thử các chuỗi hành vi bất thường. Cách tiếp cận này giúp bảo vệ tài sản, quyền và tính toàn vẹn của quy trình.
