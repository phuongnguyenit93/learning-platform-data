# Viết bản phân tích có kết luận, giới hạn và hành động đề xuất

> **Trọng tâm bài học:** Viết bản phân tích hành vi để người đọc biết nên quyết định gì, dựa trên bằng chứng nào và còn bất định ở đâu. **Nguyên tắc cốt lõi:** Mỗi khuyến nghị phải đi kèm phạm vi, giới hạn có hệ quả quyết định và điều kiện xem lại; chênh lệch quan sát không tự chứng minh tác động nhân quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đặt câu hỏi phân tích gắn với một quyết định cụ thể, thay vì chỉ mô tả dashboard.
- Viết kết luận phân biệt rõ sự kiện quan sát được, diễn giải và giả thuyết nguyên nhân.
- Trình bày mẫu số, đơn vị phân tích, cửa sổ quan sát và độ lớn chênh lệch để người khác kiểm tra được.
- Nêu giới hạn cùng ảnh hưởng của nó tới quyết định, không dùng câu “cần thêm dữ liệu” chung chung.
- Đề xuất hành động có người chịu trách nhiệm, điều kiện triển khai, chỉ số thành công và điểm xem xét lại.

Một phép thử ngắn: nếu bỏ toàn bộ biểu đồ, người đọc có còn biết nên làm gì, vì sao và chưa nên làm gì không? Nếu chưa, bản phân tích vẫn thiếu phần quan trọng.

## 1. Bắt đầu từ quyết định, không bắt đầu từ biểu đồ

Một bản phân tích hành vi không kết thúc ở câu “tỷ lệ chuyển đổi là 48%”. Người đọc cần biết con số đó trả lời câu hỏi sản phẩm nào, đáng tin đến đâu và có làm thay đổi quyết định hay không. Bản phân tích tốt biến dữ liệu thành một lựa chọn có thể thực hiện, nhưng không biến tương quan thành nguyên nhân hoặc che đi điều chưa biết.

Trong quản lý sản phẩm, tài liệu này nối việc quan sát hành vi với kiểm chứng giả thuyết, ưu tiên tính năng, điều chỉnh lộ trình và đo kết quả sau ra mắt. Giá trị của nó không nằm ở số biểu đồ mà ở khả năng giúp nhóm ra quyết định đúng mức bằng chứng hiện có.

Trước khi viết, hoàn thành câu sau:

> Nhóm cần quyết định **[lựa chọn gì]** cho **[nhóm người dùng nào]** trước **[mốc nào]**. Phân tích này kiểm tra **[câu hỏi]** để giảm rủi ro **[quyết định sai nào]**.

Ví dụ:

> Nhóm sản phẩm cần quyết định có ưu tiên thử nghiệm gợi ý mẫu dự án trong onboarding cho workspace mới hay không. Phân tích này kiểm tra khác biệt về kích hoạt giữa các cách khởi tạo và xác định bước nào cần điều tra thêm, tránh triển khai mặc định chỉ vì một nhóm đang có tỷ lệ cao hơn.

Câu hỏi “người dùng đang làm gì?” quá rộng cho một bản phân tích ra quyết định. Có thể thu hẹp thành:

1. Workspace mới rời luồng nhiều nhất ở bước nào trong bảy ngày đầu?
2. Chênh lệch giữa nhóm dùng mẫu và tạo trống có còn khi tách theo hình thức onboarding không?
3. Bằng chứng hiện tại đủ để triển khai rộng, chỉ đủ để thử nghiệm, hay chưa đủ để can thiệp sản phẩm?

Không phải phân tích nào cũng phải dẫn tới phát triển một tính năng. Kết quả hợp lý có thể là giữ nguyên, sửa đo lường, giảm phạm vi thử nghiệm hoặc dừng một ý tưởng.

### Luồng từ câu hỏi đến quyết định có điều kiện

```mermaid
flowchart TD
    A["Chốt quyết định và đối tượng"] --> B["Định nghĩa cohort, chỉ số và cửa sổ"]
    B --> C{"Dữ liệu đủ chất lượng?"}
    C -->|Chưa đạt| D["Khoanh vùng lỗi, sửa và tính lại"]
    D --> B
    C -->|Đạt| E["Tính phễu và so sánh phân nhóm"]
    E --> F["Viết kết luận cùng giới hạn"]
    F --> G{"Đủ bằng chứng cho hành động nào?"}
    G -->|Chưa đủ cho thay đổi| H["Giữ hiện trạng và kiểm chứng có mục tiêu"]
    G -->|Đủ theo tiêu chí đã định| I["Đề xuất triển khai có kiểm soát"]
    H --> J["Giao chủ trì, đầu ra và điểm xem lại"]
    I --> J
    J --> K["Cập nhật quyết định khi có bằng chứng mới"]
```

Nhánh kiểm tra chất lượng là một cổng quyết định: không dùng số liệu đang lỗi để cam kết lợi ích. Nhánh bằng chứng không mặc định dẫn tới triển khai; trong PlanFlow, dữ liệu hiện có dẫn tới kiểm chứng, không tới bật mẫu bắt buộc.

### Hợp đồng phân tích tối thiểu

| Thành phần | Cần ghi rõ | Nếu bỏ qua |
|---|---|---|
| Quyết định | Các lựa chọn đang cân nhắc, ai quyết định | Người đọc thấy nhiều số nhưng không biết dùng vào đâu |
| Đơn vị phân tích | Người dùng, tài khoản, workspace hay phiên | Một tổ chức đông người có thể bị đếm thành nhiều quan sát độc lập |
| Tập đủ điều kiện | Ai được tính vào và ai bị loại | Mẫu số thay đổi khiến tỷ lệ không còn so sánh được |
| Thời gian | Kỳ gia nhập, múi giờ, thời điểm chốt và cửa sổ theo dõi | Nhóm mới chưa đủ thời gian có vẻ chuyển đổi kém hơn |
| Định nghĩa kết quả | Sự kiện, thứ tự, số lần, thời hạn | “Kích hoạt” có thể mang nhiều nghĩa khác nhau |
| Nguồn và chất lượng | Bảng/sự kiện, cách khử trùng, lỗ hổng đã biết | Không truy vết được cách tính |
| Mức khẳng định | Mô tả, quan hệ hay tác động nhân quả | Khuyến nghị mạnh hơn bằng chứng |

## 2. Tách bốn lớp trong lập luận

Bốn lớp dưới đây thường bị trộn thành một câu quá chắc chắn.

| Lớp | Ví dụ | Cách viết phù hợp |
|---|---|---|
| Quan sát | Nhóm chọn mẫu có tỷ lệ kích hoạt 60%, nhóm tạo trống 40% | Nêu số, mẫu số và thời gian |
| Diễn giải | Cách khởi tạo có liên hệ với khả năng hoàn tất onboarding | Giới hạn vào tập dữ liệu đã quan sát |
| Giả thuyết | Mẫu có thể giúp giảm công sức thiết lập ban đầu | Dùng “có thể”, nêu cách kiểm chứng |
| Hành động | Ưu tiên kiểm chứng gợi ý mẫu thay vì bật mặc định cho tất cả | Gắn quyết định với bằng chứng và rủi ro |

Câu không đạt:

> Mẫu dự án làm tăng kích hoạt 50%, nên đưa mẫu thành mặc định ngay.

