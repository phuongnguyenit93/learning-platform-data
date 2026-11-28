# Không cache quyết định nhạy cảm quá lâu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao một quyết định phân quyền từng đúng có thể trở thành sai khi vai trò, quyền sở hữu, chính sách hoặc ngữ cảnh thay đổi.
- Phân biệt dữ liệu có thể cache với **quyết định cho phép hoặc từ chối truy cập**; nhận diện hành động không nên dùng lại quyết định cũ.
- Thiết kế thời hạn sống (TTL), khóa cache, cơ chế vô hiệu hóa và kiểm tra phiên bản phù hợp với rủi ro.
- Kiểm thử việc thu hồi quyền, cô lập tenant và hành vi khi cache hoặc dịch vụ phân quyền gặp lỗi.

## 1. Cache quyết định phân quyền là gì?

Trong một hệ thống, **xác thực (authentication)** xác định chủ thể là ai; **phân quyền (authorization)** quyết định chủ thể đó có được thực hiện một hành động trên tài nguyên cụ thể, trong ngữ cảnh hiện tại, hay không. Một yêu cầu phân quyền có thể được mô tả bằng:

> **Quyết định = f(chủ thể, hành động, tài nguyên, ngữ cảnh, chính sách hiện hành).**

Ví dụ, khi nhân viên An đọc báo cáo `report-42` thuộc tenant `org-a`, máy chủ có thể kiểm tra vai trò, quan hệ thành viên, quyền ở cấp báo cáo và trạng thái của tài nguyên rồi trả về `ALLOW`. Để giảm chi phí truy vấn và đánh giá chính sách, hệ thống có thể cache kết quả này, sau đó dùng lại khi gặp yêu cầu tương tự.

Vấn đề xuất hiện khi một **điều kiện làm nền tảng cho kết quả đã thay đổi** mà cache vẫn trả về `ALLOW`. Cache lúc ấy trở thành đường đi vòng qua quyết định phân quyền mới nhất, dù lần đánh giá ban đầu hoàn toàn chính xác.

### Tình huống: thu hồi quyền nhưng kết quả cũ vẫn còn

Giả sử máy chủ cache quyết định `ALLOW` cho thao tác xuất dữ liệu trong 30 phút:

| Thời điểm | Sự kiện | Kết quả nếu tái sử dụng cache không kiểm soát |
| --- | --- | --- |
| 09:00 | An còn quyền `report:export` và xuất báo cáo; kết quả `ALLOW` được lưu | Cho phép hợp lệ |
| 09:02 | Quản trị viên thu hồi vai trò có quyền xuất dữ liệu | Quyền thực tế đã thay đổi |
| 09:03 | An gọi lại API xuất dữ liệu | Cache tiếp tục trả `ALLOW`; dữ liệu vẫn bị xuất |
| 09:30 | Mục cache hết hạn; máy chủ kiểm tra lại | Lúc này mới trả `DENY` |

Khoảng trễ giữa **thu hồi quyền** và **ngừng cấp quyền thực sự** được gọi là *cửa sổ quyền cũ còn hiệu lực* (stale authorization window). TTL 30 phút khiến cửa sổ này có thể kéo dài gần 30 phút nếu hệ thống không vô hiệu hóa cache đúng lúc.

Điều cần nhớ: **JWT còn hạn, người dùng còn đăng nhập, hoặc kết quả từng là `ALLOW` không có nghĩa quyền hiện tại vẫn hợp lệ.**

## 2. Vì sao quyết định nhạy cảm nhanh chóng lỗi thời?

Một quyết định phân quyền phụ thuộc vào nhiều dữ liệu có thể biến động độc lập:

| Yếu tố thay đổi | Ví dụ | Nguy cơ khi cache `ALLOW` cũ |
| --- | --- | --- |
| Vai trò hoặc quyền của chủ thể | Gỡ quyền `user:delete`, khóa tài khoản, rời tổ chức | Tiếp tục thực hiện hành động đã bị thu hồi |
| Quan hệ với tenant | Chuyển nhân viên khỏi `org-a` | Tiếp tục xem hoặc sửa dữ liệu tenant cũ |
| Quyền ở cấp đối tượng | Thu hồi quyền chia sẻ tài liệu, thay đổi người sở hữu | Truy cập tài liệu không còn thuộc phạm vi được phép |
| Chính sách phân quyền | Triển khai chính sách bắt buộc phê duyệt hai người | Bỏ qua quy tắc vừa có hiệu lực |
| Trạng thái của tài nguyên | Hồ sơ chuyển sang `approved`, hóa đơn đã khóa | Tiếp tục sửa/xóa tài nguyên đã đóng |
| Ngữ cảnh yêu cầu | MFA vừa hết hiệu lực, phiên rủi ro cao, thiết bị mất tin cậy | Dùng quyền cấp theo ngữ cảnh cũ |

