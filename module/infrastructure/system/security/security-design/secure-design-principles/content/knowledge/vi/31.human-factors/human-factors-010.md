# Đánh giá usability của security control

**Đánh giá usability của security control** là hoạt động kiểm chứng xem một biện pháp bảo mật có giúp người dùng **hiểu đúng, thực hiện đúng và hoàn thành công việc hợp lệ một cách an toàn** hay không. Security control có thể rất mạnh về mặt kỹ thuật nhưng vẫn gây rủi ro nếu người dùng không hiểu khi nào phải sử dụng, thường xuyên bỏ qua cảnh báo, không thể phục hồi khi gặp lỗi hoặc tìm đường vòng để làm việc cho kịp tiến độ.

Trong chương **Human factors** của module **Secure Design Principles**, chúng ta đánh giá security control đồng thời trên hai phương diện: **hiệu quả bảo vệ** và **khả năng sử dụng**. Cách tiếp cận này phù hợp với các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công** và **đánh giá quyết định kiến trúc trước khi triển khai**.

> **Nguyên tắc trung tâm:** một security control được coi là sử dụng tốt khi người có quyền thực hiện được nhiệm vụ hợp lệ và người không có quyền vẫn bị chặn — không phải khi số lượt nhấp hoặc số cảnh báo được giảm xuống bằng mọi giá.

Ví dụ, yêu cầu xác thực đa yếu tố (MFA) khi xuất dữ liệu nhạy cảm là hợp lý. Nhưng nếu mã xác thực hết hạn trong lúc người dùng đọc hướng dẫn, nút thử lại không rõ ràng và màn hình chỉ báo `Unknown error`, nhóm hỗ trợ có thể bị yêu cầu cấp một ngoại lệ bỏ MFA. Đó là dấu hiệu thiết kế khiến **security control bị vô hiệu hóa trong vận hành**, dù kiểm tra mật mã vốn đúng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **security effectiveness** (khả năng chặn hành vi không được phép) và **usability** (hiệu quả, hiệu suất và trải nghiệm thực hiện nhiệm vụ hợp lệ).
2. Nhận diện rủi ro do người dùng hiểu sai quyền, cảnh báo, tín hiệu xác thực, thao tác phục hồi hoặc các lựa chọn cấu hình.
3. Thiết kế nghiên cứu usability dựa trên **nhiệm vụ, vai trò, thiết bị, bối cảnh và mô hình đe dọa**, thay vì chỉ hỏi người dùng có thấy giao diện “dễ dùng” không.
4. Đo tỷ lệ hoàn thành an toàn, lỗi bảo mật, thời gian, thao tác vòng tránh, khả năng phục hồi, accessibility và false positive mà không làm lộ dữ liệu nhạy cảm.
5. Đánh giá các phương án cho đăng nhập, MFA/passkey, quyền truy cập, cảnh báo bảo mật, chia sẻ dữ liệu và quy trình khẩn cấp.
6. Đề xuất thay đổi giao diện **không làm suy yếu policy phía server**, sau đó kiểm thử và theo dõi hiệu quả trong vận hành.

## 1. Usability là một phần của hiệu quả bảo mật

Một security control cần đạt ít nhất hai điều kiện:

- **Đúng chính sách:** ngăn được hành động trái phép và cho phép hành động hợp lệ khi mọi guard được đáp ứng.
- **Có thể sử dụng:** người dùng có quyền hiểu được yêu cầu, biết cách hoàn thành, nhận phản hồi và khắc phục lỗi mà không cần phá cơ chế bảo vệ.

Nếu chỉ tối ưu điều kiện đầu, hệ thống có thể tạo ra *shadow workflow*: nhân viên chuyển dữ liệu qua tài khoản cá nhân vì đường chia sẻ đã phê duyệt quá khó; người quản trị xin role `admin` lâu dài vì quyền theo tác vụ tốn quá nhiều thao tác; nhân viên viết mật khẩu lên giấy vì quy tắc đổi mật khẩu và giao diện tạo mật khẩu gây khó khăn bất hợp lý.

Nếu chỉ tối ưu điều kiện thứ hai, hệ thống có thể tự đăng nhập bằng trạng thái chưa xác thực, cho phép “bỏ qua xác minh” hoặc hiển thị lựa chọn nguy hiểm như một nút mặc định. **Ít thao tác không tự đồng nghĩa với bảo mật tốt.**

### 1.1. Ba chiều usability

| Chiều | Câu hỏi đánh giá | Ví dụ |
|---|---|---|
| **Effectiveness — hoàn thành đúng** | Người dùng có đạt mục tiêu được phép mà không vi phạm yêu cầu bảo mật không? | Quản trị viên cấp đúng role trong đúng tenant; không chọn nhầm toàn hệ thống |
| **Efficiency — công sức/thời gian** | Người dùng cần bao lâu và bao nhiêu bước, có bị buộc lặp việc không cần thiết không? | Phê duyệt yêu cầu cấp quyền ngắn hạn trong một luồng rõ ràng |
| **Satisfaction & confidence — trải nghiệm/hiểu biết** | Người dùng có hiểu kết quả, biết chuyện gì đã xảy ra và tin đúng mức vào hệ thống không? | Sau khi thu hồi phiên, giao diện cho biết phiên nào đã bị vô hiệu hóa |

Đánh giá security control cần bổ sung chiều thứ tư: **security outcome** — người dùng có hành động an toàn và policy có được thực thi hay không. Một nhiệm vụ “hoàn thành rất nhanh” nhưng cấp nhầm quyền quản trị toàn cụm là thất bại.

### 1.2. Những tín hiệu cần phân biệt

| Tín hiệu | Có thể phản ánh điều gì? | Không được kết luận vội |
|---|---|---|
| Tỷ lệ hoàn thành MFA thấp | Thiết bị không tương thích, UX khó hiểu, lỗi mạng, người dùng không đủ điều kiện | “Người dùng không quan tâm bảo mật” |
| Nhiều người nhấn bỏ qua cảnh báo | Cảnh báo quá thường xuyên, lời giải thích mơ hồ, ưu tiên sai mức độ | “Chỉ cần thêm một hộp thoại nữa” |
| Nhiều ticket xin quyền admin | Quy trình quyền tối thiểu thiếu lựa chọn đúng công việc | “Nên cấp admin mặc định” |
| Nhiều lần tải lại trang đăng nhập | Timeout hoặc lỗi xác thực chưa có đường khôi phục | “Phải tắt rate limit” |
| Lượng cảnh báo giảm sau thay đổi | Ít rủi ro hơn hoặc tín hiệu đã bị tắt/đặt ngưỡng quá cao | “Hệ thống chắc chắn an toàn hơn” |

## 2. Những chủ thể và ranh giới cần nghiên cứu

Một thiết kế có thể phù hợp với kỹ sư bảo mật nhưng gây khó cho người dùng bình thường hoặc nhân viên hỗ trợ. Cần đánh giá theo **người thực hiện nhiệm vụ và quyền thực tế của họ**, không theo một “người dùng trung bình” trừu tượng.

| Chủ thể | Nhiệm vụ liên quan bảo mật | Sai sót dễ gặp |
|---|---|---|
| Khách hàng cuối | Đăng nhập, MFA, khôi phục tài khoản, nhận biết hoạt động bất thường | Nhập mã vào màn hình giả, bỏ dở xác minh, mất quyền truy cập hợp lệ |
| Nhân viên nghiệp vụ | Chia sẻ hồ sơ, xuất dữ liệu, yêu cầu quyền | Chọn nhầm người nhận, chia sẻ quá rộng, dùng đường vòng |
| Người quản trị tenant | Cấp/thu hồi role, bật chính sách, xem audit | Chọn sai scope, giữ quyền quá lâu hoặc thu hồi nhầm |
| Kỹ sư phát triển | Sử dụng token, secret, quyền cloud, pipeline | Lưu khóa tĩnh, tăng quyền CI để tránh lỗi triển khai |
| Nhân viên hỗ trợ | Xác minh khách hàng, khôi phục tài khoản, hỗ trợ thao tác bị chặn | Vô tình bỏ bước xác minh hoặc dùng impersonation không được kiểm soát |
| On-call / ứng cứu | Khóa tài khoản, rollback, break-glass | Chọn nhầm môi trường hoặc giải pháp “mở tất cả” dưới áp lực thời gian |
| Người dùng dùng công nghệ hỗ trợ | Xác thực, đọc cảnh báo, điều hướng bằng bàn phím/screen reader | Không đọc được hướng dẫn hoặc không tiếp cận được nút xác nhận |