Câu đạt hơn:

> Trong cohort đã quan sát, nhóm tự chọn mẫu có tỷ lệ kích hoạt cao hơn 20 điểm phần trăm. Do cách khởi tạo không được phân ngẫu nhiên và cơ cấu onboarding khác nhau, chưa thể quy chênh lệch này cho mẫu. Đề xuất kiểm chứng gợi ý mẫu bằng thử nghiệm có đối chứng trước khi cân nhắc mở rộng.

Từ “do”, “nhờ”, “khiến” hoặc “tác động” hàm ý nguyên nhân. Chỉ nên dùng khi thiết kế và các giả định của phân tích hỗ trợ được kết luận đó. Chỉ số có ý nghĩa thống kê, nếu có, cũng không tự giải quyết được thiên lệch tự chọn hay lỗi đo lường.

## 3. Tình huống xuyên suốt: onboarding của sản phẩm quản lý công việc

Toàn bộ số liệu dưới đây là **dữ liệu giả lập phục vụ học tập**, không phải kết quả của một sản phẩm thật.

Sản phẩm **PlanFlow** giúp một nhóm lập dự án và phân công công việc. Nhóm sản phẩm đang cân nhắc ưu tiên luồng gợi ý mẫu dự án. Người tạo workspace hiện có thể tự chọn bắt đầu từ mẫu hoặc tạo dự án trống.

### 3.1. Phạm vi và định nghĩa

- **Đơn vị phân tích:** workspace; một workspace chỉ được đếm một lần ở mỗi bước.
- **Cohort:** 1.200 workspace mới tạo từ 01/05/2026 đến hết 14/05/2026, múi giờ UTC+7, đã loại workspace nội bộ và bot trước khi lập mẫu số.
- **Chốt dữ liệu:** 22/05/2026. Mọi workspace trong cohort đều đã có đủ bảy ngày theo dõi.
- **Cửa sổ:** từ thời điểm tạo workspace, bao gồm thời điểm bắt đầu và không bao gồm thời điểm tròn 7 × 24 giờ sau đó. Đây không phải “trong tuần lịch”.
- **Kích hoạt:** tạo dự án đầu tiên, tạo ít nhất ba công việc trong dự án đó, sau đó gửi ít nhất một lời mời thành viên hợp lệ, theo đúng thứ tự và trong cùng cửa sổ bảy ngày.
- **Phân nhóm cách khởi tạo:** lựa chọn đầu tiên của người tạo workspace, ghi trước bước tạo dự án; có đủ giá trị cho cả 1.200 workspace. Không phân nhóm lại theo hành vi xảy ra sau kích hoạt.
- **Onboarding có hướng dẫn:** workspace được bố trí phiên hướng dẫn trước khi bắt đầu; nhóm còn lại là tự phục vụ. Biến này không phải việc có hoàn thành phiên hướng dẫn sau đó hay không.
- **Quy tắc đếm:** sự kiện trùng được loại theo mã sự kiện; các bước gắn với cùng workspace và cùng dự án đầu tiên. Sự kiện thử lại không làm tăng số workspace.

Trong tình huống này, kiểm tra kỹ thuật xác nhận đủ trường bắt buộc và không phát hiện sự cố ghi nhận trong kỳ. Điều đó không chứng minh rằng định nghĩa kích hoạt là đại diện hoàn hảo cho giá trị người dùng nhận được. “Gửi lời mời” chưa đồng nghĩa với “cộng tác thành công”.

### 3.2. Phễu trong bảy ngày đầu

Các hàng là **phễu có thứ tự**: một workspace chỉ vào hàng sau khi đã hoàn tất các bước trước trong cửa sổ quan sát.

| Bước | Tất cả | Chọn mẫu | Tạo trống |
|---|---:|---:|---:|
| Workspace mới đủ điều kiện | 1.200 | 480 | 720 |
| Tạo dự án đầu tiên | 960 | 456 | 504 |
| Tạo ít nhất ba công việc trong dự án | 720 | 360 | 360 |
| Gửi lời mời sau các bước trên: kích hoạt | 576 | 288 | 288 |

Từ bảng này:

- Tạo dự án trên tổng cohort: 960 / 1.200 = **80%**.
- Tạo ba công việc trên số đã tạo dự án: 720 / 960 = **75%**.
- Gửi lời mời trên số đã tạo ba công việc: 576 / 720 = **80%**.
- Kích hoạt trên tổng cohort: 576 / 1.200 = **48%**.

Hai bước đầu mỗi bước mất 240 workspace; bước cuối mất 144. Bước từ tạo dự án sang tạo ba công việc có tỷ lệ tiếp tục thấp nhất, 75%, nhưng không phải bước duy nhất đáng xem xét. Phải kết hợp quy mô rơi rụng, giá trị người dùng và khả năng can thiệp, không chọn ưu tiên chỉ bằng một tỷ lệ.

### 3.3. Chênh lệch thô theo cách khởi tạo

| Cách khởi tạo | Kích hoạt / workspace | Tỷ lệ |
|---|---:|---:|
| Chọn mẫu | 288 / 480 | 60% |
| Tạo trống | 288 / 720 | 40% |

Hai cách biểu đạt chênh lệch đều đúng nhưng không thay thế nhau:

```text
Chênh lệch tuyệt đối = 60% - 40% = 20 điểm phần trăm
Chênh lệch tương đối so với nhóm tạo trống = (60% - 40%) / 40% = 50%
```

Không viết “cao hơn 20%” nếu ý muốn nói 20 điểm phần trăm. Không gọi mức 50% này là mức tăng do tính năng tạo ra, vì đây là so sánh quan sát giữa những nhóm tự chọn.

Cũng không lấy 20 điểm phần trăm nhân với 720 workspace để dự báo số kích hoạt tăng thêm nếu buộc tất cả dùng mẫu. Phép nhân ấy ngầm giả định chính mẫu tạo ra toàn bộ chênh lệch và người bị chuyển sang mẫu sẽ phản ứng như người tự chọn, trong khi chưa có bằng chứng cho cả hai giả định.

### 3.4. Tách theo hình thức onboarding

| Hình thức onboarding | Chọn mẫu: kích hoạt / tổng | Tỷ lệ | Tạo trống: kích hoạt / tổng | Tỷ lệ |
|---|---:|---:|---:|---:|
| Có hướng dẫn | 210 / 300 | 70% | 84 / 120 | 70% |
| Tự phục vụ | 78 / 180 | 43,3% | 204 / 600 | 34% |
| Tổng | 288 / 480 | 60% | 288 / 720 | 40% |

Nhóm chọn mẫu có tỷ trọng onboarding có hướng dẫn là 300 / 480 = **62,5%**. Nhóm tạo trống chỉ có 120 / 720 = **16,7%**. Vì vậy, so sánh tổng hai nhóm còn trộn lẫn khác biệt lớn về cơ cấu onboarding.

Trong nhóm có hướng dẫn, tỷ lệ quan sát bằng nhau. Trong nhóm tự phục vụ, nhóm chọn mẫu cao hơn khoảng **9,3 điểm phần trăm**. Đây là lý do cần điều chỉnh cách diễn đạt kết luận, không phải bằng chứng cuối cùng rằng mẫu chỉ có tác dụng ở nhóm tự phục vụ. Tách một biến chưa loại được các khác biệt khác như kinh nghiệm, mục đích sử dụng hoặc quy mô nhóm.