Cache `DENY` cũng có thể lỗi thời khi quyền vừa được cấp lại, gây từ chối sai và làm gián đoạn công việc. Tuy nhiên, về mặt an toàn, **`ALLOW` cũ đáng ngại hơn**, vì có thể mở ra truy cập trái phép.

### Phân biệt ba loại cache

1. **Cache dữ liệu công khai hoặc ít nhạy cảm:** có thể tối ưu theo TTL và yêu cầu nhất quán của nghiệp vụ; vẫn phải kiểm tra quyền trước khi trả dữ liệu bị bảo vệ.
2. **Cache dữ liệu phục vụ đánh giá quyền:** ví dụ danh sách role hoặc quan hệ chủ thể–tenant. Dữ liệu này có thể cache có điều kiện, nhưng phải được làm mới/vô hiệu hóa khi nguồn quyền thay đổi.
3. **Cache kết quả `ALLOW`/`DENY` cuối cùng:** rủi ro trực tiếp vì kết quả có thể bị dùng lại như một phán quyết đã hoàn tất. Cần kiểm soát nghiêm ngặt cả khóa cache, TTL và hiệu lực của các dữ liệu đầu vào.

Việc đặt cache ở API gateway, middleware, service hoặc Redis **không làm thay đổi** trách nhiệm: máy chủ thực thi hành động phải bảo đảm quyết định sử dụng vẫn hợp lệ.

## 3. Chọn chiến lược cache theo mức độ rủi ro

Không tồn tại một TTL chung an toàn cho mọi quyết định. Hãy phân loại theo thiệt hại có thể xảy ra nếu một quyết định cũ được dùng lại.

| Nhóm hành động | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Rất nhạy cảm** | Xóa tài khoản, đổi vai trò quản trị, chuyển tiền, xuất dữ liệu diện rộng, truy cập bí mật, đổi chủ sở hữu | **Không cache quyết định `ALLOW`**; kiểm tra quyền mới nhất ngay trước khi thực thi, gần hoặc trong giao dịch cập nhật |
| **Có thay đổi quyền thường xuyên** | Sửa tài liệu chia sẻ, duyệt đơn, thao tác trong tenant có thành viên thay đổi | Ưu tiên đánh giá trực tiếp; nếu bắt buộc cache thì TTL ngắn, có cơ chế vô hiệu hóa và chứng minh được giới hạn trễ thu hồi |
| **Ít rủi ro, ngữ cảnh ổn định** | Đọc metadata ít nhạy cảm với chính sách ổn định | Có thể cache ngắn hạn khi khóa đủ ngữ cảnh và có cơ chế làm mới quyền |

Các giá trị như 3–5 giây cho một số thao tác đọc ít rủi ro chỉ là **ví dụ để thử nghiệm**, không phải ngưỡng bảo mật mặc định. Hệ thống phải đặt mục tiêu cụ thể về độ trễ thu hồi quyền, đo được trong vận hành, rồi thiết kế TTL và cơ chế vô hiệu hóa để đạt mục tiêu ấy.

Một phép tính hữu ích: nếu không có vô hiệu hóa chủ động, TTL `T` tạo ra **cửa sổ tối đa xấp xỉ `T`** sau lần cache gần nhất. Trong hệ thống phân tán, độ trễ đồng bộ hay sự cố truyền sự kiện còn có thể kéo dài thời gian này; đừng coi TTL là bảo đảm thu hồi tức thời.

**Quy tắc thực hành:** nếu nghiệp vụ yêu cầu quyền bị thu hồi phải ngừng hiệu lực ngay lập tức, hãy đánh giá quyền trực tiếp tại điểm thực thi bằng dữ liệu đủ nhất quán. Không thể đạt yêu cầu ấy chỉ bằng một TTL ngắn.

## 4. Khóa cache phải đại diện đúng một quyết định

Một khóa chỉ dựa trên URL, `role`, `userId` hoặc `resourceId` là không đủ.

Ví dụ khóa sai:

~~~text
authz:GET:/reports/42
authz:editor:report-42
~~~

Hai người cùng truy cập đường dẫn có thể có quyền khác nhau; cùng một mã tài nguyên có thể xuất hiện trong các tenant khác nhau; một vai trò có thể bị giới hạn theo tài nguyên hoặc ngữ cảnh.