### 2.1. Trust boundary không được mờ đi vì giao diện dễ dùng

```mermaid
flowchart TD
    U["Người dùng / thiết bị"] --> UI["Giao diện trình bày lựa chọn"]
    UI --> API["API thực thi security control"]
    API --> ID["Xác thực danh tính"]
    API --> PDP["PDP / policy và risk context"]
    API --> DB[("Nguồn dữ liệu có thẩm quyền")]
    PDP --> DEC{"Permit theo scope và guard?"}
    DEC -->|Không| DENY["Deny + hướng dẫn khắc phục an toàn"]
    DEC -->|Có| RUN["Thực thi có kiểm tra trạng thái"]
    RUN --> LOG[("Audit event")]
```

**Giao diện chỉ giải thích và thu thập lệnh**, không phải điểm duy nhất bảo vệ hành động. Ẩn nút “Delete” không thay thế kiểm tra `delete` tại service; làm dropdown quyền rõ ràng không cho phép bỏ kiểm tra tenant ở API; thông báo MFA thành công không tự chứng minh token có đúng audience hoặc phiên còn hiệu lực.

Tại mỗi ranh giới, cần biết **dữ liệu nào tin được**: role/tenant do server xác thực, trạng thái từ kho có thẩm quyền, tín hiệu thiết bị được kiểm chứng theo chính sách, còn text/claim trong client có thể bị sửa.

## 3. Thiết lập tiêu chí trước khi mở nghiên cứu

Một cuộc đánh giá usability tốt bắt đầu bằng câu hỏi **người dùng cần làm gì một cách an toàn**, **hệ thống phải chặn gì** và **bằng chứng nào chứng minh kết quả**.

Ví dụ bài toán “cho nhân viên tải báo cáo khách hàng”:

- **Nhiệm vụ hợp lệ:** nhân viên có quyền `reports.export` chọn đúng tập dữ liệu và thời gian, hoàn tất xác thực bổ sung khi cần, nhận file trong phạm vi cho phép.
- **Điều kiện bảo mật:** không xuất dữ liệu tenant khác; không bỏ qua MFA/step-up; không cho file công khai; không cấp quyền dài hạn chỉ để tải một báo cáo.
- **Kết quả usability:** người dùng hiểu vì sao cần bước xác minh, biết phải làm gì khi mất thiết bị, nhận được thông báo file đã sẵn sàng hay bị từ chối.
- **Kết quả an toàn:** API không tạo job nếu quyền hoặc guard thiếu; lỗi không làm xuất dữ liệu; audit ghi đúng actor và scope.

### 3.1. Mẫu mục tiêu và giả thuyết

| Thành phần | Mô tả minh họa |
|---|---|
| **Vấn đề** | Nhân viên hợp lệ thường bỏ dở bước xác minh trước khi export |
| **Giả thuyết UX** | Hiển thị rõ lý do, thời hạn và cách dùng phương thức xác minh được phép sẽ giảm thao tác thất bại |
| **Giả thuyết bảo mật** | Luồng mới không tăng khả năng bỏ qua step-up và không đổi policy cấp quyền |
| **Đối tượng** | Nhân viên xuất báo cáo thường xuyên, người mới và người dùng công nghệ hỗ trợ |
| **Tiêu chí thành công** | Hoàn thành nhiệm vụ hợp lệ nhiều hơn; sai scope và bypass không tăng |
| **Guardrails** | Mọi request đều được kiểm tra server; không thu thập token/OTP thật trong nghiên cứu |

Không lựa chọn chỉ số sau khi đã thấy kết quả để tạo vẻ cải thiện. Đặt **success criteria và security guardrails trước**, đồng thời ghi rõ trường hợp nào được tính là bị lỗi do hệ thống chứ không phải do người dùng.

## 4. Mô hình đe dọa có yếu tố con người

Thiết kế security control thường đã có threat model cho API, session và data flow. Khi đánh giá usability, bổ sung **những lỗi tương tác có thể khiến phòng vệ mất tác dụng**.

| Tài sản hoặc quyết định | Hành vi khó sử dụng | Hệ quả cần đánh giá | Biện pháp cần thử |
|---|---|---|---|
| Quyền truy cập | Tên role mơ hồ; khó biết phạm vi | Cấp thừa quyền hoặc nhầm tenant | Mô tả tác động và scope trước khi lưu |
| Chia sẻ dữ liệu | Người nhận có tên giống nhau; mặc định “anyone with link” | Rò dữ liệu | Hiển thị đích, tổ chức và hiệu lực; default hạn chế |
| MFA | Hướng dẫn mơ hồ, timeout thiếu thông báo | Hỗ trợ cấp đường vòng hoặc bỏ dở | Hướng dẫn rõ, retry giới hạn, recovery an toàn |
| Cảnh báo nguy hiểm | Nhiều pop-up không phân biệt mức độ | Alert fatigue, xác nhận theo thói quen | Ưu tiên cảnh báo trọng yếu, dùng ngữ cảnh và hành động rõ |
| Khôi phục tài khoản | Người dùng không biết kênh hỗ trợ được phép | Bị lừa chuyển thông tin cho bên giả mạo | Đường khôi phục chính thức, kiểm tra danh tính ở server |
| Console quản trị | Dễ nhầm production với staging | Xóa/cấu hình sai môi trường | Dấu hiệu môi trường rõ, preview tác động, confirmation theo rủi ro |
| Lỗi hệ thống | Thông báo kỹ thuật hoặc “try again” không phân biệt | Retry sai, job trùng, người dùng tìm cách bypass | Mã lỗi rõ, trạng thái thật, idempotency và cách xử lý |

**Thành phần kỹ thuật và hành vi con người là hai lớp của cùng một mối đe dọa.** Ví dụ một màn hình “bật chia sẻ công khai” quá dễ nhấn là vấn đề UX; việc API cho phép chia sẻ công khai bất kể policy là lỗi authorization. Chỉ sửa một lớp là chưa đủ.

## 5. Phương pháp đánh giá usability

Nên phối hợp **nghiên cứu định tính, đo định lượng và kiểm tra bảo mật**. Không có một phương pháp duy nhất đủ cho mọi control.

| Phương pháp | Khi dùng | Giá trị | Điểm mù |
|---|---|---|---|
| **Heuristic review** | Trước khi triển khai hoặc khi thiết kế UI | Tìm các vấn đề rõ về nhãn, phản hồi, điều hướng, lỗi | Người review có thể quen thuật ngữ và bỏ qua khó khăn thật |
| **Cognitive walkthrough** | Đánh giá luồng nhiều bước | Kiểm tra mỗi bước người dùng có biết mục tiêu và hành động tiếp theo | Không phản ánh hoàn toàn áp lực thực tế |
| **Moderated usability test** | Prototype hoặc bản chạy thử | Quan sát hành vi, hiểu lầm, cách phục hồi, lý do bỏ dở | Mẫu ít, người quan sát có thể ảnh hưởng hành vi |
| **Unmoderated task test** | Nhiệm vụ có thể kiểm thử an toàn ở quy mô lớn | Đo tỷ lệ hoàn thành và thời gian | Khó biết nguyên nhân chính xác khi người dùng thất bại |
| **Accessibility evaluation** | Khi xây/đổi xác thực, thông báo, modal | Phát hiện vấn đề với bàn phím, screen reader, độ tương phản, thời gian | Công cụ tự động không thay kiểm thử với người dùng thật |
| **Field telemetry** | Sau rollout theo phạm vi | Tìm ma sát thực tế, lỗi theo thiết bị/luồng | Không đo được toàn bộ suy nghĩ hoặc hành động ngoài hệ thống |
| **Security validation** | Trước phát hành và sau thay đổi | Chứng minh deny/bypass/tenant isolation còn đúng | Không đo hết khả năng hiểu và dùng control |
| **Support/incident review** | Khi thấy ticket hoặc workaround lặp lại | Xác định pain point nghiêm trọng và đường vòng | Dữ liệu bị lệch vì chỉ thấy người phải liên hệ hỗ trợ |

