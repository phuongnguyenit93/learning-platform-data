# Một thay đổi hạ tầng đi từ đề xuất đến xác minh như thế nào

Infrastructure as Code (IaC) cho phép mô tả hạ tầng mong muốn bằng mã nguồn, sau đó dùng công cụ tự động để tạo, cập nhật hoặc xóa tài nguyên. Vì vậy, một thay đổi hạ tầng có thể được xem xét như một thay đổi phần mềm: có yêu cầu, phạm vi, mã nguồn, kiểm thử, kế hoạch thực thi, phê duyệt và bằng chứng xác minh.

Một quy trình tốt giúp trả lời được ba câu hỏi trước và sau mỗi lần thay đổi:

- **Ta định thay đổi điều gì và vì sao?** Yêu cầu phải có mục tiêu, phạm vi và tiêu chí chấp nhận rõ ràng.
- **Công cụ sẽ thực hiện điều gì?** Kế hoạch phải cho thấy tài nguyên nào được tạo, sửa hoặc xóa, cùng các phụ thuộc liên quan.
- **Hệ thống sau thay đổi có hoạt động đúng không?** Cần kiểm tra cả trạng thái hạ tầng thực tế lẫn hành vi của dịch vụ chạy trên hạ tầng đó.

Bài viết theo dõi một ví dụ xuyên suốt: đội vận hành đề xuất tăng số máy chủ tối thiểu cho dịch vụ web production từ hai lên ba để duy trì năng lực phục vụ trong giờ cao điểm. Các bước tương tự áp dụng cho thay đổi mạng, lưu trữ, cơ sở dữ liệu, quyền truy cập hoặc cấu hình môi trường.

## Toàn cảnh quy trình

Một thay đổi thường đi qua các chặng sau:

```mermaid
flowchart TD
    A["Đề xuất và xác định tiêu chí"] --> B["Khảo sát hiện trạng và phụ thuộc"]
    B --> C["Sửa mã IaC trên nhánh riêng"]
    C --> D["Kiểm tra mã và kiểm thử"]
    D --> E["Tạo và rà soát kế hoạch"]
    E --> F{"Kế hoạch được phê duyệt?"}
    F -- "Chưa" --> C
    F -- "Rồi" --> G["Áp dụng thay đổi có kiểm soát"]
    G --> H["Xác minh hạ tầng và dịch vụ"]
    H --> I{"Đạt tiêu chí?"}
    I -- "Chưa" --> J["Điều tra, khắc phục hoặc phục hồi"]
    J --> H
    I -- "Rồi" --> K["Ghi nhận bằng chứng và đóng yêu cầu"]
```

Các bước có thể được tự động hóa trong CI/CD, nhưng trách nhiệm vẫn phải rõ ràng: ai đề xuất, ai sửa mã, ai xem xét kế hoạch, ai phê duyệt và ai xác minh kết quả.

## 1. Đề xuất thay đổi bằng một yêu cầu có thể kiểm chứng

Một yêu cầu như “tăng tài nguyên cho web” chưa đủ để triển khai. Nó chưa cho biết tài nguyên nào cần thay đổi, mức tăng bao nhiêu, thay đổi ảnh hưởng đến môi trường nào và làm sao biết kết quả đã đạt.

Yêu cầu nên mô tả ít nhất:

| Nội dung | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Lý do | Vấn đề hiện tại là gì? | Dịch vụ thường thiếu năng lực khi lưu lượng tăng vào giờ cao điểm. |
| Mục tiêu | Kết quả mong muốn là gì? | Duy trì ít nhất ba máy chủ web sẵn sàng phục vụ. |
| Phạm vi | Môi trường và thành phần nào bị ảnh hưởng? | Nhóm máy chủ web trong production; không thay đổi cơ sở dữ liệu hoặc mạng. |
| Ràng buộc | Điều gì phải được giữ nguyên? | Giữ giới hạn tối đa sáu máy chủ và chính sách mạng hiện tại. |
| Tiêu chí chấp nhận | Đo kết quả bằng cách nào? | Có ít nhất ba máy chủ healthy, health check đạt và tỷ lệ lỗi không tăng bất thường. |
| Rủi ro và phục hồi | Nếu có vấn đề thì xử lý ra sao? | Khôi phục cấu hình trước đó nếu việc tăng năng lực gây lỗi hoặc vượt ngân sách. |
| Thời điểm | Khi nào được phép áp dụng? | Trong cửa sổ thay đổi đã được phê duyệt. |

