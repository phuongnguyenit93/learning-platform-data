# Chuyển phương án đã chọn thành các đầu việc trong Linear với điều kiện chấp nhận và liên kết thiết kế

> **Trọng tâm bài học:** Chuyển phạm vi sản phẩm thành đầu việc có chủ sở hữu, điều kiện chấp nhận kiểm thử được và tham chiếu đúng phiên bản thiết kế. **Nguyên tắc cốt lõi:** Giữ đường nối từ bằng chứng đến nghiệm thu và chỉ chọn một nguồn trạng thái triển khai có thẩm quyền; trong tình huống này, Jira giữ trạng thái thật còn Linear chỉ là mô phỏng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển một quyết định phạm vi thành issue có đầu ra kiểm chứng được.
- Chọn giữa issue độc lập, parent/sub-issue và project theo quy mô công việc.
- Viết điều kiện chấp nhận bao phủ luồng chính, gián đoạn và khả năng tiếp cận.
- Gắn liên kết đến đúng thiết kế, phiên bản PRD và bằng chứng liên quan.
- Phân biệt quan hệ phụ thuộc với quan hệ tham khảo; giao một người chịu trách nhiệm cho mỗi việc.
- Bàn giao để đội phát triển hiểu giống nhau, đồng thời tránh quản lý hai trạng thái triển khai song song.

Một phương án được chọn mới trả lời câu hỏi “nên làm gì”. Đội phát triển còn cần biết phần nào được giao, vì sao cần làm, thế nào là đạt, thiết kế nào đang có hiệu lực và phải chờ ai. Một issue chỉ ghi “làm theo Figma” chuyển toàn bộ việc diễn giải đó sang người nhận.

Trong quản lý sản phẩm, việc chuyển từ nghiên cứu, kiểm chứng giả thuyết và ưu tiên sang triển khai phải giữ được dấu vết của quyết định. Bài học này hướng dẫn tổ chức công việc bằng Linear mà không làm mất mục tiêu sản phẩm, điều kiện chấp nhận hay trách nhiệm duyệt.

**Quy ước quan trọng của tình huống:** Jira là nơi duy nhất quản lý trạng thái giao việc triển khai. Linear trong bài thực hành là bản mô phỏng riêng để học cách mô tả cùng công việc, không phải backlog triển khai thứ hai. Không có thao tác tạo, chuyển trạng thái hay đồng bộ ứng dụng thật được thực hiện trong tài liệu này.

## 1. Từ phương án đến đơn vị công việc

### 1.1. Giữ chuỗi lập luận, không chỉ giữ danh sách tính năng

Một chuỗi bàn giao có thể đọc theo hai chiều:

```mermaid
flowchart TD
    A["Bằng chứng có mã PV"] --> B["Nhu cầu và vấn đề"]
    B --> C["Quyết định phạm vi đề xuất"]
    C --> D["PRD có phiên bản và thiết kế tham chiếu"]
    D --> E["Linear mô phỏng: issue, AC và phụ thuộc"]
    E --> F{"PM duyệt phạm vi và phân tích xác nhận phép đo?"}
    F -->|Chưa| D
    F -->|Có| G["Jira: nguồn trạng thái triển khai duy nhất"]
    G --> H["Kiểm thử ứng dụng và đối chiếu từng AC"]
    H --> I{"Có đủ bằng chứng nghiệm thu?"}
    I -->|Chưa| G
    I -->|Có| J["Ghi quyết định nghiệm thu và theo dõi kết quả"]
```

Khi gặp một điều kiện trong issue, người nhận phải tìm được nó bắt nguồn từ đâu. Khi phạm vi thay đổi, PM phải tìm được các issue và ca kiểm thử bị ảnh hưởng.

Ví dụ, nhu cầu “xem số vàng đã cộng” chưa quyết định phải dùng hộp thoại. Một hộp thoại bắt buộc có thể đáp ứng một nhu cầu nhưng cản trở người muốn vào trận tiếp theo. Issue cần phản ánh quyết định thiết kế đã được xem xét, không biến một cách giải thích tạm thời thành yêu cầu của tất cả người dùng.

### 1.2. Đầu việc tốt có ranh giới nghiệm thu

Một issue nên đủ nhỏ để người phụ trách và người kiểm thử cùng trả lời được “đã đạt chưa”, nhưng đủ trọn vẹn để kết quả có ý nghĩa.

| Mô tả yếu | Vấn đề | Cách diễn đạt tốt hơn |
|---|---|---|
| Sửa màn nhận thưởng | Không biết sửa hành vi nào | Hiển thị kết quả nhận Q01 tại màn chơi khi có xác nhận hợp lệ |
| Tích hợp API | Chỉ có hoạt động kỹ thuật | Khi mở lại ứng dụng, lấy kết quả đã lưu để phân biệt đã nhận với chưa xác định |
| Làm UI theo Figma | Không có trạng thái lỗi hoặc nguồn quyết định | Triển khai các trạng thái chờ, đã xác nhận và chưa xác định theo các frame được chỉ định |
| Hỗ trợ accessibility | Không biết kiểm tra bằng gì | Trên bản ứng dụng, trình đọc màn hình thông báo được kết quả khi trạng thái chuyển từ chờ sang xác nhận |

Không nhất thiết mỗi lớp kỹ thuật là một issue sản phẩm. Nhóm có thể dùng việc con cho API, giao diện và kiểm thử, nhưng phải giữ một nơi nghiệm thu hành vi xuyên suốt. Hoàn tất từng phần riêng lẻ chưa chứng minh trải nghiệm tích hợp hoạt động đúng.

## 2. Những khả năng của Linear dùng trong bài

Các khả năng dưới đây được đối chiếu với tài liệu chính thức của Linear khi biên soạn. Đây là khả năng công cụ; tên nhãn, mẫu mô tả, cổng duyệt và quy trình nghiệm thu ở các phần sau là quy ước của nhóm, không phải cấu hình mặc định bắt buộc.