Khóa cache cho quyết định ít rủi ro thường cần ràng buộc đầy đủ các chiều có ảnh hưởng đến kết quả:

~~~text
authz:<tenant-id>:<subject-id>:<action>:<resource-id>:
      <membership-version>:<policy-version>:<resource-acl-version>
~~~

Trong đó:

- `tenant-id`, `subject-id`, `action`, `resource-id` là các định danh **được xác minh ở phía máy chủ**.
- `membership-version` thay đổi khi vai trò, nhóm hoặc tư cách thành viên liên quan thay đổi.
- `policy-version` thay đổi khi chính sách áp dụng được sửa hoặc triển khai.
- `resource-acl-version` thay đổi khi chủ sở hữu, ACL, quan hệ chia sẻ hoặc các thuộc tính phân quyền quan trọng của tài nguyên thay đổi.

Đây là mô hình minh họa. Trong thực tế, nếu quyền còn phụ thuộc vào trạng thái tài nguyên, phạm vi ủy quyền, vị trí, thời điểm hoặc mức độ xác thực, các yếu tố đó **cũng phải được xét đến**. Với ngữ cảnh thay đổi nhanh hoặc khó biểu diễn đầy đủ trong khóa, cách an toàn là **không cache quyết định**.

Không tin phiên bản, role hoặc tenant do client tự gửi. Phiên bản phải xuất phát từ nguồn tin cậy và được làm mới khi quyền thay đổi; ghép một phiên bản đã stale vào khóa vẫn dẫn tới kết quả sai.

## 5. TTL và vô hiệu hóa phải cùng hoạt động

TTL giúp giới hạn tuổi thọ của bản ghi, nhưng **không thay thế việc vô hiệu hóa khi quyền bị thu hồi**.

Một thiết kế có kiểm soát thường kết hợp:

1. **Cập nhật nguồn quyền trước:** khi thay đổi vai trò, thành viên tenant, ACL hoặc chính sách, lưu thay đổi vào nguồn dữ liệu có thẩm quyền.
2. **Tăng phiên bản phân quyền liên quan:** ví dụ tăng phiên bản tư cách thành viên hoặc ACL trong cùng quy trình cập nhật, theo cách bảo đảm thứ tự và tính nhất quán.
3. **Vô hiệu hóa các mục cache bị ảnh hưởng:** xóa khóa tương ứng hoặc thay đổi phiên bản khiến khóa cũ không còn được tìm lại.
4. **Giới hạn TTL kể cả khi có sự kiện:** giúp dọn dữ liệu cũ và hạn chế tác động khi một cơ chế vô hiệu hóa gặp lỗi.
5. **Quan sát và kiểm thử độ trễ thu hồi thực tế:** xác nhận yêu cầu sau khi thu hồi không tiếp tục dùng `ALLOW` cũ.

Sự kiện từ message broker hoặc pub/sub có thể giúp xóa cache nhanh hơn, nhưng sự kiện có thể đến muộn, bị gửi lặp, bị mất hoặc gặp lỗi ở một instance. Với thao tác nhạy cảm, không được đặt tính an toàn hoàn toàn vào việc tất cả instance đã nhận sự kiện xóa cache.

Khi cache phân tán, cần xem xét cả race condition: một instance có thể vừa tính `ALLOW` trên dữ liệu cũ rồi ghi lại cache đúng lúc một instance khác thu hồi quyền. Dùng **phiên bản đáng tin cậy trên khóa** giúp bản ghi cũ không còn khớp sau khi phiên bản tăng; với hành động cực kỳ nhạy cảm vẫn cần kiểm tra trực tiếp sát thời điểm ghi dữ liệu.

### Những cách “tối ưu” dễ gây lỗi

- **Stale-while-revalidate cho `ALLOW`:** cho phép thao tác dựa trên quyết định cũ rồi mới cập nhật quyền ở nền.
- **Gia hạn TTL mỗi lần cache hit:** một `ALLOW` cũ có thể tồn tại vô thời hạn nếu có nhiều yêu cầu.
- **Dùng quyền nằm trong JWT dài hạn như quyền hiện tại:** token hợp lệ về chữ ký không chứng minh vai trò chưa bị thu hồi.
- **Chỉ xóa cache trên một máy:** các instance khác vẫn trả quyết định cũ.
- **Cache kết quả theo route:** vô tình chia sẻ kết quả của người dùng hoặc tenant khác.

Các kỹ thuật trên chỉ có thể chấp nhận nếu được chứng minh phù hợp với yêu cầu nghiệp vụ cụ thể; với quyết định nhạy cảm, nên tránh.