Tiêu chí chấp nhận cần có thể quan sát hoặc đo lường. “Hệ thống tốt hơn” là nhận xét chủ quan; “có ít nhất ba máy chủ healthy và tỷ lệ lỗi HTTP không vượt ngưỡng vận hành” là tiêu chí có thể xác minh.

Yêu cầu cũng cần phân biệt mục tiêu kỹ thuật với giải pháp dự kiến. Nếu mục tiêu là giảm thời gian phản hồi, tăng số máy chủ chỉ là một phương án. Đội phụ trách nên kiểm tra số liệu tải, CPU, bộ nhớ, hàng đợi và giới hạn của cơ sở dữ liệu để tránh thay đổi sai tầng.

## 2. Khảo sát hiện trạng, state và các phụ thuộc

Trước khi sửa mã, người thực hiện cần hiểu cấu hình hiện tại và cách IaC quản lý tài nguyên.

**Đọc mã nguồn và cấu trúc module.** Xác định file cấu hình, module dùng chung, biến đầu vào, output và cách phân tách môi trường. Kiểm tra xem tài nguyên có được quản lý ở một nơi hay được nhiều module tham chiếu. Thay đổi một module dùng chung có thể ảnh hưởng đến nhiều môi trường.

**Đối chiếu state với hạ tầng thực tế.** Với các công cụ như Terraform, state ghi lại ánh xạ giữa địa chỉ tài nguyên trong cấu hình và định danh tài nguyên do nền tảng cung cấp. State giúp công cụ xác định tài nguyên nào đang được quản lý và lập kế hoạch cập nhật. State không thay thế mã nguồn mô tả trạng thái mong muốn.

Cần xác định backend lưu state, quyền truy cập, mã hóa, phiên bản sao lưu và cơ chế khóa. Nhiều người hoặc pipeline cùng ghi vào một state mà không có khóa có thể làm mất tính nhất quán. State và file plan cũng có thể chứa dữ liệu nhạy cảm, vì vậy phải giới hạn quyền đọc, lưu trữ và chia sẻ.

**Kiểm tra sai lệch cấu hình (drift).** Drift xảy ra khi hạ tầng thực tế khác với cấu hình được quản lý trong mã. Nguyên nhân có thể là thao tác thủ công, một pipeline khác, thay đổi ngoài quyền kiểm soát của IaC hoặc cập nhật từ nền tảng. Nếu phát hiện drift, cần tìm hiểu thay đổi đó có chủ đích hay không trước khi tiếp tục. Không nên tự động ghi đè một thay đổi thủ công có thể đang phục vụ sự cố hoặc yêu cầu vận hành hợp lệ.

**Lập bản đồ phụ thuộc.** Một nhóm máy chủ có thể phụ thuộc vào mạng con, mẫu khởi tạo, vai trò IAM, khóa mã hóa, cân bằng tải và nhóm bảo mật. Thay đổi một thành phần có thể khiến công cụ phải cập nhật hoặc thay thế thành phần khác. Người thực hiện cần hiểu thứ tự tạo và hủy tài nguyên, cũng như ảnh hưởng khi một phụ thuộc chưa sẵn sàng.

Ở bước này, nhóm nên ghi lại hiện trạng quan trọng và xác nhận yêu cầu có thể thực hiện trong phạm vi đã đề xuất. Nếu phát hiện tài nguyên không được quản lý, state không đáng tin cậy hoặc thay đổi có thể gây gián đoạn lớn, cần xử lý vấn đề đó trước khi đưa thay đổi vào production.