## 4. Viết kết luận: trả lời câu hỏi và đặt ranh giới

Một kết luận có thể dùng cấu trúc:

> **Trong phạm vi nào**, dữ liệu cho thấy **điều gì**, với **độ lớn bao nhiêu**. Điều này ủng hộ **quyết định mức nào**, nhưng chưa cho phép kết luận **điều gì**.

Áp dụng vào PlanFlow:

> Trong 1.200 workspace mới có đủ bảy ngày theo dõi, tỷ lệ kích hoạt là 48%. Nhóm tự chọn mẫu đạt 60%, so với 40% của nhóm tạo trống, nhưng cơ cấu onboarding khác nhau đáng kể; chênh lệch chỉ còn khoảng 9,3 điểm phần trăm trong phân nhóm tự phục vụ và bằng 0 trong phân nhóm có hướng dẫn. Kết quả ủng hộ việc ưu tiên kiểm chứng hỗ trợ khởi tạo cho nhóm tự phục vụ, chưa đủ để quy lợi ích cho mẫu hoặc triển khai mẫu bắt buộc.

Kết luận này làm ba việc:

1. Trả lời câu hỏi kinh doanh bằng một phán đoán có ích, không lặp lại mọi hàng dữ liệu.
2. Đưa giới hạn quan trọng ngay bên cạnh phát hiện, để người đọc không tách một con số khỏi ngữ cảnh.
3. Phân biệt “đáng ưu tiên kiểm chứng” với “đã chứng minh nên triển khai”.

### Mức chắc chắn phải gắn với từng phát biểu

Không nên đóng dấu cả báo cáo là “độ tin cậy cao”. Một báo cáo có thể có nhiều mức chắc chắn:

- **Chắc trong dữ liệu đã chốt:** 576 trên 1.200 workspace đạt định nghĩa kích hoạt.
- **Có bằng chứng mô tả:** các nhóm lựa chọn cách khởi tạo có tỷ lệ khác nhau trong cohort này.
- **Chưa xác lập:** mẫu là nguyên nhân tạo ra chênh lệch.
- **Chưa quan sát:** thay đổi cách khởi tạo sẽ cải thiện giữ chân hoặc doanh thu.

Nếu báo cáo có khoảng tin cậy hoặc sai số ước lượng, cần nêu đối tượng đang suy rộng và giả định tính toán. Khoảng tin cậy không xử lý hộ lỗi định nghĩa, thiếu sự kiện hoặc yếu tố gây nhiễu. Với toàn bộ cohort đã quan sát, tỷ lệ mô tả là tỷ lệ của cohort đó; điều còn bất định là khả năng suy rộng sang kỳ khác và tác động của một can thiệp tương lai.

## 5. Viết giới hạn có ích cho quyết định

Giới hạn tốt trả lời đủ ba câu:

> Chúng ta chưa biết gì? Điều đó có thể làm kết luận lệch như thế nào? Cần làm gì hoặc tránh làm gì vì giới hạn ấy?

| Giới hạn trong tình huống | Ảnh hưởng tới quyết định | Cách xử lý phù hợp |
|---|---|---|
| Người tạo tự chọn mẫu hoặc tạo trống | Khác biệt về nhu cầu, động lực có thể giải thích một phần chênh lệch | Không gọi chênh lệch là tác động; thiết kế phép kiểm chứng có đối chứng |
| Cơ cấu onboarding rất khác nhau | So sánh tổng có thể dẫn tới ưu tiên sai đối tượng | Trình bày phân nhóm; xét nhóm tự phục vụ như đối tượng kiểm chứng ban đầu |
| Chỉ có cohort hai tuần | Hành vi có thể phụ thuộc mùa vụ, chiến dịch thu hút hoặc cơ cấu khách hàng trong kỳ | Không suy rộng như quy luật lâu dài; kiểm tra sự ổn định qua các cohort tiếp theo |
| Kết quả chỉ trong bảy ngày | Kích hoạt chưa chứng minh giữ chân hoặc khả năng trả phí | Theo dõi thêm kết quả dài hạn khi cohort đủ thời gian |
| Chỉ số dùng hành vi gửi lời mời | Có thể tăng lời mời nhưng không tăng cộng tác có giá trị | Bổ sung chỉ số chất lượng, không tối ưu lời mời đơn thuần |
| Chưa định giá chi phí triển khai | Tín hiệu hành vi chưa đủ để cam kết một hạng mục lớn trên lộ trình | Ước lượng công sức và so với các ưu tiên khác trước khi phát triển |

Tránh cách viết:

> Dữ liệu có thể có sai số, cần nghiên cứu thêm.

Câu đó đúng với hầu hết mọi phân tích nhưng không giúp ai quyết định. Tốt hơn:

> Chưa có dữ liệu giữ chân đủ thời gian cho toàn bộ cohort. Vì vậy, báo cáo chỉ đề xuất thử nghiệm tác động lên kích hoạt; không dùng kết quả hiện tại để dự báo doanh thu hay bỏ chỉ số giữ chân khỏi kế hoạch đánh giá.

### Không giấu giới hạn quan trọng ở phụ lục

Nếu một giới hạn làm thay đổi quyết định, đưa nó vào tóm tắt hoặc đặt sát phát hiện liên quan. Chi tiết kỹ thuật có thể ở phụ lục, nhưng người chỉ đọc trang đầu vẫn phải hiểu rằng đây là dữ liệu quan sát chứ không phải kết quả thử nghiệm ngẫu nhiên.

Ngược lại, không cần chất đầy danh sách các rủi ro tưởng tượng không liên quan. Nêu giới hạn cụ thể, hệ quả và cách xử lý để giữ tài liệu tập trung.

## 6. Đề xuất hành động: từ ý tưởng thành việc có thể theo dõi

“Cải thiện onboarding” không phải một hành động đủ rõ. Một đề xuất tốt gồm:

```text
Làm gì + cho ai + ai chịu trách nhiệm + điều kiện bắt đầu
+ đo bằng gì + khi nào xem lại + điều gì khiến giữ, dừng hoặc đổi hướng
```

Trong quản lý sản phẩm, nên tách ba loại việc:

- **Làm rõ dữ liệu:** sửa định nghĩa, xác minh sự kiện, phân biệt nhóm người dùng.
- **Giảm bất định về vấn đề/giải pháp:** quan sát phiên sử dụng được phép, phỏng vấn, thử nguyên mẫu hoặc thực nghiệm.
- **Thay đổi sản phẩm:** phát triển, ra mắt theo giai đoạn và theo dõi kết quả.

Không gom cả ba thành một hạng mục “triển khai mẫu dự án”. Làm vậy bỏ qua những điều kiện cần để biết triển khai có đúng hay không.

### Đề xuất cho tình huống PlanFlow

Các vai trò và thời hạn dưới đây là **kế hoạch minh họa**, không phải công việc đã được giao thật.