### 5.1. Cognitive walkthrough từng bước

Giả sử người dùng cần thu hồi một phiên đăng nhập trên thiết bị lạ. Với từng bước, đánh giá:

1. Người dùng có **nhận ra phải làm gì** để bảo vệ tài khoản không?
2. Họ có **tìm thấy** lựa chọn thu hồi trong ngữ cảnh đúng không?
3. Nhãn hành động có cho họ biết **phiên nào bị thu hồi** và hệ quả hay không?
4. Sau khi nhấn, họ có nhận được **phản hồi kết quả thật** và biết có cần đổi mật khẩu hoặc xác minh lại không?
5. Nếu có lỗi mạng, họ có biết thao tác đã hoàn tất chưa, hay có nguy cơ nhấn lại hoặc bỏ cuộc?

Không hỏi đơn giản “bạn thấy khó không?”; cần quan sát người dùng **có xác định đúng tác vụ và thực hiện đúng hành động** hay không.

## 6. Thiết kế nghiên cứu theo nhiệm vụ

Một bài đánh giá hoàn chỉnh cần mô tả:

1. **Mục tiêu và đối tượng:** nhóm người nào, nhiệm vụ nào, trong điều kiện sử dụng nào.
2. **Bối cảnh:** điện thoại/desktop, mạng chậm, thời hạn, cấp quyền, mức độ quen hệ thống.
3. **Kịch bản không dẫn dắt:** mô tả điều người dùng muốn đạt, tránh nhắc chính xác nút phải bấm.
4. **Điều kiện bảo mật bất biến:** những gì luôn phải bị chặn, thông tin không được lộ.
5. **Dữ liệu thu:** trạng thái kết thúc, thời gian, lỗi, nhu cầu trợ giúp, lời giải thích tự nguyện.
6. **Phương án an toàn:** môi trường thử, dữ liệu giả, tài khoản giả, thời gian thử phù hợp; không yêu cầu nhập bí mật thật.
7. **Cách phân tích:** định nghĩa thành công, phân loại lỗi, cách phân đoạn dữ liệu và hạn chế suy luận.

### 6.1. Kịch bản tốt và kịch bản dẫn dắt

**Kịch bản dẫn dắt (tránh):** “Hãy mở Security settings, chọn Devices, bấm Revoke ở phiên thứ hai và xác nhận.” Người dùng chỉ thực hiện theo hướng dẫn, khó biết liệu giao diện có giúp họ tự khám phá đúng đường hay không.

**Kịch bản phù hợp:** “Bạn nhận được thông báo tài khoản đã đăng nhập trên một thiết bị mà mình không nhận ra. Hãy thực hiện các bước bạn cho là cần thiết để ngăn thiết bị đó tiếp tục truy cập, và cho biết khi nào bạn tin rằng thao tác đã hoàn thành.”

Người quan sát có thể ghi thời gian tìm đúng chức năng, phiên bị chọn nhầm, sự do dự trước xác nhận, sai lầm do ngôn ngữ và khả năng hiểu trạng thái sau khi thu hồi. Đánh giá thêm ở tầng kỹ thuật rằng **server đã thật sự vô hiệu hóa phiên bị chọn**.

### 6.2. Lựa chọn người tham gia

- Phản ánh nhóm người dùng thực: người mới, người có kinh nghiệm, nhân viên ở các vai trò khác nhau, người dùng mobile và công nghệ hỗ trợ.
- Tránh chỉ mời developer hoặc security engineer vì họ quen thuật ngữ và workflow nội bộ.
- Với tác vụ nhạy cảm, dùng tài khoản thử có dữ liệu giả và môi trường cô lập; không yêu cầu người tham gia tiết lộ mã MFA hoặc passkey thật.
- Thông báo mục đích, phạm vi thu thập và quyền riêng tư; không ghi màn hình, giọng nói hoặc dữ liệu cá nhân ngoài nhu cầu và sự đồng ý phù hợp.
- Đối với vấn đề accessibility, thực hiện kiểm tra tự động **và** thử nghiệm thao tác thực tế với thiết bị/công nghệ hỗ trợ thích hợp.

**Cỡ mẫu nhỏ** có thể tìm vấn đề định tính quan trọng nhưng không đủ để khẳng định một tỷ lệ thành công của toàn bộ khách hàng. Muốn kết luận định lượng, cần xác định quần thể, cỡ mẫu, thiết kế đo và khoảng bất định phù hợp.

## 7. Chỉ số đánh giá: đừng tối ưu một con số

### 7.1. Chỉ số chính

| Chỉ số | Định nghĩa đo lường | Cách hiểu |
|---|---|---|
| **Safe task completion rate** | Số lần hoàn thành đúng nhiệm vụ **và** đúng chính sách / số lần thử hợp lệ | Chỉ số chất lượng đầu ra quan trọng |
| **Task completion time** | Thời gian từ lúc bắt đầu tới trạng thái hoàn tất đáng tin | Hiệu suất; nên xem trung vị và phân bố, không chỉ trung bình |
| **Critical security error rate** | Số phiên thử gây lỗi bảo mật trọng yếu / số phiên thử có cơ hội mắc lỗi | Phát hiện chọn nhầm phạm vi hoặc bỏ qua kiểm soát |
| **Recovery success rate** | Người dùng có thể khắc phục lỗi hợp lệ mà không bypass / số lần gặp lỗi tương ứng | Đo khả năng phục hồi của người dùng |
| **Help/escalation rate** | Tỷ lệ phải nhờ trợ giúp hoặc mở ticket vì không thể hoàn thành | Chỉ báo ma sát và thiếu thông tin |
| **Abandonment rate** | Tỷ lệ rời luồng trước khi đạt mục tiêu | Phải phân loại nguyên nhân thay vì coi mọi bỏ dở là lỗi UX |
| **Warning comprehension** | Tỷ lệ giải thích đúng rủi ro và hành động được đề xuất | Quan trọng hơn tỷ lệ bấm “Tôi hiểu” |
| **Bypass/workaround rate** | Tỷ lệ dùng đường không được phê duyệt để đạt mục tiêu | Dấu hiệu control gây động lực tránh kiểm soát |
| **False positive impact** | Hành động hợp lệ bị chặn, thời gian/ticket khắc phục | Ảnh hưởng tới người dùng có quyền |
| **Authorization correctness** | Tỷ lệ test API cho đúng Permit/Deny theo policy | Guardrail bảo mật, không phải cảm nhận UX |

Ví dụ:

```text
Số nhiệm vụ hợp lệ được thử:            50
Hoàn thành đúng nhiệm vụ:               44
Trong đó hoàn thành đúng mọi guard:     41
Hoàn thành nhưng chọn nhầm phạm vi:      3

Safe task completion rate = 41 / 50 = 82%
Task completion rate thông thường = 44 / 50 = 88%
```

Các số liệu hoàn toàn **giả định để minh họa**. Nếu chỉ báo 88%, đội phát triển có thể không nhận ra ba lần thao tác thành công về UI nhưng sai scope. Tùy luồng, những sai sót này có thể phải bị backend từ chối; cần ghi tách hành vi người dùng và quyết định thực thi.

### 7.2. Các số đo hỗ trợ

- Số bước thực tế, số lần quay lại, số lần nhập lại thông tin không cần thiết.
- Thời gian nhận ra cảnh báo, hiểu hành động và tìm đường xử lý.
- Số thao tác bị từ chối do chưa có quyền, token hết hạn hoặc bảo vệ chống replay.
- Độ lệch theo thiết bị, ngôn ngữ, screen reader và điều kiện kết nối.
- Ticket support theo loại lý do, tỷ lệ ngoại lệ cấp quyền và thời gian đóng ngoại lệ.
- Tỷ lệ sử dụng recovery đúng quy trình, số tài khoản hợp lệ không thể khôi phục sau xác minh.

### 7.3. Chỉ số có thể dẫn đến tối ưu sai