## 3. Chuyển yêu cầu thành thay đổi mã IaC

Thay đổi được thực hiện trên nhánh riêng hoặc một đơn vị công việc có thể rà soát. Mã cần thể hiện trạng thái mong muốn, tuân theo cấu trúc và quy ước của dự án.

Với ví dụ tăng năng lực dịch vụ web, thay đổi có thể chỉ là điều chỉnh biến cấu hình truyền vào module:

```hcl
# Trước thay đổi
module "web_capacity" {
  source   = "../../modules/web-capacity"
  min_size = 2
  max_size = 6
}

# Sau thay đổi
module "web_capacity" {
  source   = "../../modules/web-capacity"
  min_size = 3
  max_size = 6
}
```

Đây là ví dụ rút gọn theo cú pháp Terraform. Module thực tế có thể nhận thêm thông tin về mạng, image, quyền truy cập và chính sách mở rộng. Điểm quan trọng là mã nguồn thể hiện rõ giá trị mong muốn và giữ nguyên các ràng buộc ngoài phạm vi yêu cầu.

Khi sửa mã, cần chú ý:

- Ưu tiên module và biến dùng chung đã có, tránh sao chép cấu hình khiến các môi trường dần khác nhau.
- Đặt giá trị theo môi trường qua biến hoặc tệp cấu hình phù hợp; không nhúng thông tin xác thực vào mã.
- Khai báo phiên bản provider và module theo quy ước dự án để giảm thay đổi ngoài dự kiến.
- Xem xét ảnh hưởng đến output và module phụ thuộc nếu giao diện module thay đổi.
- Giữ thay đổi nhỏ, có mục đích rõ ràng và dễ đối chiếu với yêu cầu ban đầu.
- Nếu cần thay thế tài nguyên, xác định trước ảnh hưởng đến dữ liệu, địa chỉ mạng, định danh và kết nối của dịch vụ.

Không nên chỉnh sửa trực tiếp tài nguyên trên giao diện cloud rồi mới tìm cách cập nhật mã để khớp. Thao tác ngoài IaC tạo ra drift và làm giảm khả năng tái tạo môi trường. Nếu cần can thiệp thủ công để xử lý sự cố, phải ghi nhận, đánh giá và đồng bộ lại cấu hình quản lý sau đó.

## 4. Kiểm tra mã trước khi lập kế hoạch

Kiểm tra sớm giúp phát hiện lỗi cú pháp, cấu hình không hợp lệ và vấn đề bảo mật trước khi công cụ đề xuất hành động trên hạ tầng.

Tùy công cụ và dự án, pipeline có thể thực hiện:

1. **Định dạng:** đưa mã về quy ước thống nhất, ví dụ `terraform fmt -check`.
2. **Kiểm tra cấu hình:** xác nhận cú pháp và tham chiếu hợp lệ, ví dụ `terraform validate` sau khi khởi tạo thư mục làm việc phù hợp.
3. **Phân tích tĩnh:** kiểm tra quy ước đặt tên, cấu hình lỗi thời, tài nguyên thiếu nhãn hoặc thiết lập có rủi ro.
4. **Kiểm tra bảo mật và chính sách:** phát hiện quyền quá rộng, cổng mạng không phù hợp, mã bí mật bị nhúng hoặc cấu hình mã hóa còn thiếu.
5. **Kiểm thử module:** kiểm tra đầu vào, đầu ra và các trường hợp biên; khi có môi trường phù hợp, chạy thử trên môi trường phát triển hoặc staging.

Kiểm thử cần phản ánh rủi ro của thay đổi. Ví dụ, tăng số máy chủ tối thiểu cần kiểm tra giới hạn nhỏ nhất/lớn nhất, khả năng chọn mạng con, quyền khởi tạo máy chủ và hành vi của health check. Một lần kiểm tra cú pháp thành công không chứng minh rằng dịch vụ sẽ hoạt động đúng sau khi triển khai.