| Ưu tiên | Việc đề xuất | Chủ trì | Đầu ra và mốc xem lại | Điều kiện chuyển bước |
|---|---|---|---|---|
| 1 | Kiểm tra lại chuỗi sự kiện và định nghĩa phân nhóm trên dữ liệu gốc | Chuyên viên phân tích, cùng kỹ sư dữ liệu | Bảng đối soát và đặc tả chỉ số trong hai ngày làm việc sau khi nhận việc | Không còn lỗi có thể đổi kết luận chính; nếu có, sửa và tính lại trước |
| 2 | Tìm hiểu khó khăn ở bước tạo dự án và ba công việc của nhóm tự phục vụ | Nhà thiết kế, phối hợp nghiên cứu người dùng | Ghi nhận về nhu cầu và điểm vướng trong một tuần | Xác định vấn đề mà gợi ý mẫu có thể giải quyết; ghi cả trường hợp không phù hợp |
| 3 | Chuẩn bị thử nghiệm gợi ý mẫu, vẫn giữ quyền tạo trống | Quản lý sản phẩm, kỹ sư và chuyên viên phân tích | Phương án thử nghiệm, công sức và quy tắc đánh giá trước khi phát triển | Chỉ chạy khi đo được, đủ năng lực triển khai và phù hợp ưu tiên hiện tại |
| 4 | Theo dõi kết quả dài hạn của các cohort đủ thời gian | Chuyên viên phân tích và quản lý sản phẩm | Bản cập nhật giữ chân/cộng tác sau khi đủ cửa sổ quan sát | Không tuyên bố thành công dài hạn chỉ từ kích hoạt |

Thứ tự này thể hiện mức bằng chứng và phụ thuộc, không chỉ một điểm ưu tiên cơ học. Nếu đối soát phát hiện dữ liệu sai nghiêm trọng, việc phát triển phải chờ. Nếu nghiên cứu cho thấy người dùng không hiểu giá trị cộng tác, một mẫu đẹp hơn có thể không phải giải pháp đúng.

### Đo thành công của hành động, không chỉ đo việc đã làm

Với thử nghiệm gợi ý mẫu:

- **Đối tượng dự kiến:** workspace mới tự phục vụ đủ điều kiện; cần định nghĩa trước khi phân nhóm.
- **Đơn vị phân ngẫu nhiên và phân tích:** workspace, để các thành viên cùng nhóm không thấy các biến thể mâu thuẫn. Cần xem xét thêm nếu cùng một tổ chức có nhiều workspace tương tác với nhau.
- **Chỉ số chính:** tỷ lệ kích hoạt trong bảy ngày theo cùng một định nghĩa, tính trên tất cả workspace được phân vào mỗi nhánh đủ điều kiện, không chỉ những workspace thực sự bấm dùng mẫu.
- **Chỉ số chẩn đoán:** tỷ lệ tạo dự án và tạo ba công việc để hiểu can thiệp thay đổi bước nào.
- **Chỉ số bảo vệ:** lỗi thiết lập, dự án bị xóa sớm, lời mời bị báo không mong muốn hoặc không hợp lệ; theo dõi chất lượng cộng tác khi đủ thời gian.
- **Quy tắc quyết định:** thống nhất trước mức cải thiện tối thiểu đáng đầu tư, ngưỡng chất lượng không được vi phạm, cỡ mẫu và thời gian cần thiết. Không chọn quy tắc sau khi đã nhìn kết quả.

Ví dụ, nhóm có thể thống nhất mức cải thiện đáng đầu tư là **4 điểm phần trăm** cho chỉ số chính. Đây là **ngưỡng lựa chọn minh họa**, chưa phải hiệu quả dự báo, chưa phải ngưỡng ý nghĩa thống kê và chưa đủ để xác định cỡ mẫu. Cần dùng baseline đúng của đối tượng thử nghiệm; không tự lấy tỷ lệ 48% của cả cohort thay cho baseline nhóm tự phục vụ.

Cần quy định cả trường hợp chưa rõ kết quả: giữ nguyên phiên bản hiện tại, tiếp tục tới mốc đã định nếu còn hợp lệ, hoặc dừng để thiết kế lại. “Không có bằng chứng cải thiện” không đồng nghĩa “đã chứng minh hai cách hoàn toàn như nhau”.

## 7. Cấu trúc bản phân tích dễ đọc và kiểm tra được

Một bản phân tích có thể ngắn, nhưng nên có thứ tự đọc rõ ràng:

1. **Tóm tắt quyết định:** kết luận chính, khuyến nghị và giới hạn lớn nhất.
2. **Câu hỏi và phạm vi:** đang giải quyết việc gì, ai thuộc dữ liệu, thời gian nào.
3. **Bằng chứng chính:** vài bảng/biểu đồ cần thiết và cách diễn giải.
4. **Giới hạn:** chúng thay đổi mức khẳng định ra sao.
5. **Hành động đề xuất:** ai làm gì, điều kiện, chỉ số và mốc xem lại.
6. **Phần kiểm tra lại:** định nghĩa chỉ số, nguồn, quy tắc đếm và cách tái lập.

### Chọn biểu đồ theo lập luận

- **Phễu:** dùng khi cần chỉ rõ bước tiếp tục và rơi rụng; ghi rõ phễu có thứ tự hay chỉ là số người làm từng hành vi độc lập.
- **Cột so sánh:** phù hợp cho tỷ lệ giữa các nhóm; hiển thị cả mẫu số, không chỉ phần trăm.
- **Bảng phân nhóm:** tốt khi người đọc cần thấy cơ cấu onboarding như tình huống này.
- **Đường theo thời gian:** dùng để kiểm tra độ ổn định, nhưng không so cohort đã đủ bảy ngày với cohort chưa đủ bảy ngày.

Tiêu đề nên nói rõ điều người đọc cần thấy, chẳng hạn: “Chênh lệch thô đi kèm khác biệt lớn về cơ cấu onboarding”, thay vì chỉ “Activation chart”. Không dùng biểu đồ cắt trục hoặc màu sắc khiến khoảng cách trông lớn hơn bản chất.

Mỗi bằng chứng chính nên được giới thiệu bằng một câu kết luận, sau đó mới đưa bảng hoặc biểu đồ hỗ trợ. Không buộc người đọc tự đoán vì sao một biểu đồ xuất hiện.

## 8. Sản phẩm mẫu: bản phân tích gửi nhóm sản phẩm

> **Mẫu dưới đây sử dụng tình huống giả lập ở trên.** Nó minh họa một bản ghi nhớ quyết định, không phải thông báo rằng một thử nghiệm đã được duyệt hoặc đã chạy.

### Có nên ưu tiên gợi ý mẫu dự án cho workspace mới?

**Khuyến nghị:** ưu tiên kiểm chứng hỗ trợ khởi tạo cho nhóm tự phục vụ, nhưng chưa chuyển mẫu dự án thành mặc định bắt buộc. Bằng chứng hiện tại cho thấy một cơ hội đáng nghiên cứu, chưa xác lập tác động nhân quả của mẫu.

**Phạm vi:** 1.200 workspace mới từ 01–14/05/2026, múi giờ UTC+7, đã loại nội bộ và bot; dữ liệu chốt ngày 22/05/2026. Đơn vị phân tích là workspace. Mỗi workspace có đủ bảy ngày để hoàn tất chuỗi tạo dự án đầu tiên, tạo ít nhất ba công việc trong dự án đó và gửi lời mời hợp lệ sau các bước này.

**Ba phát hiện chính:**