- **Giảm số lần MFA** không phải mục tiêu tự thân; có thể do chính sách bảo vệ bị giảm mức độ.
- **Giảm tỷ lệ 403** có thể xuất phát từ việc mở quá rộng quyền, không phải UI tốt hơn.
- **Tăng tỷ lệ nhấn “Continue anyway”** có thể là người dùng quen phớt lờ rủi ro.
- **Giảm support ticket** có thể do người dùng bỏ cuộc hoặc đi đường không được giám sát.
- **Tăng tỉ lệ đăng nhập thành công** không được đánh đổi bằng cách bỏ kiểm tra credential, session và rate limit.

Đặt các metric UX cạnh metric bảo mật, sự cố và permission change; khi một chỉ số cải thiện nhưng guardrail xấu đi, phải xem lại quyết định.

## 8. Security UX: thiết kế để hành động đúng trở nên rõ ràng

### 8.1. Secure defaults

Lựa chọn mặc định nên **giới hạn quyền và phạm vi**. Ví dụ:

- Tệp chia sẻ mặc định chỉ người được chỉ định, không phải “ai có link”.
- Role mặc định không phải admin; quyền cao cấp theo nhu cầu và thời hạn.
- Thời hạn token/link ngắn theo rủi ro và có cách gia hạn hợp lệ được kiểm soát.
- Trường dữ liệu xuất mặc định tối thiểu, không đánh dấu sẵn tất cả trường nhạy cảm.

Secure default có tác dụng nếu người dùng **hiểu mình đang chia sẻ với ai** và có thể hoàn thành việc hợp lệ. Nếu mặc định quá hạn chế nhưng không giải thích hoặc không có đường xin quyền, người dùng có thể tìm cách truyền file ngoài hệ thống.

### 8.2. Progressive disclosure

Chỉ hiển thị lựa chọn phù hợp ở từng bước, tránh dồn một danh sách cấu hình bảo mật dài:

1. Chọn mục tiêu thực tế (ví dụ “chia sẻ cho nhóm kế toán”).
2. Cho xem chính xác nhóm/tenant và loại quyền sẽ được cấp.
3. Khi yêu cầu quyền cao, giải thích lý do, thời hạn và hậu quả.
4. Chỉ mở phần tùy chọn nâng cao cho người đủ quyền và có nhu cầu.

**Ẩn tùy chọn không phải authorization.** Backend vẫn phải chặn thao tác trái phép, kể cả khi client gọi API trực tiếp.

### 8.3. Feedback và trạng thái hệ thống

Người dùng cần phân biệt:

- Chưa gửi lệnh;
- Đang xác minh/chờ phê duyệt;
- Đã bị từ chối do quyền, policy hoặc trạng thái;
- Đã được chấp nhận nhưng đang xử lý bất đồng bộ;
- Đã hoàn thành và có hiệu lực;
- Không rõ kết quả vì mất kết nối.

Với thay đổi nhạy cảm, thông báo “Thành công” chỉ được phát khi có **bằng chứng trạng thái đã commit** hoặc điều kiện hoàn tất đã được thỏa. Nếu HTTP trả `202 Accepted`, UI phải trình bày “Đã tiếp nhận yêu cầu; chưa hoàn tất” thay vì báo “Đã xóa dữ liệu”.

## 9. Cảnh báo bảo mật: đo khả năng hiểu, không chỉ số lần nhấn

Một cảnh báo có giá trị khi người dùng trả lời được:

1. **Rủi ro là gì?** Hệ quả cụ thể nếu tiếp tục.
2. **Tôi đang thao tác trên đối tượng nào?** Tenant, file, role, thiết bị hoặc tài khoản.
3. **Hành động an toàn được đề xuất là gì?** Từ chối, kiểm tra, chọn phạm vi nhỏ hơn, yêu cầu quyền, liên hệ kênh hỗ trợ đã xác thực.
4. **Khi nào có thể tiếp tục hợp lệ?** Điều kiện, phê duyệt hoặc xác minh bổ sung nào còn thiếu.

### 9.1. Ví dụ thông điệp

| Thông điệp khó dùng | Thông điệp hữu ích hơn |
|---|---|
| “Security error 0x81” | “Không thể xác minh quyền xuất dữ liệu. File chưa được tạo. Hãy thử lại sau hoặc yêu cầu người quản trị kiểm tra quyền.” |
| “Are you sure?” | “Bạn sắp cấp quyền sửa và xóa cho 18 thành viên của nhóm Tài chính. Quyền có hiệu lực đến ngày ...” |
| “MFA failed” | “Mã không được chấp nhận hoặc đã hết hạn. Kiểm tra đồng hồ thiết bị và thử mã mới; không chia sẻ mã với người khác.” |
| “Wrong token” | “Phiên làm việc đã hết hạn. Hãy đăng nhập lại qua trang chính thức để tiếp tục.” |

Nội dung phải được điều chỉnh theo **rủi ro tiết lộ thông tin**. Với đăng nhập thất bại, không nên xác nhận tài khoản có tồn tại hay không nếu điều đó gây nguy cơ enumeration. Thông điệp có thể rõ hành động tiếp theo nhưng vẫn không tiết lộ trạng thái nội bộ vượt quyền.

### 9.2. Warning fatigue

Khi cảnh báo xuất hiện ở mọi thao tác, người dùng có thể hình thành thói quen bấm xác nhận mà không đọc. Giải pháp không phải thay tất cả bằng màu đỏ hoặc buộc gõ lại câu xác nhận dài; cần:

- Phân loại mức rủi ro và chỉ dùng **ngắt quãng mạnh** cho quyết định trọng yếu.
- Hiển thị **tác động cụ thể**: đối tượng, số lượng, người nhận, môi trường và phạm vi.
- Ngăn hành động không được phép bằng policy thay vì yêu cầu người dùng tự quyết về một rủi ro mà họ không thể đánh giá.
- Cung cấp cách sửa lựa chọn sai trước khi commit.
- Test khả năng hiểu và chọn hành động an toàn trong tình huống có áp lực thời gian.

Không coi checkbox “Tôi chấp nhận mọi rủi ro” là giải pháp bù cho authorization yếu.

## 10. Xác thực, MFA và passkey: kiểm tra toàn bộ vòng đời

Usability của xác thực không chỉ là màn hình đăng nhập. Cần nghiên cứu **đăng ký, xác thực hằng ngày, đổi thiết bị, mất thiết bị, phiên hết hạn và khôi phục tài khoản**.

### 10.1. Những kịch bản cần kiểm tra

| Kịch bản | Câu hỏi usability | Guardrail bảo mật |
|---|---|---|
| Đăng ký passkey/MFA | Người dùng hiểu thiết bị nào đang được đăng ký và vì sao không? | Không tạo phương thức xác thực trên thiết bị không được phép |
| Đăng nhập thường ngày | Có hiểu cách chọn phương thức đã đăng ký không? | Chỉ chấp nhận bằng chứng và challenge đúng phiên |
| Step-up cho action nhạy cảm | Có hiểu vì sao phải xác minh lại không? | Step-up gắn với action, resource và mức xác thực cần thiết |
| Mất thiết bị | Có tìm được recovery chính thức không? | Recovery không yếu hơn rủi ro cần bảo vệ |
| Mạng chậm | Có biết mã/challenge còn hiệu lực và có thể thử lại không? | Không tăng TTL vô hạn hay bỏ kiểm tra replay |
| Quên tài khoản/nhầm email | Có biết đường hỗ trợ hợp lệ không? | Không tiết lộ sự tồn tại tài khoản quá mức |
| Nhiều thiết bị | Có xem và thu hồi được phiên lạ không? | Server thực sự vô hiệu hóa phiên và token liên quan theo policy |

**Passkey** có thể giảm ma sát và chống một số hình thức lừa lấy thông tin đăng nhập, nhưng cần đánh giá trải nghiệm trên những thiết bị và trình duyệt người dùng thực sự sử dụng. Không ép người dùng vào đường phục hồi thiếu bảo vệ chỉ để tăng tỷ lệ đăng nhập thành công.

### 10.2. Recovery là phần của security control