| Thành phần | Dùng vào việc gì trong bài | Căn cứ |
|---|---|---|
| Issue | Theo dõi một đơn vị công việc; mỗi issue thuộc một team, cần tiêu đề và trạng thái | [Linear: Issues](https://linear.app/docs/creating-issues) |
| Project | Gom các issue cùng một kết quả hoặc mốc hoàn thành | [Linear: Projects](https://linear.app/docs/projects) |
| Parent và sub-issue | Tách phần việc lớn thành những phần nhỏ có thể phân công | [Linear: Parent and sub-issues](https://linear.app/docs/parent-and-sub-issues) |
| Status, priority, labels, relations | Mô tả tiến độ, mức ưu tiên, phân loại và sự phụ thuộc; workflow trạng thái thuộc từng team | [Linear: Issue properties](https://linear.app/docs/issue-property) |
| Issue template | Chuẩn hóa mô tả và thuộc tính thường dùng | [Linear: Issue templates](https://linear.app/docs/issue-templates) |
| Liên kết Figma | Gắn thiết kế vào ngữ cảnh issue; tích hợp xem trước và plugin Figma là hai phần riêng | [Linear: Figma](https://linear.app/docs/figma) |

### Chọn cấu trúc vừa đủ

- **Issue độc lập:** một thay đổi nhỏ, đầu ra rõ, không cần tách nhiều người.
- **Parent và sub-issue:** một kết quả chung cần nhiều phần việc phối hợp, chưa cần quản lý như một dự án riêng.
- **Project:** một đợt thay đổi có nhiều issue, có kết quả và phạm vi cần theo dõi ở mức dự án.

Đó là hướng dẫn tổ chức cho bài học, không phải quy tắc số lượng issue của Linear. Đừng tạo một project chỉ để làm một câu chữ trên nút; cũng đừng nhồi toàn bộ luồng đa màn hình, xử lý dữ liệu và kiểm thử vào một issue không thể nghiệm thu.

Trong mô phỏng, có thể chọn project “Q01: làm rõ kết quả nhận thưởng”, bên trong là một parent mô tả kết quả xuyên suốt và một số sub-issue. Nếu nhóm thấy cấu trúc hai tầng đã đủ, có thể bỏ project.

## 3. Đầu vào tình huống: Hành Trình Sao

### 3.1. Dữ kiện được phép dùng

Mã tình huống: **nghien-cuu-va-do-luong-q01**.

Hành Trình Sao thử cách hiển thị trạng thái sau khi mất phản hồi. Trong mùa **M01**, mỗi tài khoản đủ điều kiện chỉ nhận **Q01 một lần**, trị giá **100 vàng**. Dữ liệu là giả lập.

| Mã | Hoàn cảnh | Câu gốc đã ẩn danh | Nhu cầu có thể rút ra |
|---|---|---|---|
| PV01 | Kết nối bị ngắt | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” | Phân biệt chưa nhận với chưa biết kết quả |
| PV02 | Vừa thắng trận | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” | Nhìn thấy kết quả ngay tại ngữ cảnh hiện tại |
| PV03 | Chơi các trận liên tiếp | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” | Không bị chặn bởi thao tác đóng hộp thoại |
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” | Tra cứu lại kết quả sau gián đoạn |
| PV05 | Dùng trình đọc màn hình | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” | Nhận được thông báo khi trạng thái thay đổi |

Cột cuối là **nhận định của người phân tích**, không phải câu người tham gia nói nguyên văn. Năm ý kiến không chứng minh tỷ lệ nhu cầu trong toàn bộ người chơi.

Bản tóm tắt AI cần kiểm tra đã ghi rằng cả năm người muốn hộp thoại bắt buộc, PV02 bị trừ vàng, có cộng hai lần cho PV01 và có thể bỏ thông báo âm thanh. Các khẳng định đó không đủ căn cứ. Đặc biệt:

- PV03 phản đối thao tác đóng hộp thoại, nên không thể tóm tắt thành sự đồng thuận về hộp thoại bắt buộc.
- Không có câu nào nói bị trừ vàng.
- Không có khóa nối người trả lời phỏng vấn với tài khoản P01. Người rà soát giữ GD01 để kiểm tra riêng; dữ kiện đó không chứng minh cộng hai lần và không xác định người trả lời PV01.
- PV05 là tín hiệu phải kiểm tra khả năng tiếp cận, không phải lý do để bỏ thông báo trạng thái.

Khi thử công cụ AI, chỉ dùng câu đã ẩn danh và mã PV như phạm vi được phép của tình huống. Không đưa tên, địa chỉ liên hệ, bản ghi âm, mã tài khoản hay GD01 vào đầu vào AI. Không tự nối danh tính giữa nghiên cứu và dữ liệu giao dịch.

### 3.2. Giả định riêng để tập chuyển thành đầu việc

Bộ dữ liệu không xác nhận nhóm đã chốt một phương án. Để thực hành đề bài “phương án đã chọn”, sử dụng **giả định học tập bổ sung** sau:

> Nhóm đã chọn hướng xác nhận kết quả ngay trong màn chơi, không buộc đóng hộp thoại để vào trận tiếp theo; đồng thời có cách tra cứu lại kết quả sau gián đoạn. Chỉ hiển thị đã nhận khi có căn cứ xác nhận đáng tin cậy. Cấp đúng thưởng và khả năng tiếp cận là yêu cầu bắt buộc.

Đây là đầu vào cho bài tập tách việc, không phải kết luận rằng phương án đã được kiểm chứng hiệu quả, có điểm ưu tiên cao nhất hay đã được duyệt để phát hành. Bản PRD, thiết kế và đầu việc vẫn phải được người có trách nhiệm rà soát trước khi chuyển cho đội phát triển.

**Ngoài phạm vi minh họa:** đổi giá trị thưởng, mở thêm lần nhận, thay luật đủ điều kiện, thiết kế lại toàn bộ ví vàng, quyết định phương án dựa trên một phép chấm điểm chưa được rà soát.

## 4. Một nơi quản lý trạng thái, nhiều nơi giữ ngữ cảnh

Trong tình huống này, phải phân biệt ba loại bản ghi:

1. **Ý tưởng và bằng chứng:** một ý tưởng về trạng thái nhận thưởng trong Jira Product Discovery, gắn các bằng chứng được phép dùng.
2. **Việc triển khai:** một việc trên Jira liên kết từ ý tưởng, là nguồn có thẩm quyền về trạng thái giao việc.
3. **Bản mô phỏng Linear:** mô tả cùng phạm vi để luyện kỹ năng, không làm phát sinh cam kết triển khai mới.

Confluence giữ phiên bản PRD, người duyệt và lý do thay đổi. Thiết kế Figma mô tả hành vi giao diện. Hai nơi này không thay thế trạng thái của việc triển khai trên Jira.

### 4.1. Hợp đồng nguồn thông tin cho bài thực hành

Các mã dưới đây chỉ là **mã minh họa**, không phải bản ghi đã tạo trong dịch vụ thật.

| Nơi | Bản ghi minh họa | Trách nhiệm | Không dùng để |
|---|---|---|---|
| Jira Product Discovery | IDEA-Q01 | Giữ vấn đề, giả thuyết, mã bằng chứng; liên kết tới việc triển khai | Kết luận đã lập trình xong |
| Jira | HTS-241 | **Nguồn duy nhất về trạng thái giao việc triển khai** | Thay thế toàn bộ PRD hoặc nghiên cứu |
| Confluence | PRD-Q01 v0.2, bản nháp minh họa | Giữ phạm vi, quyết định, người duyệt, lịch sử thay đổi | Tạo một bảng trạng thái giao việc khác |
| Figma | D0.2, phiên bản minh họa | Làm rõ các trạng thái, luồng và chú thích hành vi | Chứng minh ứng dụng đã chạy đúng |
| Linear, khu vực mô phỏng | SIM-101 và các việc con | Thử cách tách và viết issue | Giao việc thật hoặc cập nhật tiến độ Jira |

Ngay đầu mọi issue mô phỏng ghi:

```text
MÔ PHỎNG ĐÀO TẠO. KHÔNG GIAO VIỆC TRIỂN KHAI.
Nguồn trạng thái triển khai: Jira / HTS-241 (mã minh họa).
Bản Linear dùng để so sánh cách mô tả cùng phạm vi.
Không bật đồng bộ trạng thái hoặc tự động tạo bản sao triển khai.
```

Các mã Linear thật được hệ thống cấp khi tạo issue; không mặc định có thể đặt trước đúng mã SIM-101. Trong lớp học, dùng mã đó làm tham chiếu trên giấy hoặc thay bằng mã hệ thống thực tế của môi trường thử đã được phép dùng.

Một thay đổi ở Linear mô phỏng không được hiểu là Jira đã đổi. Khi cần biết công việc thật đang ở đâu, mở bản Jira có thẩm quyền. Nếu muốn đổi hệ thống quản lý trong tương lai, đó là một quyết định di chuyển riêng, không được ngầm thực hiện trong bài tập này.

### 4.2. Lưu vết thay đổi phạm vi

Ví dụ nhật ký quyết định trong Confluence, tất cả là nội dung minh họa:

| Phiên bản | Thay đổi đề xuất | Lý do và căn cứ | Người cần duyệt | Tình trạng duyệt |
|---|---|---|---|---|
| v0.1 → v0.2 | Bỏ yêu cầu hộp thoại bắt buộc | PV02 cần xem kết quả, PV03 cần tiếp tục chơi; không có đồng thuận về hộp thoại | PM | Chờ duyệt |
| v0.1 → v0.2 | Thêm tra cứu sau gián đoạn | PV04; xử lý hiểu nhầm ở PV01 | PM và đại diện thiết kế | Chờ duyệt |
| v0.1 → v0.2 | Thêm kiểm thử thông báo trạng thái | PV05, yêu cầu khả năng tiếp cận | PM và người phụ trách kiểm thử | Chờ duyệt |
| v0.1 → v0.2 | Đặc tả chỉ số xác nhận, đơn vị đếm và cửa sổ | Tránh mục tiêu mơ hồ “phản hồi nhanh hơn” | Người phụ trách phân tích | Chờ xác nhận phép đo |

Không ghi “đã duyệt” chỉ vì tài liệu có tên người duyệt. Sau duyệt mới ghi danh tính người thực sự duyệt, thời điểm, phiên bản và quyết định cụ thể.

## 5. Viết issue từ quyết định đã chọn

### 5.1. Tiêu đề nói rõ kết quả

Công thức hữu ích:

> Động từ + kết quả quan sát được + ngữ cảnh cần phân biệt.

Ví dụ: “Hiển thị kết quả Q01 tại màn chơi khi máy chủ đã xác nhận”, thay vì “Q01 UI”. Mỗi tiêu đề không cần kể mọi ngoại lệ; phần mô tả sẽ làm việc đó.

### 5.2. Mẫu mô tả có thể tái sử dụng

Đây là cấu trúc nội dung nhóm tự quy ước. Có thể đưa vào issue template; không giả định Linear có sẵn trường nghiệp vụ “Điều kiện chấp nhận” hay “Người duyệt PRD”.

```markdown
## Chế độ và nguồn trạng thái
Mô phỏng hay triển khai:
Bản ghi có thẩm quyền:
Bản ghi đối chiếu:

## Vấn đề và mục tiêu
Ai gặp vấn đề:
Bằng chứng có mã:
Kết quả mong đợi:
Chỉ số hoặc cách kiểm chứng:

## Quyết định và phạm vi
PRD và phiên bản:
Trong phạm vi:
Ngoài phạm vi:
Điểm chưa được quyết định:

## Thiết kế và hành vi
Link frame/prototype:
Tên trạng thái và phiên bản thiết kế:
Luồng chính:
Ngoại lệ:
Yêu cầu khả năng tiếp cận:

## Điều kiện chấp nhận
AC-01:
AC-02:
AC-03:

## Phân công và phụ thuộc
Team:
Người phụ trách:
Người rà soát sản phẩm / thiết kế / kiểm thử:
Việc chặn và kết quả cần nhận:

## Bằng chứng nghiệm thu
Phiên bản bản dựng:
Ca kiểm thử gắn AC:
Kết quả và giới hạn còn lại:
Quyết định duyệt:
```

Không để một câu hỏi mở quan trọng ẩn dưới danh sách điều kiện chấp nhận. Ví dụ “không rõ dùng nguồn nào để biết đã nhận” là điểm cần làm rõ trước khi triển khai, không phải việc người lập trình tự đoán.

### 5.3. Issue cha minh họa

```text
Tham chiếu: SIM-101, mô phỏng Linear
Tiêu đề: Làm rõ kết quả nhận Q01 khi phản hồi bị mất

Chế độ: MÔ PHỎNG ĐÀO TẠO, không giao việc thật.
Nguồn trạng thái triển khai: Jira / HTS-241, mã minh họa.

Vấn đề:
Người chơi có thể không biết lần nhận Q01 đã thành công hay chưa.
PV01 chỉ ra hiểu nhầm từ nút vẫn sáng.
PV02 cần thấy kết quả trước khi rời màn.
PV03 cần tiếp tục chơi mà không phải đóng hộp thoại bắt buộc.
PV04 cần xem lại sau gián đoạn.
PV05 cần nghe được thay đổi trạng thái bằng trình đọc màn hình.

Mục tiêu:
Người chơi phân biệt được đang chờ, chưa xác định và đã xác nhận;
có thể tra cứu lại mà không làm phát sinh lần cấp thưởng thứ hai.

Ràng buộc:
Trong M01, tài khoản đủ điều kiện nhận Q01 một lần, 100 vàng.
Mất phản hồi không phải bằng chứng rằng chưa cấp thưởng.
Yêu cầu cấp thưởng đúng và khả năng tiếp cận không bị loại bởi điểm ưu tiên.

Tham chiếu:
PRD-Q01 v0.2, bản nháp minh họa cần duyệt.
Thiết kế D0.2: màn chơi và tra cứu sau gián đoạn.
Các link thật phải được điền trước bàn giao; xem mục liên kết thiết kế.

Ngoài phạm vi:
Đổi giá trị thưởng, thay điều kiện đủ điều kiện hoặc thiết kế lại ví vàng.

Phân công minh họa:
Một người phụ trách tích hợp; các việc con có người phụ trách riêng.
PM duyệt phạm vi; người phụ trách phân tích xác nhận phép đo.
Chưa có dữ liệu về tên người hoặc lịch cam kết thật.

Cổng nghiệm thu:
Từng AC có bằng chứng kiểm thử.
Kiểm thử tích hợp bao gồm nhấn lại, đóng/mở ứng dụng và trình đọc màn hình.
Có quyết định nghiệm thu của người được phân công.
```

Chỉ số sản phẩm không nên dừng ở “phản hồi nhanh hơn”. Với tình huống Q01, có thể dẫn định nghĩa đã cung cấp: tỷ lệ tài khoản đủ điều kiện có ít nhất một `confirmed` sau `eligible` và cách mốc đó tối đa **60 giây**. Đếm tài khoản duy nhất, không bắt buộc có `tap`; xác nhận trùng không làm tăng tử số. Khi phân tích theo ngày, dùng mốc `eligible` và múi giờ **UTC+7**. Đây là định nghĩa phép đo, không tự biến 60 giây thành cam kết kỹ thuật hay suy ra mục tiêu tăng bao nhiêu phần trăm. Ngưỡng quyết định ra mắt và nguồn dữ liệu còn cần người phụ trách phân tích xác nhận trong PRD.

## 6. Điều kiện chấp nhận có thể kiểm thử

Điều kiện chấp nhận mô tả **hành vi hoặc quy tắc phải đúng để nhận việc**, không phải danh sách thao tác lập trình.

Một cấu trúc dễ đọc:

- **Cho trước:** trạng thái, dữ liệu và hoàn cảnh ban đầu.
- **Khi:** hành động hoặc sự kiện xảy ra.
- **Thì:** kết quả nhìn thấy hoặc kiểm chứng được.
- **Bằng chứng:** cách xác định đạt, không chỉ lời xác nhận của người thực hiện.

Không cần mọi AC đều viết đúng ba từ này. Điều quan trọng là hai người độc lập có thể thực hiện cùng tình huống và đưa ra cùng kết luận.

### 6.1. Bộ AC xuyên suốt cho issue cha

Các hành vi dưới đây là **đặc tả đề xuất của bài tập**, không phải mô tả hệ thống Hành Trình Sao đã triển khai.

| Mã | Cho trước / Khi | Kết quả chấp nhận | Bằng chứng cần có |
|---|---|---|---|
| AC-01 | Tài khoản đủ điều kiện trong M01; hệ thống xác nhận nhận Q01 hợp lệ | Hiển thị kết quả đã nhận Q01, giá trị 100 vàng, tại màn chơi; không bắt buộc đóng hộp thoại mới được vào trận tiếp theo | Kịch bản kiểm thử luồng thành công và bản ghi giao diện trên bản dựng |
| AC-02 | Yêu cầu đang chờ hoặc đã được xử lý nhưng phản hồi không tới; người chơi nhấn lại | Không tạo lần cấp Q01 thứ hai trong M01; khi có kết quả đáng tin cậy, các lần tra cứu cùng phản ánh một kết quả | Kiểm thử nhấn lại, đối chiếu bản ghi cấp thưởng do người có quyền kiểm tra; không dùng số lần nhấn làm số lần nhận |
| AC-03 | Chưa có đủ thông tin để biết giao dịch đã thành công; phản hồi bị mất | Hiển thị trạng thái chưa xác định hoặc cần kết nối lại theo thiết kế; không tự khẳng định đã nhận hoặc chưa từng nhận | Thử mất phản hồi trước và sau khi phía xử lý đã ghi kết quả |
| AC-04 | Người chơi thoát ứng dụng khi chưa thấy kết quả; sau đó mở lại | Có đường tra cứu kết quả lần nhận; khi kết nối lại và lấy được dữ liệu, hiển thị đúng kết quả đã lưu; mở lại không làm cấp lại | Kiểm thử đóng/mở với cả trường hợp đã ghi nhận và chưa ghi nhận; đối chiếu kết quả |
| AC-05 | Trình đọc màn hình đang bật; trạng thái đổi từ đang chờ sang kết quả | Kết quả mới được thông báo bằng trình đọc màn hình; nội dung thể hiện trạng thái và giá trị khi đã xác nhận, không chỉ thay màu hoặc im lặng | Kiểm thử thủ công trên ứng dụng và cấu hình thiết bị/trình đọc đã ghi rõ |
| AC-06 | Người chơi dùng trình đọc màn hình và chuyển sang trận tiếp theo | Có thể điều hướng đến kết quả và lối tra cứu; thông báo không bắt buộc người dùng đóng hộp thoại ngoài phạm vi đã duyệt, không tự kéo tiêu điểm khỏi thao tác hiện tại | Kịch bản điều hướng, ghi nhận thứ tự đọc và hành vi tiêu điểm |
| AC-07 | Có phản hồi đến muộn hoặc kết quả cũ được tải lại | Giao diện không đảo từ đã xác nhận về chưa nhận chỉ vì một phản hồi cũ; không thông báo thành một lần cấp mới | Kiểm thử thứ tự phản hồi và tải lại cùng kết quả |

Các trường hợp “đã ghi kết quả nhưng mất phản hồi” và “chưa ghi kết quả” phải được thử riêng. Chỉ tắt mạng một lần không bảo đảm đã kiểm tra được cả hai.

Đối chiếu bản ghi cấp thưởng là trách nhiệm được phân quyền của kiểm thử/kỹ thuật. Không dán mã tài khoản, giao dịch thô hay bằng chứng nội bộ vào prompt AI hoặc issue chia sẻ rộng. Khi cần, ghi kết luận kiểm tra và dẫn vị trí bằng chứng hạn chế quyền truy cập.

### 6.2. Những câu chưa phải AC

| Câu mơ hồ | Vì sao chưa đủ | Hướng sửa |
|---|---|---|
| Nhận thưởng nhanh | Thiếu mốc đầu, mốc cuối và đơn vị | Dẫn định nghĩa chỉ số và kế hoạch đo đã được xác nhận |
| Không có lỗi | Không chỉ rõ lỗi gì và cách gây ra | Nêu ca nhấn lại khi phản hồi bị mất, rồi đối chiếu số lần cấp |
| Theo đúng thiết kế | Thiết kế có thể đổi hoặc thiếu ngoại lệ | Chỉ định frame, phiên bản, AC và trạng thái áp dụng |
| Có hỗ trợ âm thanh | Không biết nói gì, lúc nào, cho ai | Nêu chuyển trạng thái nào cần trình đọc thông báo và thử trên bản ứng dụng |
| Người dùng hài lòng | Đây là kết quả nghiên cứu, chưa là tiêu chí nghiệm thu việc | Xác định hành vi cần thử và nghiên cứu riêng để đánh giá mức hài lòng |

AC khác với **Definition of Done**. AC thay đổi theo issue; Definition of Done là quy tắc chung của nhóm, chẳng hạn có kiểm thử, rà soát mã và không còn lỗi chặn. Có thể dẫn chung quy tắc đó, nhưng không để nó thay thế các ngoại lệ nghiệp vụ riêng của Q01.

## 7. Tách việc, phân công và nối phụ thuộc

### 7.1. Ví dụ phân rã cùng phạm vi

Các mã và vai trò dưới đây phục vụ mô phỏng. Không có tên người, ước lượng hay lịch đã cam kết trong dữ liệu đầu vào.

| Mã mô phỏng | Đầu việc | Đầu ra để nghiệm thu | Người phụ trách minh họa | AC liên quan |
|---|---|---|---|---|
| SIM-102 | Chốt bảng trạng thái và nguồn xác nhận Q01 | Bảng phân biệt chờ, chưa xác định, đã xác nhận; quy tắc với dữ liệu đến muộn | Đại diện kỹ thuật phối hợp PM | AC-02, 03, 04, 07 |
| SIM-103 | Hiển thị kết quả tại màn chơi, không chặn vào trận kế tiếp | Luồng hiển thị gắn đúng trạng thái và thiết kế | Người phụ trách ứng dụng | AC-01, 03, 07 |
| SIM-104 | Cho tra cứu lại sau khi đóng/mở ứng dụng | Lối truy cập và kết quả nhất quán sau gián đoạn | Người phụ trách ứng dụng | AC-02, 04 |
| SIM-105 | Thông báo và điều hướng bằng trình đọc màn hình | Cập nhật trạng thái nghe được, thứ tự đọc và tiêu điểm đúng | Người phụ trách ứng dụng phối hợp người rà soát khả năng tiếp cận | AC-05, 06 |
| SIM-106 | Kiểm thử tích hợp và chuẩn bị bằng chứng nghiệm thu | Kết quả theo từng AC, bản dựng và lỗi còn mở | Người phụ trách kiểm thử | AC-01 đến AC-07 |
| SIM-107 | Xác nhận đặc tả phép đo và đối chiếu sự kiện | Định nghĩa chỉ số được người phụ trách phân tích xác nhận | Người phụ trách phân tích | Cổng duyệt phép đo của PRD |

Không tách “accessibility để sau” chỉ vì PV05 là một ý kiến. SIM-105 làm nổi trách nhiệm, nhưng AC-05 và AC-06 vẫn là điều kiện nghiệm thu của kết quả chung. Nếu chưa có bằng chứng trên ứng dụng, parent chưa đủ điều kiện nghiệm thu.

### 7.2. Parent không đồng nghĩa với phụ thuộc

- **Parent/sub-issue** diễn đạt “việc này là một phần của kết quả kia”.
- **Blocked by / blocks** diễn đạt “cần đầu ra của việc kia trước khi có thể hoàn tất phần này”.
- **Related** chỉ diễn đạt liên quan; không đủ để tuyên bố có sự chặn.

Linear hỗ trợ các quan hệ liên quan và chặn việc. Tham chiếu issue trong mô tả hoặc bình luận có thể tạo quan hệ related; muốn thể hiện chặn việc vẫn phải chọn đúng blocked/blocks và chiều phụ thuộc. Xem [Linear: Issue relations](https://linear.app/docs/issue-property#issue-relations).

Ví dụ lý do phụ thuộc:

| Việc | Phụ thuộc cần thể hiện | Lý do |
|---|---|---|
| SIM-103 và SIM-104 | Bị chặn phần tích hợp bởi SIM-102 | Chưa có quy tắc phân biệt chưa xác định với đã xác nhận |
| SIM-105 | Liên quan SIM-103 và SIM-104 | Cần phối hợp trạng thái và điều hướng; có thể chuẩn bị trước |
| SIM-106 | Bị chặn phần kết luận bởi các việc cần kiểm thử | Có thể viết kịch bản sớm, nhưng phải có bản dựng tích hợp mới kết luận đạt |
| Quyết định chuyển triển khai | Cần duyệt phạm vi và xác nhận phép đo | Đây là cổng quản trị của tình huống, phải ghi rõ người quyết định |

Nếu một phần có thể làm bằng dữ liệu giả trước khi API sẵn sàng, ghi rõ “có thể xây dựng với dữ liệu giả; kiểm thử tích hợp còn bị chặn”. Đừng báo rằng toàn bộ công việc không thể bắt đầu khi thực tế chỉ có một đầu ra bị chặn.

### 7.3. Thuộc tính không thay thế mô tả

Người phụ trách là đầu mối chịu trách nhiệm kéo việc đến kết quả, không có nghĩa họ làm mọi thao tác. Người duyệt thiết kế, PM và người kiểm thử có thể khác người phụ trách.

Trong mô phỏng, dùng nhãn gọn như `training`, `q01`, `accessibility` nếu môi trường thử cho phép. Chọn mức ưu tiên bằng lý do sản phẩm; không đổi tất cả thành khẩn cấp để tạo cảm giác quan trọng. Ước lượng phải do nhóm thực hiện với hiểu biết về phạm vi, không sao chép số tuần-người từ một bài chấm phương án sang từng issue.

## 8. Liên kết thiết kế đủ để người nhận thực hiện

### 8.1. Một link đúng file chưa chắc đủ

Một file Figma có thể chứa nhiều hướng thử, nhiều trang cũ và các frame có tên tương tự. Liên kết bàn giao nên đi kèm:

- Đúng frame, section hoặc điểm bắt đầu prototype của luồng cần thực hiện.
- Tên trạng thái mà frame đại diện.
- Phiên bản hoặc mốc thiết kế được thống nhất cho lần bàn giao.
- AC liên quan và khác biệt với bản trước.
- Chú thích hành vi không thể suy ra từ ảnh tĩnh.
- Quyền xem phù hợp cho người triển khai và người kiểm thử.

Liên kết đến thiết kế là một phần của đặc tả; nó không thay thế AC. Ảnh một nút bị vô hiệu hóa không giải thích được phía xử lý đã cấp thưởng hay chỉ đang chờ.

### 8.2. Bảng gắn thiết kế vào issue

Các ô như `<DÁN_LINK_FRAME_CHO_KET_QUA>` trong mẫu dưới là chỗ điền dành cho người áp dụng, không phải liên kết thật. Trước khi bàn giao, thay bằng link đã kiểm tra quyền truy cập. Không tạo URL giả trông như một bản thiết kế đã tồn tại.

| Nhãn tham chiếu | Đích cần liên kết | Hành vi cần chú thích | Gắn vào |
|---|---|---|---|
| F-01 | `<DÁN_LINK_FRAME_CHO_KET_QUA>` | Đang chờ khác chưa xác định thế nào | SIM-102, SIM-103 |
| F-02 | `<DÁN_LINK_FRAME_DA_XAC_NHAN>` | Hiện Q01 và 100 vàng; không thêm bước đóng hộp thoại bắt buộc | SIM-103 |
| F-03 | `<DÁN_LINK_PROTOTYPE_TRA_CUU>` | Mở lại sau gián đoạn, chưa kết nối và đã lấy được kết quả | SIM-104 |
| F-04 | `<DÁN_LINK_CHU_THICH_TIEP_CAN>` | Nội dung đọc, thứ tự đọc, tiêu điểm và thời điểm thông báo | SIM-105, SIM-106 |

Linear có tích hợp xem trước Figma trong nội dung và plugin giúp liên kết issue từ phía Figma. Bản xem trước có thể giữ ảnh tại thời điểm chèn, không tự phản ánh mọi thay đổi sau đó; có thể cần làm mới thủ công. Vì vậy phải mở đúng thiết kế và đối chiếu phiên bản, không lấy ảnh xem trước làm căn cứ duy nhất. Xem [Linear: Figma, phần preview và refresh](https://linear.app/docs/figma#embed-figma-previews).

Không mở công khai file thiết kế chỉ để làm preview hoạt động. Nếu quyền truy cập hoặc tích hợp chưa phù hợp, giữ liên kết được phân quyền cùng ghi chú trạng thái thiếu; xử lý quyền theo quy trình của nhóm. Có ảnh xem trước không chứng minh mọi người đã có quyền đọc đúng tài liệu gốc.

### 8.3. Từ prototype đến ứng dụng

Prototype hỗ trợ kiểm tra luồng, chẳng hạn quan sát hành động đầu tiên của người thử khi mất phản hồi: nhấn lại, tìm lịch sử hay thoát màn. Ghi hành động quan sát được trước khi kết luận họ “không hiểu”.

Prototype không chứng minh:

- Nhấn lại không làm cấp thưởng thêm.
- Kết quả sống qua lần đóng/mở ứng dụng.
- Trình đọc màn hình thông báo đúng khi ứng dụng nhận dữ liệu thật.
- Các sự kiện đo lường được gửi và đếm đúng.

Những điểm đó cần kiểm thử trên bản ứng dụng và, khi cần, đối chiếu dữ liệu do người có quyền thực hiện. Trong issue, phân biệt rõ “đã thử luồng trên Figma” với “AC đã đạt trên bản dựng”.

## 9. Thao tác mô phỏng trong Linear và cổng bàn giao

Chỉ thực hiện trong môi trường thử đã được cho phép. Tên menu có thể khác theo cấu hình và ngôn ngữ; nếu thiếu quyền hoặc cấu hình, ghi thiếu thay vì tự đổi thiết lập của nhóm thật.

1. **Đọc quyết định trước khi tạo việc.** Kiểm tra phạm vi, ngoài phạm vi, PRD, thiết kế và danh sách câu hỏi mở. Ghi rõ Jira là nguồn trạng thái triển khai.
2. **Chọn cấu trúc.** Dùng issue cha cùng các việc con ở bảng minh họa, hoặc project nếu cần quản lý phạm vi lớn hơn.
3. **Tạo issue nháp.** Linear hỗ trợ mở cửa sổ tạo issue bằng `C` hoặc nút tạo issue. Chọn đúng team thử, đặt tiêu đề và dán nội dung đã chuẩn bị. Tham khảo [Linear: Creating issues](https://linear.app/docs/creating-issues).
4. **Thêm các việc con cần thiết.** Trên parent, có thể dùng `Add sub-issues`. Kiểm tra lại người phụ trách và thuộc tính từng việc; không coi việc tạo sub-issue là đã phân công đúng. Xem [Linear: Create a sub-issue](https://linear.app/docs/parent-and-sub-issues#create-a-sub-issue).
5. **Gắn thiết kế và AC.** Thay chỗ điền bằng link thật trong môi trường học được phép dùng; mở thử link với quyền người nhận. Không sao chép dữ liệu nội bộ không cần thiết.
6. **Thêm quan hệ có lý do.** Kiểm tra chiều của quan hệ chặn; không chỉ liệt kê tên issue trong một ghi chú.
7. **Rà soát cùng người nhận.** Nhờ người nhận diễn đạt lại hành vi với mất phản hồi, nhấn lại và mở lại ứng dụng. Một chỗ họ phải đoán là một chỗ đặc tả cần làm rõ.
8. **Ghi kết quả duyệt ở đúng nơi.** Trong tình huống, quyết định phạm vi và phiên bản PRD được lưu ở Confluence; trạng thái giao việc triển khai chỉ cập nhật ở Jira theo người được phân quyền. Linear vẫn là bản học tập.

### Workflow minh họa không phải workflow mặc định

Nhóm học có thể mô phỏng các trạng thái “Nháp → Sẵn sàng rà soát → Đang thực hiện giả lập → Chờ nghiệm thu → Hoàn tất giả lập”. Đây là tên do nhóm tự đề xuất, không phải những trạng thái mặc định mà người học chắc chắn sẽ nhìn thấy. Nếu không được phép sửa workflow, ghi chúng trong bảng bài tập thay vì đổi cấu hình.

Trước khi đặt một việc vào trạng thái sẵn sàng trong bài tập, cần có:

- Đầu ra, phạm vi và ngoài phạm vi rõ ràng.
- Một người phụ trách; người duyệt sản phẩm và kiểm thử được xác định.
- PRD và thiết kế được chỉ rõ phiên bản hoặc ghi rõ còn thiếu.
- AC không mâu thuẫn; ngoại lệ bắt buộc không bị bỏ.
- Phụ thuộc, đầu ra đang chờ và câu hỏi mở được ghi minh bạch.
- Không còn placeholder quan trọng bị nhầm là tài liệu đã sẵn sàng.

Khi mô phỏng nghiệm thu, phải gắn từng AC với bằng chứng. Linear có tùy chọn tự động đóng parent hoặc các sub-issue theo trạng thái của nhau; không nên coi một lần tự chuyển trạng thái là bằng chứng đã kiểm thử tích hợp. Xem [Linear: Status automation](https://linear.app/docs/parent-and-sub-issues#status-automation).

“Xong issue” cũng không tự có nghĩa sản phẩm đã tạo ra giá trị hoặc đã phát hành cho mọi người. Theo dõi kết quả sau ra mắt vẫn cần kế hoạch đo riêng.

## 10. Sản phẩm mẫu: gói bàn giao Q01 từ bằng chứng đến cổng duyệt

### 10.1. Bối cảnh và đầu vào

Đầu vào gồm PV01–PV05 ở mục 3, luật **M01 / Q01 một lần / 100 vàng**, cùng giả định học tập đã chọn hướng xác nhận tại màn chơi và cho tra cứu lại. Nhóm cần chuyển hướng này thành một gói có thể rà soát trước khi giao đội phát triển. Đây là **sản phẩm đầu ra hoàn chỉnh ở mức tài liệu mô phỏng**, không phải hồ sơ đã được duyệt hoặc bằng chứng ứng dụng đã đạt AC. Không có URL thiết kế hay tên người thật trong dữ liệu đầu vào, nên kết quả đúng phải chỉ rõ cổng còn đóng thay vì bịa link hoặc ghi đã sẵn sàng triển khai.

Trước hết, người rà soát sửa bản tóm tắt AI để không đưa kết luận sai vào backlog:

| Nhận định cần kiểm tra | Kết luận phù hợp | Ảnh hưởng tới đầu việc |
|---|---|---|
| Cả năm người muốn hộp thoại bắt buộc | Không có căn cứ; trái với ý PV03 | Không đưa thành yêu cầu nghiệm thu |
| PV02 cần thấy vàng đã cộng | Có câu nguồn PV02 | Mô tả kết quả cần nhìn thấy, không tự đồng nhất với hộp thoại |
| PV01 đã được cộng hai lần | Không có căn cứ; không nối được PV01 với P01 | Không tạo issue “sửa lỗi cộng hai lần cho PV01” như một sự cố đã xác nhận |
| Cần tra cứu sau gián đoạn | Có PV04; PV01 giúp nêu bối cảnh hiểu nhầm | Có việc về lối tra cứu và trạng thái chưa xác định |
| Có thể bỏ thông báo âm thanh | Không được hỗ trợ; PV05 nêu vấn đề ngược lại | AC về trình đọc màn hình và kiểm thử ứng dụng vẫn bắt buộc |

Một gói bàn giao đạt cần giữ được khác biệt giữa sự thật, diễn giải và giả định học tập. Không thay “được đề xuất” bằng “được người dùng yêu cầu” chỉ vì câu đó xuất hiện trong bản AI.

### 10.2. Đầu ra: hợp đồng bàn giao và bảng quyết định

| Trường của gói | Nội dung đã soạn trong mô phỏng |
|---|---|
| Ý tưởng | IDEA-Q01: Làm rõ trạng thái nhận Q01; nhu cầu và mã PV theo bảng nguồn, dự kiến liên kết HTS-241 |
| Nguồn trạng thái triển khai | Chỉ Jira / HTS-241 có thẩm quyền; mã này là minh họa, chưa khẳng định bản ghi tồn tại |
| Hồ sơ quyết định | PRD-Q01 v0.2 đề xuất, lưu vết ở Confluence; PM duyệt phạm vi và người phụ trách phân tích xác nhận phép đo; hiện chờ cả hai |
| Parent mô phỏng | SIM-101 ở mục 5.3; đầu mối tích hợp chịu trách nhiệm kết quả xuyên suốt; AC-01 đến AC-07 là bộ nghiệm thu ở mục 6.1 |
| Việc con | SIM-102 đến SIM-107 ở mục 7.1, có đầu ra và vai trò; không dùng trạng thái của chúng để báo tiến độ thật |
| Phụ thuộc | SIM-102 chặn tích hợp SIM-103/104; SIM-105 liên quan hai luồng; kết luận SIM-106 chờ bản dựng tích hợp và kết quả các phần cần thử |
| Phạm vi | Xác nhận ngay tại màn chơi, tra cứu sau gián đoạn, xử lý trạng thái và khả năng tiếp cận; không đổi luật thưởng hoặc ví vàng |
| Chỉ số | Tỷ lệ tài khoản đủ điều kiện có `confirmed` sau `eligible` trong tối đa 60 giây; đếm tài khoản duy nhất, không bắt buộc `tap`, phân ngày theo `eligible` ở UTC+7; chưa đặt mục tiêu tăng trưởng |
| Thiết kế | D0.2 minh họa; F-01 chờ/chưa xác định, F-02 đã xác nhận tại màn chơi, F-03 tra cứu, F-04 chú thích trình đọc; chưa có link thật và chưa kiểm tra quyền |
| Cổng bàn giao | Chưa chuyển triển khai: còn chờ duyệt, xác nhận phép đo, liên kết thiết kế đúng phiên bản và phân công người thật theo quy trình nhóm |

Bảng sau là đặc tả hành vi chung gắn vào parent; người phát triển không phải suy đoán từ trạng thái issue:

| Trạng thái/đầu vào | Sự kiện | Kết quả cần có | Việc và AC kiểm chứng |
|---|---|---|---|
| Đủ điều kiện, chưa có kết quả đáng tin cậy | Gửi yêu cầu nhận Q01 | Hiển thị đang chờ theo thiết kế, chưa nói đã nhận | SIM-102/103, AC-03 |
| Phía xử lý đã ghi 100 vàng nhưng mất phản hồi | Người chơi nhấn lại | Lấy lại cùng kết quả, tổng số lần cấp Q01 trong M01 vẫn là một; không chặn vào trận sau | SIM-102/103/106, AC-01/02 |
| Chưa biết phía xử lý đã ghi hay chưa | Yêu cầu hết thời gian chờ | Chuyển sang chưa xác định, có cách tra cứu/kết nối lại; không tự suy ra thành công hoặc thất bại | SIM-102/104, AC-03 |
| Ứng dụng đóng trước khi hiển thị kết quả | Mở lại khi chưa có mạng, rồi kết nối lại | Ban đầu thể hiện giới hạn dữ liệu; sau khi lấy được kết quả thì phản ánh đúng kết quả lưu, không cấp thêm | SIM-104/106, AC-04 |
| Trình đọc đang bật, kết quả mới được xác nhận | Trạng thái giao diện được cập nhật | Thông báo trạng thái và 100 vàng; giữ điều hướng và tiêu điểm theo đặc tả | SIM-105/106, AC-05/06 |
| Đã xác nhận nhận Q01 | Phản hồi cũ đến muộn hoặc tải lại cùng kết quả | Không đảo về chưa nhận và không thông báo như một phần thưởng mới | SIM-102/103/106, AC-07 |

**Điểm phân tích thiết kế:**

1. Giữ parent nghiệm thu kết quả chung để việc con UI và dữ liệu không kết thúc riêng lẻ mà bỏ sót đóng/mở ứng dụng.
2. Tách “đang chờ”, “chưa xác định” và “đã xác nhận” vì mất phản hồi không cho biết phía xử lý đã cấp thưởng hay chưa. Hai nhánh mất phản hồi phải được thử riêng.
3. Gắn F-02 với xác nhận tại màn chơi và F-03 với tra cứu sau gián đoạn để đáp ứng PV02/PV04 mà không ép PV03 đóng hộp thoại.
4. Giữ AC khả năng tiếp cận trên parent dù có SIM-105 riêng, vì chia trách nhiệm không được biến yêu cầu bắt buộc thành phần tùy chọn.

### 10.3. Kết thúc kịch bản và xử lý ngoại lệ

Trong lượt rà soát giả lập, người kiểm thử hỏi: “SIM-103 hoàn tất thì SIM-101 đã đạt chưa?” Người phụ trách đối chiếu AC-04 và AC-05: chưa có bằng chứng mở lại ứng dụng và trình đọc trên bản dựng, nên **chưa nghiệm thu parent**. Nếu tự động hóa làm parent đổi trạng thái, ghi sai lệch trong bản mô phỏng và rà lại cấu hình được phép; không dùng nó thay quyết định kiểm thử và không cập nhật Jira theo bản sao này.

Đầu ra cuối của lượt soạn là gói **chờ rà soát**, với các mục thiếu được giao đúng vai trò: PM xử lý duyệt phạm vi, người phụ trách phân tích xác nhận phép đo, thiết kế cung cấp tham chiếu được phân quyền, kiểm thử chuẩn bị ma trận AC–ca thử–bằng chứng. Chỉ sau cổng duyệt mới chuyển tài liệu cho đội phát triển theo quy trình và cập nhật trạng thái tại Jira. Khi thực sự có bản dựng, người kiểm thử điền kết quả từng AC rồi người có thẩm quyền quyết định nghiệm thu. Kịch bản dừng ở một quyết định trung thực, không dựng sẵn kết quả “đạt” khi chưa thực hiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Jira ghi chưa làm, Linear ghi xong và cả hai được dùng để báo tiến độ | Sao chép backlog nhưng không chọn thẩm quyền, khiến người nhận tin hai phiên bản khác nhau | Ghi Jira là nguồn trạng thái triển khai ở đầu issue; gắn Linear nhãn mô phỏng, không bật đồng bộ hoặc lấy tiến độ từ bản này |
| Đóng parent vì mọi việc con đã đóng | Nhầm hoàn tất từng phần hoặc tự động chuyển trạng thái với nghiệm thu tích hợp; mở lại ứng dụng vẫn có thể sai | Gắn từng AC parent với bằng chứng trên bản dựng, để người được phân công kết luận; thiếu AC-04/05 thì chưa nghiệm thu dù việc con đã đóng |
| Phát triển dùng frame mới, kiểm thử dùng ảnh preview cũ | Không giữ mốc thiết kế nên hai bên triển khai/đánh giá hai hành vi khác nhau | Ghi frame, phiên bản, AC bị ảnh hưởng và lý do đổi; mở thiết kế gốc, kiểm tra quyền và làm mới preview khi phù hợp |
| AC chỉ nói “nhận thành công, không có lỗi” | Chỉ thử mạng ổn nên bỏ mất lỗi suy đoán thành công hoặc cấp lại khi mất phản hồi | Viết riêng ca đã ghi/chưa ghi kết quả, nhấn lại, đóng/mở và phản hồi đến muộn; kiểm tra Q01 một lần, 100 vàng |
| Dùng prototype làm bằng chứng trình đọc màn hình đạt | Chú thích thiết kế không chứng minh thông báo động trên ứng dụng; PV05 có thể vẫn không nghe kết quả | Ghi bản dựng, thiết bị, cấu hình trình đọc, bước thử, nội dung nghe được và hành vi tiêu điểm; nghiệm thu AC-05/06 trên ứng dụng |
| Issue chỉ ghi “làm nút”, “gọi API”, “thêm sự kiện” | Tách theo thao tác nhưng mất mục tiêu; mỗi bên làm đúng phần mình mà người chơi vẫn không biết kết quả | Đặt đầu ra quan sát được cho từng việc, chỉ ra AC đóng góp; parent giữ kết quả xuyên suốt và ngoài phạm vi |

## Bài thực hành

Năm bài dưới đây độc lập, sắp xếp từ mô tả cơ bản đến tổng hợp. Mỗi bài dùng luật **M01, tài khoản đủ điều kiện nhận Q01 một lần, 100 vàng**. Làm trên giấy hoặc tài liệu mô phỏng; không cần đăng nhập, tạo bản ghi thật hay gửi dữ liệu tới AI. Các mã SIM, IDEA và HTS chỉ là mã minh họa.

### Bài 1. Lập nguồn thông tin và ý tưởng có bằng chứng

**Đầu vào:** PV02 cần xem vàng trước khi rời màn; PV03 không muốn đóng hộp thoại; PV04 cần xem lại; PV05 không nghe thông báo sau đang chờ. Bản AI nói “cả năm muốn hộp thoại”, “PV02 bị trừ vàng”, “GD01 chứng minh cộng hai lần cho PV01”. Không có khóa nối PV với P01; chỉ câu ẩn danh và mã PV được phép thử AI. Nhóm dùng Jira Product Discovery, Jira, Confluence và Linear mô phỏng.

**Đầu ra:** Viết hợp đồng nguồn thông tin 4 dòng; soạn ý tưởng “Làm rõ trạng thái nhận Q01” có vấn đề, bằng chứng và liên kết dự kiến HTS-241; lập 3 dòng sửa nhận định AI, nêu nội dung phải loại khỏi đầu vào AI. Không biến giải pháp thành yêu cầu của tất cả người tham gia.

### Bài 2. Phân rã một phạm vi đã cho

**Đầu vào:** Giả định học tập đã chọn xác nhận tại màn chơi, không hộp thoại bắt buộc, có tra cứu sau gián đoạn. Các vai trò sẵn có: đầu mối tích hợp, kỹ thuật, thiết kế, ứng dụng, kiểm thử và phân tích. Cần chốt quy tắc trạng thái trước tích hợp; có thể xây UI với dữ liệu giả trong lúc chờ. Jira là nguồn trạng thái thật, Linear chỉ để mô phỏng.

**Đầu ra:** Soạn parent có mục tiêu, trong/ngoài phạm vi, người phụ trách, PRD đề xuất v0.2 và bộ AC tóm tắt; tách ít nhất 4 việc con có vai trò và đầu ra; chỉ rõ 2 quan hệ chặn hoặc liên quan cùng lý do và phần việc vẫn có thể làm trước. Không tự đặt tên người hoặc lịch cam kết.

### Bài 3. Đặc tả các trường hợp biên

**Đầu vào:** Cùng một yêu cầu nhận Q01 có thể đã được ghi 100 vàng nhưng mất phản hồi, hoặc chưa ghi gì; người chơi nhấn lại rồi đóng/mở ứng dụng. Một phản hồi cũ có thể đến sau khi giao diện đã xác nhận. Trình đọc màn hình đang bật nhưng bản hiện tại chỉ đọc “đang chờ”.

**Đầu ra:** Viết ít nhất 4 AC Cho trước–Khi–Thì, bao phủ nhấn lại ở cả hai nhánh đã ghi/chưa rõ kết quả, đóng/mở ứng dụng, trình đọc màn hình và phản hồi đến muộn. Nêu bằng chứng kiểm thử cần có cho mỗi AC; phân biệt kết luận đối chiếu bản ghi được phân quyền với dữ liệu được phép đưa vào AI.

### Bài 4. Rà soát thiết kế và thay đổi PRD

**Đầu vào:** PRD v0.1 đề xuất hộp thoại bắt buộc. PV02 cần xem vàng, PV03 muốn tiếp tục chơi, PV04 cần tra cứu, PV05 cần nghe trạng thái mới. Thiết kế D0.2 đề xuất hai luồng xác nhận tại màn chơi và tra cứu sau gián đoạn; một ảnh preview D0.1 còn trong issue, chưa có link frame được kiểm tra quyền. PM chưa duyệt v0.2, người phân tích chưa xác nhận phép đo.

**Đầu ra:** Lập bảng ít nhất 4 dòng AC–luồng/frame cần tham chiếu–hành vi cần chú thích–bằng chứng; ghi một dòng nhật ký thay đổi PRD nêu phiên bản, lý do, mã PV, vai trò duyệt và tình trạng. Kết luận được/chưa được chuyển triển khai, kèm cách xử lý ảnh cũ mà không mở công khai thiết kế.

### Bài 5. Tổng hợp gói bàn giao và cổng nghiệm thu

**Đầu vào:** Gói nháp có ý tưởng IDEA-Q01, parent SIM-101 và việc triển khai minh họa HTS-241. AI chỉ đề xuất “thành công thì hiện hộp thoại, phản hồi nhanh hơn”; người rà soát có PV01–PV05 ở mục 3.1, không được nối danh tính với P01. Chỉ số được yêu cầu là tài khoản có `confirmed` sau `eligible` tối đa 60 giây, không cần `tap`, UTC+7. Việc con đã đóng trong bảng mô phỏng, nhưng chưa có bằng chứng kiểm thử đóng/mở hoặc trình đọc trên bản ứng dụng; chưa có duyệt phạm vi hay xác nhận phép đo.

**Đầu ra:** Soạn danh mục gói bàn giao gồm bảng nguồn, PRD, thiết kế, bản ghi Jira/Linear, nhật ký AI/con người và cổng duyệt. Viết đủ định nghĩa tử số, mẫu số, đơn vị đếm, cửa sổ và mốc ngày của chỉ số; ghi ít nhất 3 dòng nhật ký sửa AI có lý do. Nêu phần nào đang thiếu, ai xử lý và vì sao chưa thể nghiệm thu hoặc chuyển triển khai. Không dùng trạng thái “đã đóng” để bịa kết quả thử nghiệm.

## Câu hỏi tự kiểm tra

1. Khi nào nên dùng parent/sub-issue thay vì tạo project? Quan hệ parent có tự chứng minh sự phụ thuộc không?
2. Vì sao “làm theo Figma” và Definition of Done chung chưa đủ làm điều kiện chấp nhận cho Q01?
3. Nếu Linear mô phỏng ghi hoàn tất nhưng Jira ghi chưa làm, nguồn nào dùng để báo trạng thái triển khai? Việc thay công cụ thật có nằm trong bài học này không?
4. Vì sao preview Figma hiện đúng hình vẫn chưa chứng minh thiết kế bàn giao đã đúng phiên bản và người nhận có quyền xem?
5. Chỉ có một ý kiến PV05 thì có thể hạ yêu cầu trình đọc màn hình để tăng điểm ưu tiên không? Cần bằng chứng gì để nghiệm thu?
6. Ngưỡng 60 giây trong phép đo có tự trở thành cam kết kỹ thuật hoặc chứng minh đã cấp thưởng đúng không? Khi nào không được ghi “đã nhận” trên giao diện?

## Đáp án gợi ý

Các đáp án là mẫu nội dung và cách suy luận, không xác nhận đã tạo issue, đã duyệt hoặc đã kiểm thử thành công.

<details>
<summary>Đáp án 5 bài thực hành</summary>

### Bài 1

Hợp đồng nguồn thông tin có thể viết:

1. Jira Product Discovery giữ ý tưởng, nhu cầu và mã bằng chứng được phép dùng; dự kiến liên kết việc HTS-241.
2. Jira là nguồn duy nhất quản lý trạng thái giao việc triển khai.
3. Confluence giữ phiên bản PRD, người duyệt và lý do thay đổi, không giữ một backlog cạnh tranh.
4. Linear chỉ mô phỏng cùng phạm vi, không giao việc, không đồng bộ trạng thái hoặc báo tiến độ thật.

**Ý tưởng mẫu:** “Làm rõ trạng thái nhận Q01: người chơi cần biết kết quả ở màn hiện tại và tra cứu sau gián đoạn mà không bị cản việc tiếp tục chơi. Bằng chứng: PV02, PV03, PV04; PV05 nêu yêu cầu kiểm tra thông báo bằng trình đọc màn hình. Giả thuyết giải pháp cần rà soát: xác nhận trong màn và lối tra cứu, không đồng nhất nhu cầu với hộp thoại bắt buộc. Việc triển khai dự kiến: Jira / HTS-241, mã minh họa chưa có URL thật.”

| AI ghi | Sửa thành | Vì sao |
|---|---|---|
| Cả năm muốn hộp thoại | PV02 muốn xem kết quả; PV03 không muốn thêm bước đóng hộp thoại | Không có đồng thuận về cách hiển thị; phải giữ hai nhu cầu cạnh nhau |
| PV02 bị trừ vàng | Bỏ nhận định này, giữ đúng câu về xem số vàng đã cộng | Không có câu nguồn hỗ trợ việc mất vàng |
| GD01 chứng minh cộng hai lần cho PV01 | Không kết luận sự cố hay danh tính; người có quyền rà GD01 riêng | Không có khóa nối PV01–P01; GD01 không là bằng chứng cộng hai lần |

Chỉ dùng câu ẩn danh và mã PV trong đầu vào thử AI; loại GD01, mã tài khoản, tên, liên hệ và bản ghi âm. Mục tiêu là giữ dấu vết nguồn mà không chia sẻ dữ liệu vượt quyền.

### Bài 2

**Parent mẫu:** “SIM-101, mô phỏng: Làm rõ kết quả Q01 tại màn chơi và sau gián đoạn”. Đầu mối tích hợp chịu trách nhiệm kết quả chung. Trong phạm vi: trạng thái chờ/chưa xác định/đã xác nhận, tra cứu, thông báo tiếp cận; ngoài phạm vi: đổi 100 vàng, thêm lần nhận hoặc thiết kế lại ví. PRD v0.2 là bản đề xuất, chờ PM duyệt và phân tích xác nhận phép đo. Jira / HTS-241 giữ trạng thái thật. Bộ AC phải giữ Q01 một lần trong M01, không suy đoán thành công khi mất phản hồi, phục hồi khi mở lại, đọc trạng thái và không đảo kết quả bởi dữ liệu cũ.

| Việc con mẫu | Vai trò phụ trách | Đầu ra |
|---|---|---|
| SIM-102 chốt quy tắc trạng thái | Kỹ thuật, phối hợp PM | Bảng chờ/chưa xác định/đã xác nhận và quy tắc dữ liệu cũ |
| SIM-103 xác nhận tại màn chơi | Ứng dụng | Luồng hiển thị không chặn trận sau, gắn AC-01/03/07 |
| SIM-104 tra cứu sau gián đoạn | Ứng dụng | Lối truy cập và kết quả đúng sau đóng/mở, gắn AC-02/04 |
| SIM-105 thông báo tiếp cận | Ứng dụng, phối hợp thiết kế | Nội dung đọc, thứ tự và tiêu điểm, gắn AC-05/06 |
| SIM-106 kiểm thử tích hợp | Kiểm thử | Ma trận từng AC, bản dựng, kết quả, lỗi còn mở |
| SIM-107 xác nhận phép đo | Phân tích | Định nghĩa và kế hoạch đối chiếu sự kiện trước bàn giao |

Ví dụ hai quan hệ: SIM-103/104 **bị chặn phần tích hợp bởi SIM-102** vì cần biết khi nào được hiện đã nhận; SIM-105 **liên quan SIM-103/104** vì chia sẻ luồng điều hướng nhưng không cần chờ để chuẩn bị chú thích. UI với dữ liệu giả và thiết kế ca thử có thể làm trước. Không đánh dấu toàn bộ công việc bị chặn nếu chỉ phần tích hợp chờ đầu ra.

### Bài 3

Một AC đầy đủ cho nhấn lại sau khi đã ghi nhận:

```text
Cho trước:
Tài khoản đủ điều kiện trong M01 đã gửi yêu cầu nhận Q01.
Phía xử lý đã ghi nhận 100 vàng, nhưng ứng dụng chưa nhận được phản hồi.

Khi:
Người chơi nhấn lại và ứng dụng lấy lại kết quả.

Thì:
Chỉ có một lần cấp Q01 trong M01.
Giao diện phản ánh kết quả đã nhận, không coi lần nhấn sau là phần thưởng mới.
Người dùng vẫn có thể vào trận tiếp theo theo phạm vi được duyệt.

Bằng chứng:
Kết quả kiểm thử ứng dụng và kết luận đối chiếu bản ghi do người có quyền kiểm tra.
```

AC này chưa thay thế thử nghiệm khi phía xử lý chưa ghi kết quả. Bộ bổ sung tối thiểu gồm:

| AC | Cho trước | Khi | Thì | Bằng chứng và lý do |
|---|---|---|---|---|
| B3-02 | Chưa có căn cứ đã ghi nhận Q01 | Mất phản hồi rồi nhấn lại mà vẫn chưa lấy được kết quả | Hiện chưa xác định, không tự nói đã nhận/chưa từng nhận; nếu sau đó xác nhận thành công thì chỉ một lần cấp 100 vàng | Kiểm thử nhánh chưa ghi và nhánh chưa biết; đối chiếu có quyền để không dùng sự im lặng làm bằng chứng |
| B3-03 | Đóng ứng dụng trước khi nhìn thấy kết quả | Mở lại khi mất mạng, rồi kết nối và tra cứu | Có lối tra cứu, báo giới hạn dữ liệu trước khi lấy được kết quả; sau đó hiển thị đúng, không cấp lại | Bản dựng và ca đóng/mở với hai trạng thái đã ghi/chưa ghi, vì dữ liệu cũ có thể khác kết quả cuối |
| B3-04 | Trình đọc bật, đang ở trạng thái chờ | Nhận kết quả hợp lệ và tiếp tục điều hướng | Đọc trạng thái cùng 100 vàng, không bắt đóng hộp thoại và không kéo tiêu điểm ngoài đặc tả | Thử trên ứng dụng, ghi thiết bị/trình đọc/nội dung nghe/tiêu điểm; prototype chưa đủ chứng minh |
| B3-05 | Đã hiển thị đã nhận Q01 | Phản hồi cũ đến muộn hoặc cùng kết quả tải lại | Không đảo về chưa nhận và không thông báo thành lần thưởng mới | Kiểm thử đảo thứ tự phản hồi và tải lại vì kết quả đến sau chưa chắc mới hơn |

Người có quyền giữ bản ghi chi tiết ở nơi hạn chế truy cập; issue chỉ dẫn vị trí phù hợp và kết luận kiểm tra. Không đưa dữ liệu giao dịch, mã tài khoản hoặc GD01 vào đầu vào AI. Luật thưởng không thay đổi bởi số lần nhấn hoặc số lần hiển thị.

### Bài 4

| AC liên quan | Luồng / tham chiếu cần có | Chú thích phải giữ | Bằng chứng cần bổ sung |
|---|---|---|---|
| AC-01 | Xác nhận trong màn / F-02 D0.2 | Hiện Q01, 100 vàng, không hộp thoại bắt buộc | Link frame đúng phiên bản, kiểm tra quyền; bản dựng cho hành vi thật |
| AC-03 | Xác nhận trong màn / F-01 D0.2 | Chờ khác chưa xác định, không suy đoán thành công | Frame hai trạng thái và ca mất phản hồi trên ứng dụng |
| AC-04 | Tra cứu sau gián đoạn / F-03 D0.2 | Mở lại khi mất mạng và khi đã lấy được kết quả | Prototype cho đường đi; kiểm thử ứng dụng cho lưu/khôi phục kết quả |
| AC-05/06 | Cả hai luồng / F-04 D0.2 | Nội dung đọc, thời điểm, thứ tự và tiêu điểm | Chú thích thiết kế và kiểm thử trình đọc trên ứng dụng |

Nhật ký có thể ghi: “v0.1 → v0.2, đề xuất bỏ hộp thoại bắt buộc và bổ sung tra cứu/thông báo tiếp cận; căn cứ PV02/PV03/PV04/PV05; PM duyệt phạm vi, thiết kế rà hành vi, phân tích xác nhận phép đo; **chờ duyệt/chờ xác nhận**.”

Chưa chuyển triển khai vì chưa có quyết định phạm vi, phép đo và tham chiếu thiết kế được kiểm tra. Đánh dấu preview D0.1 là mốc cũ, xác định AC thay đổi, cung cấp link D0.2 được phân quyền rồi đối chiếu thiết kế gốc và làm mới preview phù hợp. Không mở công khai chỉ để hiển thị ảnh xem trước.

### Bài 5

Gói bàn giao tham khảo gồm:

- **Bảng nguồn:** từng nhận định gắn mã PV hoặc ghi không có nguồn; không nối danh tính và không khẳng định có lỗi cộng hai lần.
- **PRD:** v0.2 đề xuất, trong/ngoài phạm vi, chỉ số và các nhánh nhấn lại, đóng/mở, phản hồi đến muộn, khả năng tiếp cận.
- **Thiết kế:** hai luồng, trạng thái và chú thích; trước chuyển triển khai phải có liên kết đúng phiên bản và kiểm tra quyền người nhận.
- **Jira Product Discovery/Jira:** ý tưởng dự kiến liên kết việc HTS-241; chỉ Jira quản lý trạng thái triển khai. Chưa khẳng định liên kết thật đã tồn tại.
- **Linear:** parent, việc con, AC, phụ thuộc, vai trò và cảnh báo mô phỏng; không dùng trạng thái hoàn tất ở đây làm báo cáo tiến độ thật.
- **Nhật ký AI/con người:** ghi đề xuất, sửa đổi, căn cứ, vai trò rà soát; không đưa dữ liệu nhạy cảm vào gói thử AI.
- **Duyệt và nghiệm thu:** PM duyệt phạm vi, phân tích xác nhận phép đo trước chuyển đội phát triển; người kiểm thử chỉ điền kết quả sau khi thử thật, người được phân công quyết định nghiệm thu theo AC.

**Định nghĩa phép đo:** Mẫu số là số tài khoản đủ điều kiện trong nhóm và khoảng thời gian được phân tích, xác định tại `eligible`. Tử số là tài khoản trong mẫu số có ít nhất một `confirmed` **sau** `eligible` và cách không quá 60 giây. Đếm tài khoản duy nhất, khử xác nhận lặp, không bắt buộc `tap`; nhóm theo ngày của `eligible` ở UTC+7, nên xác nhận qua nửa đêm vẫn theo cửa sổ thời gian của tài khoản. Cửa sổ chỉ số không tự thành thời hạn kỹ thuật hoặc mục tiêu cải thiện đã duyệt. Người phân tích cần xác nhận cấu hình công cụ và nguồn dữ liệu trước dùng kết quả.

| AI đề xuất | Con người sửa | Căn cứ và lý do |
|---|---|---|
| Thành công thì hiện hộp thoại bắt buộc | Xác nhận trong màn không chặn, có tra cứu; giữ là đề xuất cần duyệt | PV02/PV03/PV04 không ủng hộ một cách hiển thị duy nhất |
| Phản hồi nhanh hơn | Viết định nghĩa tài khoản chuyển đổi eligible–confirmed trong 60 giây, không đặt tỷ lệ mục tiêu khi chưa có quyết định | Phép đo phải có mốc, đơn vị, cửa sổ; tốc độ cảm nhận cần kiểm chứng riêng |
| Chỉ mô tả lúc thành công | Thêm nhấn lại, chưa xác định, đóng/mở và thông báo trình đọc trên ứng dụng | PV01/PV04/PV05 và luật cấp thưởng đòi hỏi ngoại lệ có thể kiểm thử |

**Kết luận:** Giữ gói ở trạng thái chờ rà soát, chưa chuyển triển khai và chưa nghiệm thu. PM còn duyệt phạm vi, phân tích còn xác nhận phép đo, kiểm thử còn thu bằng chứng AC-04/05/06 trên bản dựng. Việc con đóng trong mô phỏng không giải quyết các thiếu hụt này; không tự cập nhật Jira hay dựng tên người/thời điểm phê duyệt.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Parent/sub-issue** phù hợp khi một kết quả cần chia cho nhiều người nhưng chưa cần quản lý thành dự án; **project** hữu ích khi có phạm vi/kết quả hoặc mốc lớn hơn. Parent nói về bao hàm, không chứng minh chặn việc; quan hệ chặn cần đầu ra và lý do cụ thể.
2. “Làm theo Figma” không chỉ ra trạng thái dữ liệu, nhấn lại hoặc nguồn xác nhận; Definition of Done chỉ giữ chuẩn chung của nhóm. Q01 vẫn cần AC riêng về một lần cấp, khôi phục sau gián đoạn và thông báo tiếp cận để hai người kiểm thử có cùng kết luận.
3. Dùng **Jira**, vì hợp đồng nguồn thông tin đã chọn nơi đó quản lý trạng thái triển khai. Linear là bản học tập, không có thẩm quyền ghi đè. Di chuyển công cụ thật là quyết định riêng, không được ngầm thực hiện trong bài.
4. Preview có thể là ảnh tại thời điểm chèn, còn thiết kế gốc đã đổi; nhìn thấy ảnh cũng không kiểm tra được quyền vào tài liệu gốc. Cần mở đúng frame, đối chiếu mốc thiết kế, quyền người nhận và làm mới preview khi cần theo quy trình.
5. Không. Khả năng tiếp cận là yêu cầu bắt buộc của tình huống, không được loại vì tần suất thấp trong mẫu nhỏ hoặc vì điểm ưu tiên. Nghiệm thu cần thử trên ứng dụng, ghi bản dựng, thiết bị, cấu hình trình đọc, nội dung thông báo, thứ tự và tiêu điểm.
6. Không: 60 giây là cửa sổ định nghĩa chỉ số, không phải cam kết kỹ thuật hay bằng chứng bản ghi cấp thưởng. Khi chưa có căn cứ xác nhận đáng tin cậy, giao diện không được tự ghi “đã nhận”; cần trạng thái chưa xác định và đường tra cứu để tránh kết luận sai khi mất phản hồi.

</details>

## Checklist nghiệm thu

- [ ] Đầu mỗi issue ghi rõ mô phỏng; Jira được chỉ định là nguồn trạng thái triển khai duy nhất, không có đồng bộ trạng thái ngầm.
- [ ] Mỗi nhận định sản phẩm dẫn mã PV hoặc được đánh dấu giả định; không có kết luận trừ vàng, cộng hai lần hay nối PV01–P01 không có căn cứ.
- [ ] Parent và việc con có đầu ra, một đầu mối chịu trách nhiệm, vai trò rà soát; không tự bịa tên người hoặc lịch cam kết.
- [ ] PRD ghi trong/ngoài phạm vi và giữ M01, Q01 một lần, 100 vàng; yêu cầu cấp đúng thưởng và khả năng tiếp cận không bị bỏ bởi điểm ưu tiên.
- [ ] AC phân biệt đã ghi nhưng mất phản hồi với chưa ghi/chưa biết; bao phủ nhấn lại, đóng/mở và phản hồi đến muộn.
- [ ] Từng AC liên kết ca thử và bằng chứng phù hợp; thiếu thử tích hợp thì không kết luận parent đạt chỉ vì việc con đóng.
- [ ] Các quan hệ chặn có đúng chiều, ghi đầu ra đang chờ; parent/sub-issue hoặc related không bị nhầm là phụ thuộc bắt buộc.
- [ ] Thiết kế trỏ đúng hai luồng, frame và phiên bản; trước bàn giao đã kiểm tra quyền, chú thích trạng thái và xử lý preview cũ.
- [ ] AC trình đọc được thử trên bản ứng dụng, có bản dựng, thiết bị, cấu hình, kết quả thông báo, thứ tự đọc và tiêu điểm; không chỉ có prototype.
- [ ] Chỉ số nêu tử số, mẫu số, tài khoản duy nhất, mốc eligible, UTC+7, cửa sổ 60 giây và không bắt buộc tap; mục tiêu hay cam kết chưa duyệt không được trình bày như đã chốt.
- [ ] Hồ sơ ghi phiên bản PRD, người/vai trò duyệt, lý do và bằng chứng thay đổi; PM duyệt phạm vi và phân tích xác nhận phép đo trước chuyển đội phát triển.
- [ ] Nhật ký AI/con người có sửa đổi và căn cứ; dữ liệu dùng thử AI chỉ gồm câu ẩn danh và mã PV, không có GD01 hay mã tài khoản.

## Ghi nhớ

Một đầu việc sẵn sàng bàn giao phải giữ được lý do sản phẩm, ranh giới quyết định, kết quả kiểm thử được và đường dẫn về đúng thiết kế. Công cụ giúp tổ chức thông tin; nhóm vẫn chịu trách nhiệm giữ chúng nhất quán và ghi trung thực những phần chưa được duyệt hoặc chưa kiểm thử.

## Tài liệu tham khảo

- [Linear: Issues và thao tác tạo issue](https://linear.app/docs/creating-issues): Tra yêu cầu về team, tiêu đề, trạng thái, mã issue và cách mở cửa sổ tạo issue.
- [Linear: Projects](https://linear.app/docs/projects): Tra cách dùng project để gom issue theo kết quả hoặc mốc hoàn thành, đối chiếu với phạm vi cần quản lý.
- [Linear: Parent and sub-issues](https://linear.app/docs/parent-and-sub-issues): Tra cách tạo việc con, thuộc tính kế thừa và tùy chọn tự động chuyển trạng thái parent/sub-issue.
- [Linear: Issue properties](https://linear.app/docs/issue-property): Tra workflow theo team, mức ưu tiên, nhãn và các quan hệ related/blocked/blocks.
- [Linear: Issue templates](https://linear.app/docs/issue-templates): Tra mẫu mô tả và thuộc tính có thể đặt trước, phân biệt mẫu chuẩn của nhóm với trường có sẵn của công cụ.
- [Linear: Figma](https://linear.app/docs/figma): Tra tích hợp preview, làm mới ảnh và plugin liên kết thiết kế với issue; không dùng preview thay việc xác minh phiên bản và quyền truy cập.