1. Có 576/1.200 workspace kích hoạt, tương đương **48%**. Từ tạo dự án đến tạo ba công việc, tỷ lệ tiếp tục là 720/960 = **75%**, thấp nhất trong các bước của phễu. Hai bước đầu mỗi bước đều mất 240 workspace, nên cần xem cả mức rơi rụng tuyệt đối lẫn nguyên nhân.
2. Nhóm chọn mẫu đạt 288/480 = **60%**, nhóm tạo trống đạt 288/720 = **40%**. Chênh lệch mô tả là **20 điểm phần trăm**, không phải hiệu quả đã chứng minh của tính năng.
3. Cơ cấu onboarding khác nhau: 62,5% nhóm chọn mẫu có hướng dẫn, so với 16,7% nhóm tạo trống. Khi tách nhóm, tỷ lệ ở hai cách khởi tạo cùng bằng 70% trong onboarding có hướng dẫn; ở nhóm tự phục vụ, tỷ lệ là 43,3% so với 34%.

**Diễn giải:** dữ liệu ủng hộ việc xem xét kỹ trải nghiệm khởi tạo của nhóm tự phục vụ. Giả thuyết cần kiểm chứng là một gợi ý mẫu phù hợp giúp giảm công sức tạo các công việc đầu tiên. Chưa có bằng chứng rằng buộc dùng mẫu sẽ đem lại mức chênh lệch 20 điểm phần trăm đang quan sát.

**Giới hạn ảnh hưởng quyết định:** người dùng tự chọn cách khởi tạo; tách theo onboarding chưa loại hết khác biệt về nhu cầu và kinh nghiệm. Cohort chỉ bao phủ hai tuần. Chỉ số kích hoạt ghi nhận gửi lời mời, chưa chứng minh cộng tác có chất lượng, giữ chân hoặc doanh thu. Vì vậy, không dùng kết quả này để dự báo doanh thu hoặc cam kết triển khai rộng.

**Hành động đề xuất:** chuyên viên phân tích và kỹ sư dữ liệu xác minh đặc tả chỉ số trước; nhà thiết kế tìm hiểu điểm vướng ở hai bước đầu; quản lý sản phẩm cân đối công sức rồi quyết định có chuẩn bị thử nghiệm gợi ý mẫu cho nhóm tự phục vụ hay không. Thử nghiệm cần giữ lựa chọn tạo trống, đo kích hoạt bảy ngày, có chỉ số bảo vệ và quy tắc quyết định thống nhất trước khi chạy.

**Điểm xem lại:** xem lại sau khi hoàn thành đối soát và tìm hiểu người dùng. Nếu không tìm thấy vấn đề mà mẫu giải quyết được, hoặc chưa đo được kết quả đáng tin, không chuyển thẳng sang phát triển. Nếu chạy thử nghiệm, chỉ đánh giá chính thức khi đủ thời gian và mẫu theo thiết kế; kết quả dài hạn được cập nhật khi cohort đủ thời gian.

**Khả năng kiểm tra lại:** các bảng nguồn và quy tắc đếm của tình huống nằm tại mục 3 của bài này. Trong tài liệu làm việc thật, phần này cần dẫn đến truy vấn/phiên bản báo cáo, từ điển sự kiện, thời điểm chốt và các kiểm tra chất lượng mà nhóm có quyền truy cập. Không dùng một đường dẫn chưa tồn tại như bằng chứng đã được kiểm tra.

### Vì sao bản mẫu được thiết kế như vậy?

1. **Đặt khuyến nghị trước chi tiết:** người quyết định có thể nhận ra ngay mức hành động được đề xuất, còn các bảng ở mục 3 cho phép kiểm tra lại lập luận. Bản tóm tắt không cần chép toàn bộ phễu nhưng không được bỏ mẫu số của các phát hiện chính.
2. **Đặt giới hạn sát kết luận:** khác biệt cơ cấu onboarding làm thay đổi cách sử dụng con số 20 điểm phần trăm. Để giới hạn ở cuối phụ lục sẽ khiến người đọc dễ nhầm đây là hiệu quả của mẫu.
3. **Tách kiểm tra dữ liệu, nghiên cứu và phát triển:** mỗi bước có đầu ra riêng để không biến một tín hiệu quan sát thành cam kết lộ trình. Ngưỡng 4 điểm phần trăm chỉ là lựa chọn minh họa cho thiết kế tương lai, không phải kết quả đã đạt.
4. **Giữ khả năng đảo ngược quyết định:** vẫn cho phép tạo trống, đo chỉ số bảo vệ và quy định điểm xem lại. Điều này giảm rủi ro tối ưu kích hoạt bằng một trải nghiệm không phù hợp với một phần người dùng.

### Bộ quy tắc xử lý và nhánh ngoại lệ

Bảng dưới là phần có thể chuyển giao cùng bản phân tích. Các điều kiện giả định trong bảng không có nghĩa là PlanFlow đã gặp lỗi hoặc đã chạy thử nghiệm.

| Điều kiện kiểm tra | Kết luận được phép ghi | Hành động và chủ trì đề xuất | Điều kiện xem lại |
|---|---|---|---|
| Dữ liệu đủ bảy ngày, đối soát đạt, nhưng cách khởi tạo do người dùng tự chọn | Tỷ lệ khác nhau trong cohort; chưa xác lập nguyên nhân | PM và nhà thiết kế kiểm chứng vấn đề của nhóm tự phục vụ; chuyên viên phân tích chuẩn bị phương án đo | Có bằng chứng về điểm vướng và thiết kế kiểm chứng khả thi mới cân nhắc phát triển |
| Phát hiện một nhóm workspace chưa đủ bảy ngày | Chưa thể so tỷ lệ kích hoạt bảy ngày của nhóm đó với cohort đã đủ thời gian | Chuyên viên phân tích tách nhóm chưa trưởng thành khỏi phép so sánh chính, ghi rõ số lượng và chờ đủ cửa sổ | Tính lại trên cùng điều kiện theo dõi; không âm thầm đổi mẫu số của báo cáo cũ |
| Phát hiện thiếu sự kiện hoặc sai định nghĩa có thể đổi kết luận | Số liệu và khuyến nghị liên quan đang chờ xác minh | Kỹ sư dữ liệu phối hợp chuyên viên phân tích sửa lỗi; PM chưa dựa vào tỷ lệ lỗi để duyệt triển khai | Đối soát đạt, tái lập được bảng và cập nhật phiên bản báo cáo |
| Nghiên cứu không tìm thấy vấn đề mà mẫu giải quyết được | Giả thuyết giải pháp chưa được hỗ trợ bởi bằng chứng thu thập | PM chưa đẩy mẫu lên lộ trình chỉ vì chênh lệch thô; xem lại giả thuyết vấn đề | Có giả thuyết thay thế kèm cách kiểm chứng, không tự gán nguyên nhân mới |