Một hệ thống bảo vệ đăng nhập tốt nhưng khôi phục bằng “gọi hỗ trợ và đọc thông tin dễ đoán” có thể tạo đường vòng yếu nhất. Trong nghiên cứu usability, hãy đo người dùng có thể tìm **kênh phục hồi đáng tin**, hoàn tất các bước đã được phê duyệt và hiểu khi nào phiên cũ bị thu hồi.

Không yêu cầu người tham gia thử nghiệm tiết lộ mật khẩu, OTP hoặc mã khôi phục thật. Dùng dữ liệu giả, thiết bị giả lập hoặc môi trường kiểm thử được bảo vệ.

## 11. Quyền truy cập và thao tác quản trị: làm rõ tác động

Role/permission thường có tên kỹ thuật khó hiểu: `editor`, `owner`, `operator`, `billing-admin`. Người dùng có thể không biết role nào cho phép xóa dữ liệu hoặc xem hồ sơ tenant khác.

### 11.1. Đánh giá mô hình quyền theo nhiệm vụ

Cho người tham gia ba mục tiêu:

1. “Cho đồng nghiệp xem báo cáo nhưng **không sửa**.”
2. “Cho nhân viên vận hành restart một service trong **môi trường staging**.”
3. “Cho một nhà thầu quyền hỗ trợ **trong hai giờ** trên một dự án.”

Quan sát liệu họ chọn **quyền nhỏ nhất vẫn đáp ứng yêu cầu** hay không. Một control tốt có:

- Ngôn ngữ gắn với hành động thực tế, không buộc nhớ tên role.
- Hiển thị rõ tenant, project, môi trường, tài nguyên và thời hạn.
- Cho xem preview quyền tác động, đặc biệt quyền xóa, chia sẻ hoặc quản trị.
- Đường yêu cầu/phê duyệt quyền cao hợp lệ, có owner và thời điểm hết hạn.
- Khả năng thu hồi, xem quyền hiện có và giải thích vì sao một thao tác bị chặn.

Mọi thay đổi quyền vẫn phải được kiểm tra ở server. Một dropdown không hiển thị role admin không ngăn attacker gửi role admin trong JSON.

### 11.2. Just-in-time access và break-glass

Usability của quyền tạm thời được đánh giá ở **hai thời điểm**: lúc cần quyền và lúc hết quyền.

- Quy trình JIT có rõ lý do, người phê duyệt, phạm vi và thời hạn không?
- Người dùng có biết quyền nào đã có hiệu lực và khi nào hết hiệu lực không?
- Khi hết quyền giữa công việc, có đường gia hạn an toàn hay người dùng phải dùng tài khoản chung?
- Trong sự cố thật, on-call có thể dùng break-glass đã được phê duyệt mà không cần một hệ thống đang bị lỗi hay không?
- Sau khi dùng quyền khẩn, có audit, thu hồi và đối soát bắt buộc không?

**Rút ngắn thời gian phê duyệt bằng cách cấp admin thường trực không phải cải thiện usability an toàn.** Thay vào đó, thử thiết kế luồng yêu cầu được gợi ý đúng phạm vi, phê duyệt theo policy và tự hết hạn.

## 12. Accessibility là điều kiện để security control có thể sử dụng

Security control có thể vô tình loại trừ người dùng khi dựa vào **một cách tương tác duy nhất**: nhận biết màu, nghe âm thanh, nhìn một hình CAPTCHA, dùng thiết bị di động nhất định hoặc phản ứng trong thời gian quá ngắn.

Các trường hợp cần đánh giá:

- Điều hướng hoàn toàn bằng bàn phím và thứ tự focus khi mở modal xác minh/cảnh báo.
- Tên/nhãn/miêu tả của trường MFA, nút xác nhận, thông báo lỗi với screen reader.
- Không chỉ dùng màu đỏ/xanh để báo “An toàn/Nguy hiểm”.
- Cảnh báo và thông tin thời hạn có đủ thời gian để đọc, nhập và tương tác, đồng thời không bỏ guard hết hạn token.
- Biện pháp xác minh thay thế **được phê duyệt bảo mật**, không chuyển sang phương thức yếu mặc định chỉ vì một cơ chế không khả dụng.
- Nội dung có khả năng hiểu ở nhiều ngôn ngữ, dùng thuật ngữ nhất quán và không mơ hồ.
- Người dùng có thể phục hồi thao tác khi lỗi thiết bị/mạng mà không cần chia sẻ credential cho hỗ trợ.

Nếu sử dụng chuẩn accessibility như **WCAG** cho giao diện web, cần kiểm tra các tiêu chí thực sự áp dụng cho phiên bản và môi trường cụ thể; **không tự tuyên bố đạt chuẩn** chỉ vì đã chạy một bộ kiểm tra tự động. Đánh giá cần có thao tác thực với công nghệ hỗ trợ.

## 13. Tình huống thiết kế: step-up trước khi export dữ liệu

**Bối cảnh:** nền tảng SaaS nhiều tenant cho phép người dùng có quyền export bảng khách hàng. Với dữ liệu nhạy cảm, chính sách yêu cầu xác minh bổ sung trước khi tạo job. Phiên truy cập đã đăng nhập bình thường **không tự đồng nghĩa** đã đáp ứng yêu cầu step-up.

### 13.1. Luồng bảo vệ đề xuất

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng hợp lệ
    participant UI as Giao diện
    participant API as Export API / PEP
    participant PDP as Policy / Risk
    participant ID as Authentication Service
    participant J as Job Store + Audit
    U->>UI: Chọn dataset, scope và yêu cầu export
    UI->>API: Tạo ý định export có scope
    API->>PDP: Check principal, permission, scope và risk
    PDP-->>API: Yêu cầu step-up cho hành động này
    API-->>UI: Lý do xác minh + challenge reference
    UI-->>U: Hướng dẫn xác minh qua đường chính thức
    U->>ID: Hoàn tất phương thức đã đăng ký
    ID-->>API: Bằng chứng step-up đã được xác thực
    API->>API: Recheck quyền, tenant, scope, TTL, replay
    alt Hợp lệ và không vượt guard
        API->>J: Ghi job + audit bền vững
        J-->>API: Job ID đã tiếp nhận
        API-->>UI: ACCEPTED, chưa hoàn tất
    else Không hợp lệ hoặc hết hạn
        API-->>UI: Deny / timeout / retry có kiểm soát
    end