## 6. Ví dụ thiết kế ở tầng server

Đoạn TypeScript sau minh họa việc **bỏ qua cache với hành động nhạy cảm hoặc ngữ cảnh biến động**, đồng thời dùng phiên bản quyền cho một nhóm đọc ít rủi ro. Đây là mã minh họa kiến trúc, không phải một thư viện hoàn chỉnh:

~~~ts
type Decision = "ALLOW" | "DENY";
type Risk = "low" | "medium" | "high";

type AuthzInput = {
  subjectId: string;
  tenantId: string;
  action: string;
  resourceId: string;
  risk: Risk;                // Do server phân loại, không lấy từ client
  hasVolatileContext: boolean;
};

async function authorize(input: AuthzInput): Promise<Decision> {
  // evaluateFresh phải kiểm tra role, tenant, ACL, trạng thái tài nguyên
  // và điều kiện hiện hành trên nguồn dữ liệu đủ nhất quán.
  const evaluateFresh = () => policyEngine.evaluateFresh(input);

  // Ví dụ: chỉ cân nhắc cache với thao tác ít rủi ro,
  // không phụ thuộc MFA gần đây, thời điểm, thiết bị, v.v.
  if (input.risk !== "low" || input.hasVolatileContext) {
    return evaluateFresh();
  }

  let versions;
  try {
    // Nguồn phiên bản đáng tin cậy, không được trả version cũ
    // sau khi thu hồi quyền đã hoàn tất.
    versions = await authorizationVersions.getCurrent(input);
  } catch {
    return evaluateFresh(); // Không tin cache khi không kiểm tra được version
  }

  const key = JSON.stringify([
    "authz-v1",
    input.tenantId,
    input.subjectId,
    input.action,
    input.resourceId,
    versions.membership,
    versions.policy,
    versions.resourceAcl
  ]);

  // Lỗi cache: đánh giá lại quyền; không dùng ALLOW cũ.
  const cached = await decisionCache.get(key).catch(() => null);
  if (cached === "ALLOW" || cached === "DENY") return cached;

  const decision = await evaluateFresh();
  // 5 giây chỉ là TTL minh họa cho nhóm đã được duyệt cache.
  await decisionCache.set(key, decision, 5).catch(() => undefined);
  return decision;
}
~~~

Giả định quan trọng của ví dụ: phiên bản quyền bao trùm **mọi phụ thuộc thực tế của chính sách**, được lấy từ nguồn nhất quán đủ mạnh và được cập nhật đúng lúc. Nếu không đáp ứng các giả định ấy, phải đánh giá quyền trực tiếp. Các hệ thống còn cần xử lý lỗi dịch vụ chính sách theo nguyên tắc **fail closed**: không biến lỗi hoặc timeout thành `ALLOW`.

Ở API thực hiện hành động, thực thi kết quả tại **server**, không dựa vào việc giao diện đã ẩn nút. Với thao tác đổi quyền, xuất dữ liệu lớn, duyệt giao dịch hoặc xóa tài nguyên, cần kiểm tra lại quyền ngay trước khi thực hiện; nếu quyền phụ thuộc trạng thái có thể đổi đồng thời, hãy đặt kiểm tra và cập nhật trong một giao dịch hoặc cơ chế đồng bộ phù hợp để tránh lỗi *time-of-check to time-of-use (TOCTOU)*.

### Ví dụ áp dụng cho API

Giả sử `POST /tenants/{tenantId}/reports/{reportId}/export` là thao tác xuất dữ liệu nhạy cảm:

1. Server xác thực người gọi và xác định subject, tenant từ nguồn tin cậy.
2. Server tải báo cáo đúng tenant và trạng thái hiện hành của báo cáo.
3. Server đánh giá mới quyền `report:export` trên **báo cáo cụ thể** và kiểm tra các điều kiện bắt buộc (ví dụ MFA còn hiệu lực, hạn mức, phê duyệt).
4. Nếu `DENY` hoặc thiếu điều kiện, server từ chối trước khi xếp hàng tác vụ xuất.
5. Nếu tác vụ chạy bất đồng bộ, worker thực thi phải bảo đảm quyền còn hợp lệ tại thời điểm xử lý hoặc dùng cơ chế cấp quyền/ủy quyền có phạm vi, thời hạn và chính sách thu hồi được định nghĩa rõ.

Quyền đọc danh sách báo cáo có thể có chính sách cache khác với quyền xuất toàn bộ dữ liệu. Không được suy ra quyền `report:export` từ một quyết định `report:read` đã cache.

## 7. Cần kiểm thử những gì?