**Ngoại lệ minh họa có đầu vào và đầu ra rõ:** sau khi chia sẻ báo cáo, nhóm phát hiện 80 workspace trong một bản cập nhật mới chỉ được theo dõi ba ngày. Chưa biết bao nhiêu trong 80 workspace đã kích hoạt nên không thể tự tính một tỷ lệ bảy ngày mới. Chuyên viên phân tích phải kiểm tra chúng có thuộc mẫu số công bố hay không, xác định kết quả của tập đủ thời gian, rồi phát hành bản cập nhật ghi phạm vi thay đổi; trong lúc đó, tạm treo khuyến nghị nào phụ thuộc vào tỷ lệ bị ảnh hưởng. Không trừ 80 khỏi mẫu số nhưng giữ nguyên tử số 576, vì hai số sẽ không còn cùng một tập.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Chỉ báo tỷ lệ, không báo số lượng | 6/10 và 600/1.000 cùng là 60% nhưng mức ổn định rất khác | Ghi tử số, mẫu số và phạm vi |
| Chọn nhóm theo việc đã hoàn thành | Dùng kết quả tương lai để giải thích chính kết quả đó | Xác định nhóm trước thời điểm kết quả hoặc nêu rõ đây chỉ là mô tả hậu nghiệm |
| Thay đổi mẫu số giữa hai biểu đồ | Tạo ra chênh lệch giả | Nêu tập đủ điều kiện và lý do loại trừ ở từng phép tính |
| Đếm sự kiện thay vì workspace | Người thao tác nhiều chi phối kết luận về số nhóm kích hoạt | Dùng đơn vị phù hợp câu hỏi, khử trùng đúng khóa |
| Gọi mọi khác biệt là “insight” | Một bảng mô tả chưa chỉ ra ý nghĩa quyết định | Viết điều gì thay đổi trong lựa chọn và vì sao |
| Chọn riêng phân nhóm đẹp nhất sau khi xem nhiều nhóm | Dễ nhầm dao động ngẫu nhiên thành cơ hội chắc chắn | Nêu đây là phát hiện khám phá; kiểm chứng trên dữ liệu hoặc thử nghiệm tiếp theo |
| Viết “người dùng không hiểu sản phẩm” chỉ từ điểm rơi | Log cho biết hành vi, thường không cho biết động cơ | Gọi đó là giả thuyết và bổ sung bằng chứng phù hợp |
| Đưa một khuyến nghị rất lớn sau bằng chứng yếu | Chi phí cơ hội và rủi ro vượt mức thông tin đang có | Chọn hành động nhỏ, có thể đảo ngược để giảm bất định |
| Đo thành công bằng số hạng mục đã giao | Triển khai xong không đồng nghĩa người dùng có thêm giá trị | Gắn việc triển khai với kết quả và chỉ số bảo vệ |

Đặc biệt tránh đổi câu hỏi sau khi thấy dữ liệu mà không nói rõ. Nếu ban đầu hỏi về mọi workspace nhưng cuối cùng chỉ bàn nhóm tự phục vụ, hãy giải thích đây là hướng ưu tiên kiểm chứng được gợi ra từ phân tích, không phải âm thầm thay đối tượng để kết quả trông tốt hơn.

## Bài thực hành

Bốn bài dưới đây độc lập; mỗi bài cung cấp dữ kiện và đầu ra riêng. Mọi số liệu bổ sung đều là giả lập cho bài tập, không phải kết quả mới của PlanFlow.

### Bài 1. Viết bằng chứng đúng đơn vị

**Đầu vào:** một cohort đủ bảy ngày có nhóm chọn mẫu kích hoạt 288/480 workspace, nhóm tạo trống 288/720; người tạo tự chọn cách khởi tạo.

**Đầu ra:** tính hai tỷ lệ, chênh lệch tuyệt đối và tương đối với nhóm tạo trống làm mốc. Viết một câu mô tả đủ mẫu số và một câu nêu điều chưa được chứng minh. Không suy ra số kích hoạt tăng thêm khi chuyển người dùng sang mẫu.

### Bài 2. Xử lý cohort chưa đủ thời gian

**Đầu vào:** báo cáo chốt ngày 10/06/2026, UTC+7. Cohort A có 400 workspace, tất cả đã được theo dõi trọn bảy ngày, trong đó 180 kích hoạt đúng định nghĩa. Cohort B có 300 workspace, tất cả mới được theo dõi ba ngày, hiện có 90 workspace hoàn tất chuỗi hành vi. Hai cohort đã loại bot và nội bộ, sự kiện không có lỗi đã biết.

**Đầu ra:** tính tỷ lệ được phép gọi là kích hoạt bảy ngày, viết lời cảnh báo khi trình bày hai cohort cạnh nhau và đề xuất một cách so sánh hợp lệ. Nêu rõ vì sao chưa được kết luận cohort B kém hơn 15 điểm phần trăm về kích hoạt bảy ngày.

### Bài 3. Sửa giới hạn và giao hành động

**Đầu vào:** báo cáo cho một sản phẩm khác ghi “mức kích hoạt tăng sau khi đổi onboarding nên bản mới hiệu quả”. Trước thay đổi: 200/500 workspace kích hoạt; sau thay đổi: 275/500. Cả hai cohort đủ bảy ngày, nhưng chiến dịch thu hút khách mới cũng đổi cùng thời điểm. Chưa có thử nghiệm ngẫu nhiên, chưa xác minh hai kỳ dùng cùng đặc tả sự kiện. Chưa có dữ liệu giữ chân đủ thời gian.

**Đầu ra:** viết một kết luận mô tả đúng, lập ba dòng “giới hạn → ảnh hưởng quyết định → hành động”. Chọn một việc cần làm trước và chỉ rõ vai trò chủ trì, điều kiện bắt đầu, đầu ra và điểm xem lại. Không coi thay đổi chiến dịch là nguyên nhân đã được chứng minh của chênh lệch.

### Bài 4. Rút gọn mà không làm sai ý

**Đầu vào:** dùng dữ liệu PlanFlow ở mục 3: 1.200 workspace mới đủ bảy ngày; nhóm chọn mẫu 288/480 kích hoạt, nhóm tạo trống 288/720. Có hướng dẫn: 210/300 và 84/120; tự phục vụ: 78/180 và 204/600. Người dùng tự chọn cách khởi tạo; chưa có thử nghiệm hoặc phỏng vấn đã thực hiện. Một bên liên quan nhắn:

> “Nhóm dùng mẫu cao hơn 50%, vậy tuần tới đưa mẫu thành mặc định cho tất cả nhé?”

**Đầu ra:** chuẩn bị bốn phần:

1. Một đoạn trả lời 100–150 từ gồm kết luận, giới hạn quan trọng nhất và bước tiếp theo.
2. Hai dòng số liệu làm bằng chứng, mỗi dòng có mẫu số và đơn vị chênh lệch đúng.
3. Một hành động đề xuất với chủ trì, đầu ra, điều kiện bắt đầu và điều kiện xem lại.
4. Một câu nói rõ điều báo cáo **không** chứng minh.

Không viết các hoạt động đề xuất như thể chúng đã hoàn thành. Không dự báo doanh thu hoặc số kích hoạt tăng thêm từ chênh lệch thô.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

Hai tỷ lệ là 288/480 = **60%** và 288/720 = **40%**. Chênh lệch tuyệt đối là **20 điểm phần trăm**; chênh lệch tương đối với tạo trống làm mốc là (60% − 40%)/40% = **50%**. Câu bằng chứng: “Trong cohort đủ bảy ngày, nhóm tự chọn mẫu kích hoạt 288/480 workspace, tức 60%, so với 288/720, tức 40%, ở nhóm tạo trống.” Chưa chứng minh mẫu gây ra chênh lệch, vì người dùng không được phân ngẫu nhiên; tỷ lệ cao hơn không tự loại trừ khác biệt nhu cầu hay kinh nghiệm.