```

**Điều kiện kiến trúc:** UI có thể hướng dẫn rõ ràng hơn nhưng **không tự xác nhận MFA thành công**; server/IdP phải xác thực challenge, ràng buộc với phiên/hành động theo policy và ngăn replay. Sau step-up, API cần **kiểm tra lại quyền, tenant và trạng thái thực tế** vì chúng có thể thay đổi trong thời gian người dùng xác minh.

### 13.2. Những điểm cần kiểm tra với người dùng

| Bước | Quan sát usability | Điều kiện không được làm yếu |
|---|---|---|
| Chọn dữ liệu | Người dùng có nhận ra nhãn nhạy cảm và phạm vi export không? | Server giới hạn dataset/columns/rows theo quyền |
| Giới thiệu step-up | Người dùng hiểu vì sao cần xác minh lại không? | Không có nút bypass nếu policy yêu cầu |
| Chọn phương thức | Người dùng nhận ra phương thức đã đăng ký? | Chỉ cho lựa chọn thỏa chính sách |
| Xác minh | Hướng dẫn rõ, khả dụng với công nghệ hỗ trợ? | Không kéo dài hiệu lực challenge vô hạn |
| Chờ tạo job | Người dùng hiểu kết quả là ACCEPTED chứ chưa có file? | Không phát file nếu job không có quyền/guard |
| Lỗi/time-out | Biết thử lại hay liên hệ kênh chính thức? | Không tạo job trùng, không chấp nhận bằng chứng quá hạn |
| Sau hoàn tất | Biết ai có thể tải file và thời gian hết hạn? | Link/file riêng tư, reauthorization khi cần |

## 14. Ví dụ kế hoạch kiểm thử và diễn giải kết quả

### 14.1. Kế hoạch thử trên môi trường cô lập

| Trường | Thiết lập mẫu |
|---|---|
| **Đối tượng** | Nhân viên hợp lệ cần export, người mới, người có kinh nghiệm, đại diện sử dụng công nghệ hỗ trợ |
| **Nhiệm vụ** | Xuất dữ liệu trong đúng tenant sau step-up; phục hồi khi challenge hết hạn |
| **Bối cảnh** | Desktop và mobile; kết nối bình thường và chậm; dữ liệu giả |
| **Biến thể A** | Thông báo “MFA required” và lỗi chung |
| **Biến thể B** | Giải thích rõ lý do, phương thức có sẵn, thời hạn và cách xử lý lỗi |
| **Security guardrails** | Không bypass, không sai tenant, không chấp nhận challenge hết hạn hoặc đã dùng |
| **Dữ liệu thu** | Kết quả an toàn, thời gian, số retry, số lần cần hỗ trợ, khả năng giải thích kết quả |
| **Dữ liệu không thu** | Mật khẩu, OTP/passkey thật, raw token, hồ sơ khách hàng thực |

Lập phương án phân nhóm và so sánh phù hợp trước khi đo. Nếu cho cùng người thử A rồi B, **hiệu ứng học tập** có thể ảnh hưởng kết quả; cần cân bằng thứ tự hoặc thiết kế khác. Không gán người dùng vào nhóm rủi ro cao mà tự ý thay đổi chính sách bảo mật production.

### 14.2. Số liệu giả định

Giả sử hai nhóm độc lập, mỗi nhóm có 20 lần thực hiện nhiệm vụ thử nghiệm:

| Kết quả | Phương án A | Phương án B |
|---|---:|---:|
| Số lần thử hợp lệ | 20 | 20 |
| Hoàn thành nhiệm vụ **an toàn** | 13 | 18 |
| Cần trợ giúp từ người quan sát | 8 | 3 |
| Hiểu đúng khi nào file được tạo | 11 | 19 |
| Tìm cách bỏ qua xác minh | 4 | 1 |
| Lượt vượt qua policy API | 0 | 0 |

Đây là **số liệu giả định chỉ để thực hành phân tích**, không phải kết quả nghiên cứu hoặc mốc chuẩn. Tỷ lệ hoàn thành an toàn lần lượt là 65% và 90%; tuy nhiên, mẫu nhỏ, nhóm thử khác nhau và tình huống giả lập **không đủ căn cứ** để khẳng định B sẽ tăng tỷ lệ đó ngoài thực tế.

Điểm đáng phân tích là **vì sao** người dùng A cần trợ giúp, các trường hợp “bỏ qua xác minh” là tìm đường vòng, bỏ dở hay chỉ tìm nút trợ giúp, và B có làm sai lệch lựa chọn ở trường hợp cần từ chối không. Dữ liệu định tính và test API vẫn là phần bắt buộc của kết luận.

### 14.3. Quyết định thiết kế sau nghiên cứu

Một quyết định có cơ sở có thể là:

1. Chọn cách giải thích lý do step-up và bước tiếp theo rõ hơn.
2. Giữ nguyên điểm thực thi authorization và challenge validation.
3. Thêm chỉ dẫn khi challenge hết hạn, hạn mức retry và trạng thái job sau bước xác minh.
4. Kiểm thử lại trường hợp user bị thu hồi quyền **trong lúc** xác minh.
5. Chạy rollout kiểm soát với guardrail và cơ chế rollback nếu tăng lỗi/bypass.

Không rút ra kết luận “cần bỏ MFA” chỉ từ tỷ lệ hoàn thành thấp.

## 15. Mã giả: giữ authorization phía server, cải thiện phản hồi phía UI

Mã TypeScript dưới đây chỉ là **minh họa ý tưởng**. Các hàm như `authorizeAction`, `verifyStepUpProof`, `createJobAtomically` đại diện cho các dịch vụ cần được triển khai đúng giao thức và threat model.

```typescript
type ExportOutcome =
  | { status: "ACCEPTED"; jobId: string }
  | { status: "STEP_UP_REQUIRED"; challengeId: string; expiresInSeconds: number }
  | { status: "FORBIDDEN"; userMessageCode: string }
  | { status: "EXPIRED"; userMessageCode: string };