Các bước kiểm tra không nên in giá trị bí mật ra log. Nếu công cụ cần thông tin xác thực để đọc trạng thái hoặc tạo plan, pipeline nên dùng danh tính có quyền tối thiểu và thông tin xác thực ngắn hạn khi nền tảng hỗ trợ.

## 5. Tạo và rà soát kế hoạch thay đổi

Plan là bản mô tả hành động công cụ dự kiến thực hiện khi đối chiếu mã nguồn, state và dữ liệu từ provider. Đây là điểm kiểm soát quan trọng trước khi tác động đến hạ tầng.

Với Terraform, quy trình thường dùng các lệnh:

```bash
terraform plan -out=tfplan
terraform show tfplan
```

File plan lưu kế hoạch đã tạo để có thể rà soát và áp dụng đúng kế hoạch đó. File này cần được bảo vệ như một hiện vật có thể chứa thông tin nhạy cảm.

Người rà soát nên kiểm tra:

- Tài nguyên nào được tạo mới, cập nhật, thay thế hoặc xóa?
- Có tài nguyên nào ngoài phạm vi yêu cầu xuất hiện trong plan không?
- Một thay đổi thuộc tính có khiến tài nguyên bị thay thế toàn bộ không?
- Thứ tự thực hiện có đáp ứng các phụ thuộc không?
- Có thay đổi nào tác động đến dữ liệu, kết nối, quyền truy cập, chi phí hoặc tính sẵn sàng không?
- Plan có phản ánh drift chưa được giải thích không?
- Có thay đổi bất ngờ do nâng phiên bản provider, module hoặc dữ liệu đầu vào không?

Trong ví dụ, plan hợp lý có thể chỉ điều chỉnh cấu hình nhóm máy chủ để số lượng tối thiểu tăng từ hai lên ba. Nếu plan cho thấy cơ sở dữ liệu bị thay thế, mạng production bị xóa hoặc một nhóm tài nguyên khác thay đổi, người rà soát phải dừng lại để tìm nguyên nhân.

Các ký hiệu trong plan của Terraform thường cho biết hành động dự kiến: tạo mới, cập nhật tại chỗ hoặc hủy và tạo lại. Cần đọc chi tiết từng tài nguyên; số lượng tổng hợp ở cuối plan không đủ để đánh giá rủi ro.

Nếu plan không đúng, quay lại sửa mã hoặc dữ liệu đầu vào, sau đó tạo plan mới. Nếu plan đã được phê duyệt nhưng mã, state hoặc đầu vào thay đổi, cần tạo và rà soát lại kế hoạch. Một plan cũ không còn phù hợp với trạng thái hiện tại không nên được áp dụng chỉ vì đã từng được phê duyệt.

## 6. Phê duyệt và áp dụng có kiểm soát

Phê duyệt cần dựa trên plan cụ thể, yêu cầu thay đổi và mức độ ảnh hưởng. Người phê duyệt phải có đủ thông tin để hiểu hành động dự kiến, rủi ro, thời điểm triển khai và phương án phục hồi.

Trong CI/CD, một luồng phổ biến là:

- Pull request kích hoạt kiểm tra mã và tạo plan.
- Pipeline đính kèm bản tóm tắt plan an toàn để người rà soát xem xét.
- Người có thẩm quyền phê duyệt thay đổi production.
- Job áp dụng dùng quyền riêng, giới hạn theo môi trường và chỉ chạy sau phê duyệt.
- Kết quả thực thi được lưu cùng mã commit và mã yêu cầu thay đổi.

Khi áp dụng, cần bảo đảm chỉ một tiến trình ghi state tại một thời điểm. Dùng backend hỗ trợ khóa state; tránh chạy đồng thời các lệnh apply trên cùng phạm vi quản lý. Nếu dùng Terraform, có thể áp dụng file plan đã được xem xét:

```bash
terraform apply tfplan
```

Không nên dùng phê duyệt tự động cho mọi thay đổi production. Các thao tác có khả năng xóa hoặc thay thế tài nguyên, thay đổi quyền truy cập hay ảnh hưởng đến dữ liệu cần mức xem xét tương xứng. Pipeline nên dùng quyền tối thiểu và phân tách quyền lập kế hoạch với quyền áp dụng khi thiết kế hệ thống cho phép.

Nếu apply thất bại giữa chừng, không nên chạy lại liên tục hoặc sửa state thủ công ngay lập tức. Trước hết cần xác định tài nguyên nào đã thay đổi, lỗi xuất phát từ provider, quyền, giới hạn nền tảng hay phụ thuộc, sau đó tạo plan mới để hiểu trạng thái hiện tại.

## 7. Xác minh hạ tầng và dịch vụ sau khi áp dụng

Apply thành công chỉ cho biết công cụ đã hoàn tất các thao tác theo cách nó ghi nhận. Nó chưa chứng minh rằng toàn bộ dịch vụ đáp ứng yêu cầu nghiệp vụ. Xác minh cần có ít nhất hai lớp.

**Xác minh ở lớp hạ tầng:**

- Tài nguyên mục tiêu tồn tại trong tài khoản, dự án và vùng đúng.
- Các thuộc tính quan trọng khớp với cấu hình mong muốn.
- Số lượng, trạng thái và quan hệ phụ thuộc đúng như yêu cầu.
- Quyền truy cập, mạng, mã hóa và nhãn quản trị vẫn phù hợp.
- State phản ánh tài nguyên vừa được quản lý và không có lỗi ghi nhận.

**Xác minh ở lớp dịch vụ:**

- Máy chủ mới khởi tạo thành công và vượt qua health check.
- Bộ cân bằng tải đưa máy chủ khỏe mạnh vào phục vụ.
- Kiểm thử smoke test hoặc kiểm thử tích hợp đạt.
- Tỷ lệ lỗi, độ trễ, mức sử dụng CPU/bộ nhớ và lưu lượng nằm trong ngưỡng vận hành.
- Log và cảnh báo không xuất hiện lỗi mới liên quan đến thay đổi.

Trong ví dụ, đội vận hành xác nhận có ít nhất ba máy chủ healthy, bộ cân bằng tải nhận đủ máy chủ, kiểm thử endpoint thành công và các chỉ số dịch vụ ổn định trong khoảng theo dõi đã thống nhất.

Sau đó, có thể chạy plan mới để kiểm tra xem còn thay đổi ngoài dự kiến hay không. Với Terraform, `terraform plan -detailed-exitcode` có thể hỗ trợ pipeline phân biệt trạng thái không có thay đổi, có thay đổi và lỗi. Tuy nhiên, kết quả cần được diễn giải theo thiết kế tài nguyên: các thuộc tính động hoặc trường được cấu hình bỏ qua có thể khiến plan tiếp tục hiển thị khác biệt có chủ đích. Mọi khác biệt còn lại phải được giải thích và ghi nhận.

Nếu xác minh không đạt, nhóm cần khoanh vùng nguyên nhân và quyết định sửa tiếp, quay về cấu hình trước đó hoặc thực hiện phương án phục hồi. Không phải mọi thay đổi đều có thể rollback an toàn. Thay đổi schema hoặc dữ liệu có thể không đảo ngược; trong trường hợp đó, phương án sửa tiến về phía trước hoặc khôi phục từ bản sao lưu có thể phù hợp hơn. Phương án phục hồi phải được chuẩn bị trước khi áp dụng thay đổi có rủi ro cao.

## 8. Ghi nhận kết quả và đóng yêu cầu

Khi các tiêu chí chấp nhận đã đạt, người thực hiện cập nhật yêu cầu thay đổi với thông tin đủ để người khác truy vết:

- Liên kết đến pull request, mã commit và phiên bản module/provider liên quan.
- Plan đã được phê duyệt và người phê duyệt.
- Thời điểm áp dụng, môi trường, pipeline/job và kết quả thực thi.
- Bằng chứng xác minh như trạng thái tài nguyên, kết quả smoke test và biểu đồ giám sát.
- Sai lệch còn tồn tại, quyết định xử lý và công việc theo dõi nếu có.
- Tài liệu vận hành hoặc runbook cần cập nhật.

Việc ghi nhận giúp nhóm biết hạ tầng đã thay đổi như thế nào, ai chịu trách nhiệm và có thể tái hiện hoặc điều tra khi cần. Mã IaC sau khi hợp nhất trở thành mô tả được kiểm soát của trạng thái mong muốn; các thay đổi tiếp theo cần đi qua quy trình tương tự.

## Những lỗi quy trình thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Yêu cầu không có tiêu chí chấp nhận | Không thể kết luận thay đổi thành công | Đặt tiêu chí đo được trước khi sửa mã. |
| Chỉ đọc mã mà không kiểm tra state và hiện trạng | Bỏ sót drift hoặc tài nguyên ngoài dự kiến | Khảo sát state, backend và hạ tầng thực tế. |
| Chỉ chạy validate rồi áp dụng | Lỗi cú pháp được phát hiện nhưng rủi ro thay đổi chưa được xem xét | Tạo plan và rà soát hành động trên từng tài nguyên. |
| Không xem kỹ thao tác thay thế hoặc xóa | Gây gián đoạn hoặc mất dữ liệu | Kiểm tra tác động, phụ thuộc, sao lưu và phương án phục hồi. |
| Nhiều pipeline cùng ghi một state | Xung đột và sai lệch state | Dùng khóa state và kiểm soát concurrency. |
| Sửa hạ tầng thủ công nhưng không cập nhật IaC | Drift tái xuất hiện ở lần chạy sau | Ghi nhận thay đổi và đồng bộ mã nguồn có kiểm soát. |
| Chỉ dựa vào thông báo apply thành công | Bỏ qua lỗi ở lớp dịch vụ | Kiểm tra tài nguyên, health check, smoke test và metrics. |
| Chia sẻ plan, state hoặc log không kiểm soát | Có thể làm lộ dữ liệu nhạy cảm | Giới hạn quyền truy cập, mã hóa và thời gian lưu giữ. |

## Danh sách kiểm tra trước khi đóng một thay đổi

- [ ] Yêu cầu có lý do, phạm vi, ràng buộc và tiêu chí chấp nhận rõ ràng.
- [ ] Hiện trạng, state, drift và các phụ thuộc đã được xem xét.
- [ ] Mã IaC đã được rà soát và nằm trong phạm vi yêu cầu.
- [ ] Kiểm tra định dạng, cấu hình, bảo mật và kiểm thử phù hợp đã đạt.
- [ ] Plan đã được đọc kỹ, giải thích các thao tác tạo, sửa, thay thế và xóa.
- [ ] Người có thẩm quyền đã phê duyệt đúng plan sẽ áp dụng.
- [ ] Apply được thực hiện có kiểm soát, có khóa state và quyền phù hợp.
- [ ] Hạ tầng thực tế và dịch vụ đã được xác minh theo tiêu chí chấp nhận.
- [ ] Kết quả, bằng chứng, sai lệch và phương án theo dõi đã được ghi nhận.

Một thay đổi IaC hoàn chỉnh có thể truy ngược từ yêu cầu đến commit, plan, lần áp dụng và bằng chứng xác minh. Khi mỗi chặng đều có đầu vào, người chịu trách nhiệm và kết quả rõ ràng, nhóm có thể tái tạo môi trường nhất quán, phát hiện drift sớm và giảm rủi ro khi thay đổi hạ tầng.