### Đáp án Bài 2

Cohort A có kích hoạt bảy ngày **180/400 = 45%**. Với B, **90/300 = 30% mới là tỷ lệ hoàn tất tới ngày thứ ba**, không phải kết quả cuối cửa sổ bảy ngày. Chú thích phù hợp: “Cohort B chưa đủ thời gian theo dõi, không so trực tiếp với tỷ lệ bảy ngày của A.” Chờ toàn bộ B đủ bảy ngày rồi tính lại cùng định nghĩa; hoặc so kết quả ba ngày của cả hai nếu lấy lại được dữ liệu ba ngày của A. Không được tự suy tỷ lệ ba ngày của A từ 180/400. Chưa thể gọi khoảng cách 15 điểm phần trăm là mức suy giảm bảy ngày vì tử số B còn có thể tăng trong bốn ngày còn lại.

### Đáp án Bài 3

Kết luận: “Tỷ lệ ghi nhận tăng từ 200/500 = 40% lên 275/500 = 55%, chênh **15 điểm phần trăm** giữa hai cohort đủ bảy ngày. Chưa thể quy chênh lệch cho onboarding mới.”

| Giới hạn | Ảnh hưởng quyết định | Hành động đề xuất |
|---|---|---|
| Chưa xác minh cùng đặc tả sự kiện | Chênh lệch có thể do cách đo, chưa đủ để xác nhận kết quả | Chuyên viên phân tích cùng kỹ sư dữ liệu đối soát định nghĩa và tính lại |
| Chiến dịch đổi cùng lúc, không phân ngẫu nhiên | Khác cơ cấu người dùng có thể góp phần giải thích chênh lệch | Kiểm tra cơ cấu khách; cân nhắc kiểm chứng có đối chứng, không gọi đổi chiến dịch là nguyên nhân chắc chắn |
| Chưa đủ dữ liệu giữ chân | Không được suy lợi ích dài hạn từ kích hoạt | Theo dõi cohort tới cửa sổ giữ chân đã thống nhất, không cam kết doanh thu |

Việc trước tiên: chuyên viên phân tích chủ trì đối soát khi có quyền truy cập nguồn và đặc tả hai kỳ. Đầu ra là bảng đối chiếu định nghĩa, số đếm và danh sách ảnh hưởng tới kết luận; xem lại trước quyết định mở rộng. Nếu đặc tả không khớp thì sửa và tái lập phép tính trước, vì nghiên cứu tác động trên một chỉ số không nhất quán sẽ không giải quyết được lỗi đo.

### Đáp án Bài 4

Một đoạn trả lời phù hợp có thể là:

> Chưa nên đưa mẫu thành mặc định cho tất cả. Trong cohort hai tuần đã đủ bảy ngày theo dõi, nhóm chọn mẫu kích hoạt 60% và nhóm tạo trống 40%, chênh 20 điểm phần trăm, tương đương 50% tương đối. Tuy nhiên, đây là lựa chọn của người dùng, không phải phân nhóm ngẫu nhiên. Nhóm chọn mẫu còn có tỷ trọng onboarding có hướng dẫn cao hơn nhiều; trong phân nhóm có hướng dẫn, hai tỷ lệ cùng bằng 70%. Đề xuất kiểm tra dữ liệu và tìm hiểu khó khăn của nhóm tự phục vụ trước khi quyết định thử nghiệm gợi ý mẫu có đối chứng. Hiện chưa có cơ sở quy toàn bộ chênh lệch cho mẫu hoặc cam kết lợi ích dài hạn.

Hai dòng bằng chứng có thể là:

- Toàn cohort: 288/480 = 60% so với 288/720 = 40%, chênh **20 điểm phần trăm** giữa nhóm chọn mẫu và tạo trống.
- Nhóm tự phục vụ: 78/180 = 43,3% so với 204/600 = 34%, chênh khoảng **9,3 điểm phần trăm**; đây vẫn là so sánh quan sát.

Ví dụ hành động:

> Chuyên viên phân tích chủ trì đối soát sự kiện khi có quyền truy cập dữ liệu được phép, hoàn thành bảng kiểm định nghĩa và số đếm trong hai ngày làm việc sau khi nhận việc. Chỉ chuyển sang quyết định thiết kế thử nghiệm sau khi không còn lỗi có thể làm thay đổi kết luận; nếu phát hiện lỗi, tính lại và cập nhật bản phân tích trước.

Câu nêu ranh giới:

> Phân tích này không chứng minh rằng buộc workspace dùng mẫu sẽ làm tăng kích hoạt, giữ chân hoặc doanh thu.

Tự chấm theo bốn tiêu chí: số đúng, không suy diễn nguyên nhân, giới hạn có hệ quả quyết định, hành động đủ cụ thể để người khác nhận và thực hiện.

</details>

## Câu hỏi tự kiểm tra

1. Kết luận phân tích khác việc lặp lại số liệu trên dashboard ở điểm nào?
2. Vì sao một giới hạn làm thay đổi khuyến nghị cần xuất hiện ngay trong tóm tắt, không chỉ ở phụ lục?
3. Cùng có tỷ lệ 60%, tại sao báo cáo vẫn phải phân biệt 6/10 với 600/1.000?
4. Khi hai nhóm có tỷ lệ bằng nhau sau khi tách theo một biến, đã chứng minh tính năng không có tác động chưa? Vì sao?
5. Đạt mức cải thiện tối thiểu đáng đầu tư có đồng nghĩa kết quả đáng tin về thống kê hay không?
6. Một khuyến nghị “cải thiện onboarding” còn thiếu gì để người khác có thể nhận và theo dõi việc?

<details>
<summary>Đáp án gợi ý cho Câu 1–6</summary>

1. Dashboard cho biết đại lượng đã đo; kết luận trả lời câu hỏi cần quyết định trong một phạm vi và mức bằng chứng xác định. Nó cần nói lựa chọn nào được hỗ trợ và lựa chọn nào chưa được hỗ trợ, thay vì chỉ chép tỷ lệ.
2. Người chỉ đọc tóm tắt vẫn có thể hành động. Nếu bỏ giới hạn quan trọng, họ có thể hiểu sai mức chắc chắn dù phần số liệu đúng; vì vậy giới hạn phải ở nơi làm thay đổi cách hiểu kết luận.
3. Mẫu số cho thấy quy mô quan sát và giúp đánh giá độ ổn định khi muốn suy rộng. Cùng một tỷ lệ không có nghĩa hai tập mang lượng thông tin như nhau; mẫu số lớn cũng không tự khắc phục thiên lệch chọn mẫu.
4. Chưa. Đây vẫn có thể là so sánh quan sát, còn yếu tố gây nhiễu chưa đo hoặc sai số ước lượng. Không thấy khác biệt trong một phân nhóm không đồng nghĩa đã chứng minh hai cách tương đương hoặc tác động bằng không.
5. Không. Ngưỡng đáng đầu tư là tiêu chí giá trị thực tiễn; độ bất định thống kê liên quan tới thiết kế, dữ liệu và cách ước lượng. Một chênh lệch đạt ngưỡng giá trị nhưng chưa đủ chính xác vẫn chưa là cơ sở chắc chắn để triển khai.
6. Cần nêu việc cụ thể, đối tượng, chủ trì, đầu ra, điều kiện bắt đầu, chỉ số kết quả và bảo vệ, mốc xem lại cùng quy tắc giữ/dừng/đổi hướng. Không có các yếu tố này, người nhận không biết làm đến đâu hoặc khi nào quyết định lại.