async function requestSensitiveExport(
  verifiedPrincipal: Principal,
  request: ExportRequest
): Promise<ExportOutcome> {
  const scope = validateAndResolveScopeFromServer(
    verifiedPrincipal,
    request.datasetId,
    request.filters
  );
  const access = await authorizeAction(
    verifiedPrincipal,
    "reports.export",
    scope
  );
  if (!access.allowed) {
    return {
      status: "FORBIDDEN",
      userMessageCode: "EXPORT_NOT_PERMITTED"
    };
  }

  const proof = await verifyStepUpProof({
    principal: verifiedPrincipal,
    action: "reports.export",
    resource: scope,
    challengeReference: request.challengeReference
  });

  if (proof.status === "NOT_COMPLETED") {
    return {
      status: "STEP_UP_REQUIRED",
      challengeId: proof.challengeId,
      expiresInSeconds: proof.expiresInSeconds
    };
  }
  if (proof.status !== "VERIFIED") {
    return {
      status: "EXPIRED",
      userMessageCode: "STEP_UP_RESTART_REQUIRED"
    };
  }

  // Trước commit, kiểm tra lại policy và state hiện hành.
  await requireStillAuthorized(verifiedPrincipal, scope, "reports.export");
  const job = await createJobAtomically({
    actorId: verifiedPrincipal.id,
    tenantId: verifiedPrincipal.tenantId,
    scopedDataset: scope,
    idempotencyKey: request.idempotencyKey
  });
  return { status: "ACCEPTED", jobId: job.id };
}
```

Đây **không phải mã production hoàn chỉnh**. Triển khai thật còn cần: challenge được ràng buộc an toàn với session/action/resource, chống replay, trạng thái hết hạn, xử lý cạnh tranh đồng thời, CSRF khi dùng cookie, quota, audit và không tiết lộ sự tồn tại tài nguyên ngoài quyền. Các trạng thái phản hồi **phải được kiểm chứng từ server**, không lấy từ cờ client như `mfaCompleted: true`.

### 15.1. Thông điệp có thể hành động

| Server outcome | Cách UI nên diễn giải |
|---|---|
| `STEP_UP_REQUIRED` | “Để xuất dữ liệu này, bạn cần xác minh thêm bằng một phương thức đã đăng ký.” |
| `EXPIRED` | “Yêu cầu xác minh đã hết hiệu lực. Dữ liệu chưa được xuất. Hãy bắt đầu xác minh lại.” |
| `FORBIDDEN` | “Bạn chưa có quyền xuất dữ liệu này. Hãy yêu cầu người quản trị cấp đúng phạm vi nếu công việc cần.” |
| `ACCEPTED` | “Yêu cầu xuất đã được tiếp nhận. Bạn có thể theo dõi trạng thái job tại đây.” |

Văn bản có thể thay đổi cho từng đối tượng nhưng không được tiết lộ token, chi tiết đánh giá risk engine hoặc tài nguyên không có quyền xem.

## 16. Telemetry cho usability mà không biến thành data leak

Để đo usability, không cần ghi mật khẩu, OTP, cookie hoặc bản sao màn hình chứa dữ liệu khách hàng.

### 16.1. Một event đo lường tối thiểu

```json
{
  "event_name": "security_flow.step_up.finished",
  "flow": "data_export",
  "variant": "explanation_b",
  "client_surface": "web",
  "result": "success",
  "duration_bucket": "30-60s",
  "retry_count_bucket": "1",
  "error_code": null,
  "experiment_session_id": "pseudonymous-ref"
}
```

Đây là event **minh họa**. Nếu cần theo dõi từng người tham gia, mã giả danh cũng có thể là dữ liệu có khả năng liên kết; cần consent/thông báo phù hợp, giới hạn quyền và thời gian lưu. Để chẩn đoán sự cố thật, kết hợp aggregate metric với trace/log đã giảm dữ liệu theo chính sách, không đưa raw credential vào telemetry.

### 16.2. Những gì không nên thu

- OTP, passkey material, mật khẩu, recovery code, cookie hoặc raw access token.
- Email/số điện thoại của người tham gia nếu chỉ cần đo tỷ lệ thành công.
- Nội dung hồ sơ, báo cáo, thông tin thanh toán hoặc màn hình admin không cần thiết.
- Tự động gửi bản ghi thử nghiệm cho bên thứ ba ngoài phạm vi được phê duyệt.
- Session replay mặc định trên màn hình đăng nhập, khôi phục tài khoản hoặc thao tác nhạy cảm.

### 16.3. Phân biệt telemetry với audit

Audit bắt buộc cho thao tác cấp/thu hồi quyền hoặc export nhạy cảm vẫn phải có actor, action, resource, quyết định và outcome theo hợp đồng bảo mật. Telemetry UX có thể tổng hợp và giảm dữ liệu. Không dùng **một luồng analytics lấy mẫu** để thay cho audit trail bắt buộc; không lấy lý do “cần nghiên cứu UX” để lưu bí mật ngoài mục đích.

## 17. Kiểm tra lỗi, hồi phục và tình huống áp lực

Nhiều security control hoạt động tốt trong luồng lý tưởng nhưng gây rủi ro ở các trạng thái lỗi.

| Tình huống | Câu hỏi usability | Hành vi an toàn cần giữ |
|---|---|---|
| IdP tạm không khả dụng | Người dùng có hiểu chưa xác thực được, không phải sai mật khẩu không? | Không cấp session mới khi không xác minh được |
| Request timeout sau khi gửi lệnh | Có biết việc thay đổi đã commit chưa? | API dùng idempotency/truy vấn trạng thái, không lặp side effect |
| Step-up hết hạn | Người dùng có thể bắt đầu lại dễ dàng? | Không chấp nhận challenge quá hạn |
| Người dùng bị thu hồi role trong lúc đang mở trang | UI có giải thích quyền đã thay đổi không? | Server deny theo quyền hiện hành |
| Token/cookie hết hạn | Có đường đăng nhập lại chính thức? | Không bypass hết hạn hoặc lộ session ID |
| Mất thiết bị MFA | Có recovery được phê duyệt? | Không cho hỗ trợ bỏ kiểm chứng danh tính |
| Kết nối kém | UI có phân biệt đang xử lý với thất bại? | Không tự nới policy hoặc chấp nhận retry vô hạn |
| Tình huống khẩn cấp | On-call tìm được đường quyền khẩn đúng không? | Break-glass JIT, xác thực, audit và thu hồi |
| Thiết bị dùng assistive tech | Control có thể thao tác/đọc thông báo không? | Không hạ chính sách mà cần phương thức an toàn tương đương |

**Deny by default** không nhất thiết đồng nghĩa với trải nghiệm “Access denied” rồi kết thúc. Hệ thống vẫn có thể từ chối an toàn **và** nêu đường xử lý hợp lệ, chủ thể có quyền phê duyệt, yêu cầu còn thiếu và trạng thái thực — trong giới hạn thông tin người dùng được phép biết.

## 18. Đánh giá bảo mật của chính thay đổi UX

Một đề xuất “giảm ma sát” có thể thay đổi threat model. Mỗi thay đổi phải được kiểm chứng bằng cả hành vi người dùng và test bảo mật:

| Đề xuất | Điều cần chứng minh |
|---|---|
| Rút ngắn luồng chia sẻ file | Không chuyển mặc định sang public, không bỏ kiểm tra người nhận |
| Ghi nhớ xác minh gần đây | Ràng buộc thời hạn, action/risk/session phù hợp; không tin cookie client tự khai |
| Thêm phương thức MFA khác | Phương thức được phê duyệt, không tạo đường recovery yếu hơn |
| Hướng dẫn xin quyền nhanh hơn | Quyền vẫn theo scope/tenant/time limit, có approval/audit |
| Cho người dùng xem lý do bị chặn | Không tiết lộ dữ liệu tenant khác, risk signal nhạy cảm hoặc cấu hình phòng vệ |
| Cho phép hoàn tác thay đổi | Phục hồi theo transition được định nghĩa, kiểm tra quyền và audit |
| Giảm số cảnh báo | Các quyết định nguy hiểm vẫn được chặn/xác nhận phù hợp, không biến thành hành động mặc định |

### 18.1. Guardrails khi làm A/B test

Không cố tình triển khai biến thể bỏ xác thực, bỏ authorization hoặc bỏ audit trên người dùng thật chỉ để đo thay đổi conversion. Các phương án cần đạt **mức bảo vệ tối thiểu bắt buộc như nhau**; nếu khác nhau về chính sách thì phải có đánh giá rủi ro, phê duyệt và môi trường thích hợp, không phải thử nghiệm UX thông thường.

Trong rollout, theo dõi cả tỷ lệ hoàn thành hợp lệ, 401/403/429, recovery, bypass attempts, cấp quyền quá rộng, incident và hỗ trợ. Nếu chỉ số bảo mật xấu đi, có khả năng rollback cấu hình/giao diện mà không làm sống lại quyền đã bị thu hồi.

## 19. Ma trận kiểm thử usability + security

| Ca kiểm thử | Kịch bản | Thành công về usability | Guardrail bảo mật |
|---|---|---|---|
| Người dùng mới đăng nhập | Đăng nhập bằng phương thức đã đăng ký | Hiểu bước và hoàn tất | Token/session đúng giao thức, không tiết lộ bí mật |
| MFA sai/hết hạn | Nhập mã thử giả không hợp lệ | Biết cách thử lại hợp lệ | Không chấp nhận mã cũ, giới hạn retry |
| Mất thiết bị | Không có phương thức MFA chính | Tìm được recovery đã phê duyệt | Không bỏ xác minh danh tính |
| Nhiều thiết bị | Thu hồi một session lạ | Chọn đúng phiên, hiểu kết quả | Server vô hiệu hóa session/token theo policy |
| Xin quyền xem | Nhân viên chỉ cần đọc báo cáo | Chọn đúng role hạn chế | Không thể tự cấp quyền cao ngoài policy |
| Xin quyền tạm thời | Nhà thầu làm việc hai giờ | Đặt scope và expiry đúng | Quyền tự hết hạn, audit |
| Admin nhiều tenant | Admin tenant A quản lý thành viên | Hiểu rõ đối tượng thao tác | Không cấp/sửa role tenant B |
| Chia sẻ nhạy cảm | Chia sẻ file cho nhóm cụ thể | Hiểu người nhận và thời hạn | Mặc định private, không share public tùy ý |
| Export kèm step-up | Người có quyền xuất data | Hoàn tất mà không cần đường vòng | Recheck quyền và challenge sau step-up |
| Export sai scope | User chọn dữ liệu tenant khác | Hiểu vì sao bị chặn | API deny và không tạo job |
| Cảnh báo quyền cao | Cấp quyền xóa trong production | Hiểu tác động, sửa được lựa chọn | Kiểm tra phê duyệt/scope và audit |
| Cảnh báo xuất hiện nhiều lần | Làm tác vụ lặp | Không tạo thói quen nhấn bừa | Không bỏ cảnh báo trọng yếu/guard |
| Lỗi mạng | Request timeout sau tạo job | Hiểu trạng thái không chắc chắn | Idempotency ngăn job trùng |
| Job đang xử lý | API trả 202 | Không nhầm nhận job với hoàn tất | File không phát trước khi xong |
| Role bị thu hồi | UI còn mở từ trước | Nhận thông tin cần cập nhật quyền | Backend kiểm tra quyền mới, deny |
| IdP outage | Không thể xác thực bổ sung | Có hướng dẫn và trạng thái đúng | Không tự cho phép khi thiếu bằng chứng |
| Screen reader | Modal xác minh/cảnh báo | Focus/label/thông báo đọc được | Không cần bypass xác minh |
| Bàn phím-only | Phê duyệt thay đổi quyền | Điều hướng và xác nhận được | Không có thao tác ẩn làm đổi scope |
| Mobile nhỏ | Chọn người nhận và quyền | Đọc được đầy đủ tác động | Không ẩn thông tin người nhận quan trọng |
| Khác ngôn ngữ | Cảnh báo bằng bản dịch | Hiểu đúng hậu quả | Không đổi ý nghĩa của deny/approval |
| Retry nhiều lần | Thử lại sau lỗi tạm | Biết giới hạn và cách chờ | Rate limit và replay protection còn hiệu lực |
| Support assist | Hỗ trợ người dùng quên cách xác minh | Đường hỗ trợ rõ ràng | Không yêu cầu gửi OTP/token cho nhân viên |
| Break-glass | On-call ứng cứu sự cố giả lập | Tìm được luồng quyền khẩn | Quyền giới hạn, audit, hết hạn |
| Telemetry test | Tạo lỗi với marker credential giả | Không cần thu bí mật để đo UX | Không ghi marker vào log/trace/analytics không được phép |

Các ca thử cần chạy trên **môi trường và tài khoản phù hợp**, ghi kết quả theo vai trò, thiết bị và bối cảnh. Khi một ca UI PASS nhưng backend guardrail FAIL, **toàn bộ ca không đạt**.

## 20. Quy trình đánh giá và cải tiến lặp

Một chu trình có thể tổ chức thành sáu bước:

1. **Inventory:** liệt kê security control và luồng người dùng tương ứng, người sở hữu, rủi ro và các hệ thống liên quan.
2. **Define:** đặt nhiệm vụ hợp lệ, policy bất biến, giả thuyết, metric, chỉ số bảo mật và tiêu chí pass/fail.
3. **Observe:** heuristic review, cognitive walkthrough, usability test, accessibility test và telemetry ít dữ liệu.
4. **Analyze:** phân nhóm nguyên nhân thất bại: thông điệp, scope khó hiểu, lỗi hệ thống, thiết bị không hỗ trợ, quyền thiếu, phục hồi kém.
5. **Improve:** chỉnh giao diện, hướng dẫn, cách chọn quyền, trạng thái và đường recovery; không bypass kiểm soát.
6. **Verify:** kiểm thử lại usability, authorization, race/timeout, dữ liệu telemetry và rollout theo giai đoạn.

### 20.1. Mẫu báo cáo kết quả

```yaml
# Ví dụ mẫu báo cáo nghiên cứu, không phải cấu hình production.
study:
  control: "step-up before sensitive export"
  tasks:
    - "authorized user exports permitted dataset"
    - "user recovers from expired challenge"
  methods:
    - "moderated usability test"
    - "accessibility evaluation"
    - "server-side authorization regression"
  measures:
    - "safe_task_completion_rate"
    - "completion_time_distribution"
    - "security_error_rate"
    - "help_request_rate"
    - "warning_comprehension"
  must_hold:
    - "no step-up bypass"
    - "no cross-tenant data exposure"
    - "no raw credential in telemetry"
    - "no duplicate export jobs on retry"
  caveats:
    - "test data and participants may not represent all production users"