Các kiểm thử quan trọng phải mô phỏng **thay đổi quyền sau khi đã có cache hit**. Chỉ kiểm thử một lần cho phép và một lần từ chối sẽ bỏ sót lỗi này.

| Tình huống kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Tạo `ALLOW`, sau đó thu hồi role liên quan và gọi lại | Tác vụ nhạy cảm lập tức bị từ chối theo yêu cầu nhất quán đã công bố |
| Tạo `ALLOW`, sau đó gỡ người dùng khỏi tenant | Không thể tiếp tục truy cập tài nguyên tenant cũ |
| Tạo `ALLOW`, sau đó đổi owner hoặc ACL đối tượng | Quyết định mới phản ánh owner/ACL hiện tại |
| Cùng resource ID nhưng tenant hoặc subject khác | Không chia sẻ nhầm quyết định giữa người dùng/tenant |
| Chính sách được cập nhật từ `ALLOW` sang `DENY` | Không tiếp tục dùng phiên bản chính sách cũ |
| Thay đổi trạng thái từ `draft` sang `approved` | Không dùng quyền sửa của trạng thái `draft` |
| Cache Redis gặp lỗi, sự kiện xóa cache thất lạc hoặc trễ | Không tự động cho phép; có đường đánh giá mới hoặc từ chối an toàn |
| Quyền vừa được cấp lại sau khi từng `DENY` | Không bị từ chối quá thời hạn cho phép do cache `DENY` lỗi thời |
| Thu hồi quyền trùng lúc nhiều instance đọc/ghi cache | Không ghi lại quyết định cũ thành kết quả còn dùng được |

Khi vận hành, có thể theo dõi tỷ lệ cache hit, độ trễ đánh giá chính sách, số lần làm mất hiệu lực cache và đặc biệt là **thời gian từ lúc thu hồi quyền thành công đến lúc mọi điểm thực thi ngừng cấp quyền**. Tối ưu tỷ lệ hit không được đánh đổi mục tiêu thu hồi quyền đã cam kết.

Trong log kiểm toán, nên lưu subject, tenant, action, resource, quyết định, phiên bản chính sách (nếu có) và nguồn quyết định (`cache` hay `fresh`). Tránh ghi token, dữ liệu bí mật hoặc thuộc tính nhạy cảm không cần thiết. Một cache hit có thể được log để truy vết, nhưng không thay thế việc kiểm tra quyền khi chính sách yêu cầu đánh giá mới.

## 8. Bài tập tình huống

Một hệ thống quản trị tài liệu dùng khóa `can-edit:{userId}:{documentId}` với TTL 15 phút. Khi người quản lý thu hồi quyền chia sẻ, hệ thống chỉ xóa cache tại API instance nhận yêu cầu. Các instance còn lại có thể vẫn trả `ALLOW`.

Hãy xác định:

1. Vì sao cache có thể cho phép sửa tài liệu sau khi quyền đã bị thu hồi?
2. Khóa cache đang thiếu những thông tin nào nếu tài liệu thuộc nhiều tenant và ACL có thể thay đổi?
3. Cần thay đổi quy trình thu hồi, invalidation và xử lý khi cache lỗi như thế nào?
4. Nếu “thu hồi quyền phải có hiệu lực ngay” là yêu cầu bắt buộc, có nên tiếp tục cache quyết định `document:edit` không?

**Gợi ý tự đối chiếu:** TTL 15 phút và xóa cache cục bộ không bảo đảm thu hồi quyền; nên xét thêm tenant, action, phiên bản thành viên/chính sách/ACL và cơ chế vô hiệu hóa xuyên instance. Nếu cần hiệu lực ngay, thực hiện kiểm tra mới trên dữ liệu đủ nhất quán tại điểm sửa tài liệu, đồng thời kiểm soát tình huống cập nhật quyền song song với yêu cầu sửa.

## 9. Ghi nhớ

**Độ nhanh của cache chỉ có giá trị khi quyết định được dùng lại vẫn đúng.** Với phân quyền, câu hỏi quan trọng không chỉ là “quyết định đã được tính bao lâu trước đó?” mà còn là “những điều kiện tạo nên quyết định ấy có còn hiệu lực không?”.

Khi quyết định liên quan đến dữ liệu nhạy cảm, thay đổi quyền, tenant, quyền sở hữu hoặc bối cảnh xác thực, hãy ưu tiên đánh giá mới ở server. Chỉ cache khi có lý do rõ ràng, khóa đủ ngữ cảnh, TTL phù hợp rủi ro, cơ chế thu hồi được kiểm chứng và hành vi lỗi không mở rộng quyền truy cập.