</details>

## 9. Mẫu khung để áp dụng vào sản phẩm của bạn

```text
TÊN BẢN PHÂN TÍCH: [Câu hỏi hoặc quyết định cần hỗ trợ]
Người viết / ngày chốt dữ liệu / người ra quyết định: [Người viết; ngày chốt; người ra quyết định]

KẾT LUẬN VÀ KHUYẾN NGHỊ
Trong [tập người dùng, thời gian], dữ liệu cho thấy [phát hiện + độ lớn].
Đề xuất [lựa chọn]. Chưa nên [lựa chọn vượt quá bằng chứng] vì [giới hạn chính].

CÂU HỎI VÀ PHẠM VI
- Quyết định cần đưa ra, các lựa chọn và thời hạn: [Các lựa chọn; người duyệt; thời hạn quyết định]
- Đơn vị phân tích, điều kiện vào/loại và phân nhóm: [Đơn vị; tập đủ điều kiện; điều kiện loại; quy tắc phân nhóm]
- Cửa sổ quan sát, múi giờ và mức hoàn tất theo dõi: [Kỳ gia nhập; cửa sổ; múi giờ; mức hoàn tất theo dõi]

BẰNG CHỨNG
1. [Kết luận nhỏ] — [tử số/mẫu số, tỷ lệ, đơn vị, bảng hoặc biểu đồ]
2. [Kết luận nhỏ] — [phân nhóm hoặc phép so sánh cần thiết]
3. [Bằng chứng trái chiều hoặc kết quả chưa rõ, nếu có]

GIỚI HẠN VÀ HỆ QUẢ
- Chưa biết / có thể sai: [Giới hạn cụ thể ảnh hưởng kết luận]
- Ảnh hưởng tới quyết định: [Lựa chọn được hỗ trợ hoặc cần hoãn]
- Cách giảm bất định hoặc hành động cần tránh: [Cách kiểm chứng; việc không nên làm]

HÀNH ĐỘNG ĐỀ XUẤT
- Việc, đối tượng, chủ trì, đầu ra và mốc xem lại: [Vai trò chủ trì; sản phẩm bàn giao; thời hạn]
- Điều kiện bắt đầu và phụ thuộc: [Điều kiện bắt đầu; phụ thuộc đã xác minh]
- Kết quả mong muốn, chỉ số bảo vệ và quy tắc giữ/dừng/đổi hướng: [Chỉ số chính; chỉ số bảo vệ; quy tắc quyết định trước khi chạy]

KHẢ NĂNG KIỂM TRA LẠI
- Định nghĩa chỉ số, nguồn dữ liệu, phiên bản truy vấn/báo cáo: [Nguồn được phép truy cập; đặc tả; phiên bản truy vấn]
- Khử trùng, xử lý thiếu dữ liệu và các kiểm tra chất lượng đã thực hiện: [Khóa khử trùng; xử lý thiếu; kết quả đối soát]
- Phân biệt rõ phần đã xác nhận, giả định và phần còn chờ kiểm tra: [Bằng chứng xác nhận; giả định; việc còn chờ]
```

## Checklist nghiệm thu

- [ ] Tóm tắt trả lời rõ câu hỏi cần quyết định và nói được cả việc chưa nên làm.
- [ ] Mọi tỷ lệ chính ghi đủ tử số, mẫu số, đơn vị phân tích và phạm vi cohort.
- [ ] Cửa sổ theo dõi, múi giờ, ngày chốt và quy tắc loại nội bộ/bot được nêu rõ.
- [ ] Phễu xác định thứ tự, cùng workspace/dự án và quy tắc khử trùng; số ở bước sau không vượt bước trước khi dùng phễu đóng.
- [ ] Chênh lệch tuyệt đối ghi bằng điểm phần trăm; chênh lệch tương đối chỉ rõ nhóm làm mốc.
- [ ] Phát hiện quan sát, diễn giải và giả thuyết được phân biệt; không dùng “do”, “nhờ” vượt bằng chứng.
- [ ] Các phân nhóm có cơ sở được trình bày đủ cơ cấu; phát hiện sau khi xem dữ liệu được gắn nhãn khám phá.
- [ ] Giới hạn có thể đổi quyết định xuất hiện sát kết luận, kèm hệ quả và cách xử lý.
- [ ] Workspace chưa đủ thời gian hoặc lỗi ghi nhận được tách minh bạch; không sửa mẫu số mà quên tính lại tử số tương ứng.
- [ ] Mỗi hành động có đối tượng, vai trò chủ trì, đầu ra, điều kiện bắt đầu và mốc xem lại.
- [ ] Phương án thử nghiệm nêu chỉ số chính, chỉ số bảo vệ và yêu cầu chốt quy tắc trước; không coi ngưỡng minh họa là hiệu quả dự báo.
- [ ] Nguồn và phiên bản phân tích đủ để tái lập trong quyền truy cập được phép; bản chia sẻ không chứa định danh cá nhân hoặc liên kết dữ liệu vượt quyền người nhận.

## Tổng kết

Trước khi chia sẻ, đọc riêng phần tóm tắt và tự hỏi: người đọc có thể vô tình hiểu rằng đã chứng minh nguyên nhân, đã duyệt triển khai hoặc đã có hiệu quả dài hạn không? Nếu có, sửa ngay câu gây hiểu nhầm, không chỉ thêm một chú thích cuối tài liệu.

Một bản phân tích có giá trị không phải bản nói chắc nhất. Đó là bản giúp nhóm biết **đủ chắc để làm gì, chưa đủ chắc để làm gì và hành động nào sẽ đưa quyết định tiếp theo tới gần sự thật hơn**.

## Tài liệu tham khảo

1. [Government Analysis Function — Writing about data](https://analysisfunction.civilservice.gov.uk/policy-store/writing-about-data/)
   - Tra cứu cách viết phân tích theo nhu cầu người đọc, đưa thông điệp quan trọng lên trước và gắn bảng/biểu đồ với lập luận.
2. [Government Analysis Function — Communicating quality, uncertainty and change](https://analysisfunction.civilservice.gov.uk/policy-store/communicating-quality-uncertainty-and-change/)
   - Tra cứu cách diễn đạt chất lượng, giới hạn và bất định để người đọc sử dụng số liệu đúng mức, nhất là thông tin cần nêu ngay đầu báo cáo.
3. [Google Analytics Help — Funnel exploration](https://support.google.com/analytics/answer/9327974)
   - Tra cứu quy tắc thứ tự bước, phễu mở/đóng và cửa sổ giữa các bước khi kiểm tra một báo cáo phễu; cách đếm người dùng của GA4 không thay thế đặc tả đếm workspace trong bài.
4. [Kohavi và cộng sự — Controlled experiments on the web: survey and practical guide](https://link.springer.com/article/10.1007/s10618-008-0114-1)
   - Nghiên cứu gốc để tra cứu vai trò của thử nghiệm ngẫu nhiên có đối chứng khi kiểm chứng quan hệ nhân quả và chuẩn bị quyết định sản phẩm dựa trên bằng chứng.