```

Một báo cáo thực tế cần ghi rõ phát hiện có bằng chứng, độ nghiêm trọng, đối tượng bị ảnh hưởng, mức tin cậy của kết luận, chủ sở hữu sửa và kết quả kiểm thử lại. Chỉ nêu “thân thiện hơn” mà thiếu định nghĩa không đủ để quyết định thay đổi một control nhạy cảm.

## 21. Bài tập kiến trúc

**Bối cảnh:** một hệ thống quản lý tài liệu nội bộ có vai trò `viewer`, `editor` và `organization-admin`. Người dùng phàn nàn rằng rất khó chia sẻ một tài liệu cho đối tác trong 24 giờ. Bộ phận hỗ trợ thường nhận yêu cầu “cấp admin tạm” để làm việc này. Có trường hợp gửi nhầm tài liệu sang tenant khác. Bảng điều khiển đang mặc định tùy chọn “Anyone with the link” và yêu cầu xác nhận bằng modal `Are you sure?`.

Hãy thiết kế một chương trình đánh giá:

1. Xác định nhiệm vụ hợp lệ, actor, tài sản, ranh giới tin cậy, quyền và policy trước khi chọn giải pháp UI.
2. Viết ba kịch bản thử: chia sẻ cho đối tác cụ thể, chọn sai tenant và thu hồi quyền trước khi hết hạn.
3. Định nghĩa thế nào là **safe task completion**, một critical security error và một workaround không được phép.
4. Đề xuất UI cho người nhận, scope, role, expiry và xác nhận tác động; giải thích secure defaults.
5. Mô tả cách đo với người dùng mới, người có kinh nghiệm và người dùng công nghệ hỗ trợ.
6. Đề xuất test API bảo đảm việc sửa UI không cho phép bypass quyền hoặc chia sẻ ngoài policy.
7. Thiết kế telemetry đủ để đo hiệu quả mà không lưu raw document link hoặc dữ liệu tài liệu.
8. Đề xuất tiêu chí rollout/rollback nếu UX cải thiện nhưng số sự kiện chia sẻ sai tăng.

**Gợi ý:** giải pháp không phải cấp admin rộng hơn. Có thể tạo một capability chia sẻ được phê duyệt với **người nhận định danh, thời hạn hữu hạn, phạm vi tài liệu hẹp, xác minh tenant và cơ chế thu hồi rõ ràng**. UI phải thể hiện các ràng buộc đó, còn backend thực thi chính sách bất kể cách client gửi lệnh.

## 22. Checklist trước triển khai

- [ ] Đã mô tả control, threat model, nhiệm vụ hợp lệ, actor, nhóm người dùng và tác động khi control bị bypass.
- [ ] Có tiêu chí bảo mật bất biến cho phép/deny, tenant, resource, phiên, thời hạn, audit và xử lý lỗi.
- [ ] Đã thử heuristic review/cognitive walkthrough theo nhiệm vụ thật, không chỉ đánh giá mỹ thuật.
- [ ] Có người tham gia đại diện cho vai trò, mức kinh nghiệm, thiết bị và nhu cầu accessibility phù hợp.
- [ ] Kịch bản không dẫn dắt, sử dụng môi trường/dữ liệu giả; không yêu cầu nhập token, OTP hay mật khẩu thật.
- [ ] Đo **safe task completion**, thời gian, security error, recovery, trợ giúp, bỏ dở và workaround theo mẫu số rõ ràng.
- [ ] Phân biệt lỗi UI, lỗi policy, lỗi hệ thống phụ thuộc và thất bại do thiếu quyền hợp lệ.
- [ ] Thông điệp cảnh báo cụ thể, có hành động tiếp theo, không chỉ dựa màu sắc hay modal xác nhận chung.
- [ ] Secure default phù hợp, scope/đích/thời hạn được hiển thị rõ; không có mass assignment/bypass API.
- [ ] Luồng đăng nhập, MFA, step-up và recovery được kiểm thử ở trạng thái lỗi, mạng chậm và thiết bị khác nhau.
- [ ] Hỗ trợ keyboard/screen reader và phương thức xác minh an toàn phù hợp; không tự tuyên bố đạt chuẩn chỉ nhờ tool tự động.
- [ ] Phản hồi phân biệt accepted, committed, pending, failed và unknown; retry/idempotency không nhân đôi side effect.
- [ ] Telemetry đo UX có schema tối thiểu, không ghi credential/PII ngoài nhu cầu, có retention và quyền đọc.
- [ ] Thay đổi UI được kiểm thử lại ở backend authorization, state transition và audit.
- [ ] Nếu A/B test/rollout, các biến thể giữ policy tối thiểu và có security guardrails cùng điều kiện rollback.
- [ ] Có owner, mức độ nghiêm trọng của phát hiện, biện pháp sửa, kế hoạch kiểm thử lại và kết luận có giới hạn bằng chứng.

## Ghi nhớ

**Usability của security control phải được đánh giá bằng hành vi và kết quả an toàn, không chỉ bằng cảm giác tiện lợi.** Một biện pháp đúng về mật mã nhưng khó hiểu có thể tạo đường vòng, còn một giao diện mượt mà nhưng mở rộng quyền là thiết kế không an toàn. Hãy nghiên cứu nhiệm vụ thực tế, đo cả hiệu quả sử dụng và hiệu quả bảo vệ, kiểm thử trạng thái lỗi và accessibility, giữ authorization tại ranh giới tin cậy và chỉ thu telemetry tối thiểu. Thiết kế thành công giúp **người dùng hợp lệ làm đúng việc một cách an toàn**, trong khi **hành động trái phép vẫn bị từ chối, ghi nhận và có thể điều tra**.
