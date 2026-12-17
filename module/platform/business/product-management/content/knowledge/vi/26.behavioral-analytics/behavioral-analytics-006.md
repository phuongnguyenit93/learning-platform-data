# Phân tích đường đi, tìm kiếm nội bộ và điểm bỏ dở

> **Trọng tâm bài học:** Kết hợp đường đi, tìm kiếm nội bộ và điểm bỏ dở để xác định nơi người dùng chưa đạt mục tiêu và chọn giả thuyết cải tiến đáng kiểm chứng. **Nguyên tắc cốt lõi:** Chốt đơn vị đếm, mẫu số và cửa sổ quan sát trước khi tính tỷ lệ; một nhánh hành vi hay một lần không nhấp không tự chứng minh nguyên nhân hoặc động cơ của người dùng.

## Mục tiêu học tập

- Phân biệt phân tích đường đi, phễu và tìm kiếm nội bộ để chọn phương pháp phù hợp với câu hỏi sản phẩm.
- Thiết kế hợp đồng sự kiện có mã hành trình, mã yêu cầu, trạng thái hiển thị và quy tắc khử trùng lặp.
- Tính tỷ lệ kết quả rỗng, nhấp và chưa hoàn tất trên đúng đơn vị, mẫu số và tập đã đủ hạn.
- Xử lý yêu cầu bị hủy, phản hồi sai thứ tự, dữ liệu thiếu và hành trình chưa đủ cửa sổ mà không gán sai thành bỏ dở.
- Chuyển một quan sát thành giả thuyết, quyết định ưu tiên và kế hoạch kiểm chứng có chỉ số kết quả, chỉ số bảo vệ.

## 1. Chọn câu hỏi trước khi chọn biểu đồ

Một người mở thư viện mẫu, tìm “kế hoạch ra mắt”, đổi từ khóa hai lần rồi rời đi. Dữ liệu này gợi ra một điểm cần điều tra, nhưng chưa cho biết họ không tìm được mẫu, bị lỗi hệ thống, chuyển sang công việc khác hay đã có đủ thông tin. Công việc của người quản lý sản phẩm là biến dấu vết hành vi thành câu hỏi có thể kiểm chứng, thay vì gán động cơ cho mọi lần nhấp.

Bài học này kết nối ba góc nhìn trong phân tích hành vi:

- **Đường đi:** người dùng thực sự đi qua những trạng thái và hành động nào?
- **Tìm kiếm nội bộ:** họ đang cố tìm gì, hệ thống đáp ứng ra sao và họ làm gì tiếp theo?
- **Điểm bỏ dở:** hành trình nào chưa đạt kết quả trong một cửa sổ đã định, và điểm gián đoạn có thể nằm ở đâu?

Mục tiêu cuối cùng là xác định vấn đề có giá trị, đề xuất giả thuyết cải tiến, chọn việc nên ưu tiên và đo lại sau khi ra mắt. Một sơ đồ đường đi đẹp hoặc một tỷ lệ thoát lớn chưa tự tạo ra quyết định sản phẩm tốt.

### 1.1. Ba phương pháp trả lời ba loại câu hỏi

| Phương pháp | Câu hỏi phù hợp | Điều cần biết trước |
| --- | --- | --- |
| Phân tích đường đi | Sau khi vào thư viện, người dùng làm gì? Trước khi gặp lỗi, họ đã đi qua đâu? | Điểm neo, loại nút, hướng đi, đơn vị đếm và phạm vi quan sát |
| Phễu hành vi | Trong những hành trình bắt đầu tạo dự án, bao nhiêu hành trình hoàn tất? | Các bước có ý nghĩa, thứ tự được chấp nhận và hạn hoàn thành |
| Phân tích tìm kiếm | Những nhu cầu nào không được tìm thấy hoặc không dẫn đến hành động hữu ích? | Một lần tìm kiếm là gì, kết quả nào thực sự hiển thị và kết quả thành công là gì |

Đường đi là công cụ khám phá các nhánh thực tế. Phễu là phép đo một chuỗi điều kiện do nhóm định nghĩa. Có thể dùng đường đi để phát hiện một lối tắt hợp lệ, rồi sửa phễu đang bỏ sót lối tắt đó. Không nên ép mọi hành trình phải giống bản thiết kế giao diện.

### 1.2. Viết câu hỏi gắn với kết quả của người dùng

Câu hỏi quá rộng: “Tại sao người dùng thoát nhiều?”

Câu hỏi có thể điều tra:

> Với người dùng mới có quyền tạo dự án, sau lần đầu mở thư viện mẫu, những nhánh nào chưa dẫn đến một dự án được tạo thành công trong 24 giờ? Trong các nhánh có tìm kiếm, dấu hiệu nào tập trung ở truy vấn không có kết quả, lỗi hiển thị hoặc kết quả có nhưng không được chọn?

Ở đây, “24 giờ” là lựa chọn đo lường minh họa, không phải quy tắc chung. Một tác vụ thanh toán nhanh và một quy trình duyệt tài liệu nhiều ngày cần cửa sổ khác nhau.

Trước khi phân tích, ghi ngắn gọn:

1. Ai có cơ hội thực hiện hành động và ai bị loại khỏi tập phân tích?
2. Người dùng muốn đạt kết quả nào? Sự kiện nào xác nhận kết quả đó?
3. Phân tích theo người, tài khoản, phiên, hành trình hay yêu cầu tìm kiếm?
4. Cửa sổ quan sát bắt đầu và kết thúc ở đâu?
5. Quyết định nào có thể thay đổi từ phát hiện này?

Nếu không trả lời được câu cuối, nên thu hẹp câu hỏi trước khi mở thêm biểu đồ.

## 2. Thiết lập dữ liệu đủ tin cậy để diễn giải

### 2.1. Phân biệt các đơn vị đếm

- **Người dùng:** một định danh được quy ước; chưa chắc tương đương một con người nếu chưa giải quyết thiết bị và trạng thái đăng nhập.
- **Phiên:** một nhóm tương tác theo quy tắc hoạt động/ngắt quãng. Phiên là quy ước kỹ thuật, không mặc nhiên là một tác vụ hoàn chỉnh.
- **Hành trình:** một lần theo đuổi mục tiêu sản phẩm, có điểm bắt đầu, điều kiện kết thúc và hạn quan sát rõ ràng.
- **Yêu cầu tìm kiếm:** một lần gửi truy vấn có mã riêng. Một hành trình có thể có nhiều yêu cầu.
- **Sự kiện:** một bản ghi về hành động hoặc trạng thái; số sự kiện không phải số người.

Ví dụ, 100 người có thể tạo 140 hành trình và gửi 260 yêu cầu tìm kiếm. “30 yêu cầu không có kết quả” không đủ để kết luận “30% người dùng gặp vấn đề”. Cần đếm những người thực sự gặp trạng thái đó trên đúng tập người có tìm kiếm.

Với sản phẩm nhiều người cùng làm việc, kết quả có thể thuộc về tài khoản hoặc dự án chứ không thuộc riêng một người. Không ghép hành động của các thành viên thành một đường đi cá nhân giả tạo.

### 2.2. Hợp đồng đo lường tối thiểu

Đây là ví dụ cho một sản phẩm quản lý công việc có thư viện mẫu dự án. Tên sự kiện mang tính minh họa, có thể thay bằng quy ước của sản phẩm thực tế.

| Sự kiện | Ý nghĩa cần thống nhất | Thuộc tính hữu ích |
| --- | --- | --- |
| `template_library_opened` | Thư viện đã được hiển thị để người dùng sử dụng | `journey_id`, nguồn truy cập, phiên bản giao diện |
| `search_submitted` | Người dùng thực sự gửi một truy vấn | `search_request_id`, truy vấn đã xử lý an toàn, bộ lọc đang bật |
| `search_results_rendered` | Kết quả đã hiển thị trên giao diện cho đúng yêu cầu | `search_request_id`, `result_count`, phiên bản chỉ mục, độ trễ hiển thị |
| `search_failed_shown` | Giao diện đã hiển thị trạng thái lỗi cho yêu cầu | `search_request_id`, nhóm lỗi, khả năng thử lại |
| `search_cancelled` | Yêu cầu bị hủy theo một quy tắc có thể quan sát | `search_request_id`, lý do hủy đã biết |
| `search_result_clicked` | Người dùng chọn một kết quả tìm kiếm | `search_request_id`, `item_id`, vị trí, loại kết quả |
| `template_detail_opened` | Chi tiết mẫu đã hiển thị | `item_id`, nguồn là tìm kiếm hay duyệt danh mục |
| `project_create_started` | Bắt đầu tác vụ tạo dự án | `journey_id`, mẫu được chọn nếu có |
| `project_created` | Hệ thống xác nhận dự án đã tạo thành công | `journey_id`, `project_id`, loại mẫu |

Không dùng `search_submitted` để kết luận người dùng đã thấy kết quả. Một phản hồi từ máy chủ cũng chưa chứng minh kết quả đã được vẽ lên giao diện. Ngược lại, bấm nút “Tạo” chưa chứng minh dự án đã được lưu thành công.

Các bản ghi cần có thời điểm sự kiện, thời điểm tiếp nhận, mã sự kiện để khử trùng lặp, môi trường, nền tảng và phiên bản sản phẩm. Với độ trễ trải nghiệm, ưu tiên khoảng thời gian được đo nhất quán trong cùng luồng xử lý; không trừ hai đồng hồ chưa đồng bộ rồi gọi đó là thời gian chờ của người dùng.

### 2.3. Những lỗi đo lường có thể làm đảo ngược kết luận

**Trùng sự kiện và tự động thử lại.** Một yêu cầu tự thử lại ở tầng mạng không nên tự biến thành nhiều lượt người dùng chủ động tìm kiếm. Giữ mã yêu cầu và mã lần thử riêng nếu cần phân tích cả hai.

**Phản hồi đến sai thứ tự.** Người dùng gửi truy vấn B khi truy vấn A chưa xong. Cần biết giao diện đang hiển thị kết quả cho yêu cầu nào. Không gắn lần nhấp lên kết quả B vào A chỉ vì A được gửi trước.

**Mất sự kiện hoặc ghi nhận muộn.** Thiết bị ngoại tuyến có thể gửi sự kiện theo lô. Dùng thứ tự đã định và quy tắc phân xử khi thời gian bằng nhau; đánh dấu phần không chắc chắn thay vì tự bịa thứ tự.

**Thay đổi định danh.** Một người từ ẩn danh sang đăng nhập có thể trông như hai người. Chỉ nối khi có quy tắc đáng tin cậy; không tự ghép người bằng đặc điểm gần giống.

**Thiếu sự kiện cuối.** Không thấy `project_created` có thể do người dùng bỏ dở hoặc do hệ thống không ghi nhận. Kiểm tra đối chiếu với nguồn xác nhận phù hợp trước khi gán toàn bộ phần thiếu thành thất bại.

**Khác phạm vi quyền.** Tìm kiếm có thể cố ý không trả tài liệu mà người dùng không có quyền xem. Phân tích theo tập nội dung được phép truy cập, không mặc nhiên coi việc không thấy tài liệu là lỗi xếp hạng.

Trước khi diễn giải, thử vài hành trình đã biết: tìm có kết quả, tìm không có kết quả, gặp lỗi, đổi từ khóa nhanh, nhấp kết quả và hoàn tất mục tiêu. Đối chiếu dấu vết thực tế với hợp đồng đo lường. Đây là kiểm tra dữ liệu đầu vào, không phải bằng chứng về hành vi của cả tập người dùng.

## 3. Phân tích đường đi mà không lạc trong sơ đồ

### 3.1. Chọn điểm neo và hướng đọc

**Đường đi xuôi:** bắt đầu từ một sự kiện hoặc trạng thái, rồi xem người dùng làm gì tiếp theo. Phù hợp để tìm các nhánh sau khi mở thư viện, sử dụng bộ lọc hoặc thấy một thông báo lỗi.

**Đường đi ngược:** bắt đầu từ một kết quả, rồi xem những bước trước đó. Phù hợp để điều tra các bước ngay trước lỗi tạo dự án hoặc trước khi gửi yêu cầu hỗ trợ.

Đường đi ngược từ `project_created` chỉ chứa hành trình thành công. Nó có thể mô tả lối đi phổ biến của nhóm này, nhưng không cho biết lối đi đó làm tăng xác suất thành công. Muốn so sánh, cần xem cả các hành trình đủ điều kiện nhưng chưa đạt mục tiêu.

### 3.2. Chuẩn hóa nút có chủ đích

Một nút có thể là màn hình, hành động, trạng thái nghiệp vụ hoặc nhóm sự kiện. Không trộn các loại nút mà không giải thích.

Một quy trình gọn:

1. Bắt đầu bằng các sự kiện có nghĩa với câu hỏi sản phẩm.
2. Loại sự kiện kỹ thuật như heartbeat khỏi sơ đồ hành vi, nhưng vẫn giữ dữ liệu gốc để kiểm tra.
3. Gộp các màn hình hoặc URL tương đương thành nhóm ổn định; bỏ mã đối tượng khỏi tên nút khi chúng chỉ gây phân mảnh.
4. Chỉ gộp các lần lặp liên tiếp khi việc lặp không phải tín hiệu đang cần tìm.
5. Giới hạn độ sâu để đọc được, đồng thời cho biết phần “Khác” và các nhánh hiếm đã bị ẩn.

Không gộp mọi `search_submitted` liên tiếp nếu câu hỏi là người dùng có phải sửa truy vấn nhiều lần không. Cũng không ẩn tất cả nhánh hiếm khi đang điều tra một lỗi nghiêm trọng nhưng ít gặp.

### 3.3. Đọc cả lượng tuyệt đối và tỷ lệ chuyển nhánh

Với một nút A, tỷ lệ chuyển sang B có thể được định nghĩa:

```text
Tỷ lệ A → B
= Số hành trình có B là bước có nghĩa kế tiếp sau lần A được chọn
  / Số hành trình đủ điều kiện tại lần A được chọn
```

Phải nói rõ chọn lần A đầu tiên hay mọi lần A. Nếu đếm mọi lần xuất hiện, một người lặp lại A nhiều lần có thể đóng góp nhiều chuyển tiếp. Khi đó đây là tỷ lệ theo lượt chuyển tiếp, không phải theo người.

Để các nhánh cộng thành 100%, mỗi đơn vị tại nút phải được gán đúng một bước kế tiếp hoặc một trạng thái kết thúc quan sát. Nếu biểu đồ cho phép một người xuất hiện ở nhiều nhánh, không diễn giải tổng các nhánh như một phép chia tập người không trùng nhau.

Ví dụ minh họa về nhánh đầu tiên sau khi mở thư viện, mỗi hành trình chỉ tính lần mở đủ điều kiện đầu tiên:

| Bước có nghĩa kế tiếp | Hành trình | Tỷ trọng trên 1.000 hành trình |
| --- | ---: | ---: |
| Mở chi tiết mẫu | 450 | 45% |
| Gửi truy vấn tìm kiếm | 350 | 35% |
| Dùng bộ lọc | 80 | 8% |
| Không có bước tiếp theo được ghi nhận trong cửa sổ | 70 | 7% |
| Nhánh khác | 50 | 5% |
| **Tổng** | **1.000** | **100%** |

Nhánh tìm kiếm 35% ở đây chỉ đo **bước đầu tiên**. Nếu có thêm 50 hành trình tìm kiếm ở bước sau, tỷ lệ hành trình từng dùng tìm kiếm sẽ là 400/1.000 = 40%. Hai con số không mâu thuẫn vì chúng trả lời hai câu hỏi khác nhau.

### 3.4. Nhận diện mẫu hành vi, chưa vội gán nguyên nhân

| Mẫu quan sát | Giả thuyết đáng kiểm tra | Giải thích thay thế |
| --- | --- | --- |
| Thư viện → chi tiết → thư viện, lặp nhiều lần | Thẻ mẫu thiếu thông tin để chọn | Người dùng đang so sánh hợp lý |
| Tìm kiếm → sửa truy vấn → tìm kiếm | Từ ngữ của người dùng không khớp cách lập chỉ mục | Họ đang tinh chỉnh một nhu cầu rộng |
| Bắt đầu tạo → thông báo lỗi → thử lại | Luồng tạo hoặc dữ liệu đầu vào có vấn đề | Một nhóm quyền hoặc cấu hình đặc thù bị chặn |
| Thư viện → trợ giúp → rời luồng | Cách dùng chưa rõ | Người dùng muốn học trước khi tạo sau |
| Không có sự kiện sau khi xem kết quả | Kết quả không hữu ích hoặc trải nghiệm bị gián đoạn | Nội dung đã trả lời đủ nhu cầu; sự kiện tiếp theo bị thiếu |

Một vòng lặp là tín hiệu cần hiểu, không phải tự thân là hành vi xấu. Với sản phẩm nghiên cứu, khám phá và so sánh, một số vòng lặp là phần bình thường của công việc.

## 4. Tìm kiếm nội bộ như tín hiệu về nhu cầu và khả năng đáp ứng

### 4.1. Phân tích toàn bộ vòng đời tìm kiếm

```mermaid
flowchart TD
    A["Gửi yêu cầu tìm kiếm có mã riêng"] --> B["Hiển thị kết quả không rỗng"]
    A --> C["Hiển thị kết quả rỗng"]
    A --> D["Hiển thị lỗi"]
    A --> E["Hủy được ghi nhận"]
    A --> F["Chưa ghi nhận trạng thái trong 30 giây"]
    B --> G["Nhấp kết quả trong cửa sổ nhấp"]
    B --> H["Không nhấp trong cửa sổ nhấp"]
    C --> I["Sửa truy vấn hoặc đổi cách tìm"]
    D --> I
    E --> I
    H --> I
    I --> A
    G --> J["Xác nhận mục tiêu nghiệp vụ"]
    G --> K["Chưa xác nhận mục tiêu trong cửa sổ hành trình"]
```

Sơ đồ mô tả các nhánh có thể quan sát, không phải phễu bắt buộc hoặc bảng tỷ lệ chuyển tiếp. Các trạng thái ngay sau khi gửi được phân loại theo trạng thái đầu tiên trong cửa sổ; 30 giây là quy ước minh họa. Nhánh không nhấp vẫn có thể dẫn đến kết quả hữu ích theo cách khác; trạng thái yêu cầu tìm kiếm không thay thế kết quả toàn hành trình.

Nhánh “không nhấp” cần tách tiếp khi dữ liệu cho phép: sửa truy vấn, đổi bộ lọc, chuyển sang duyệt danh mục, rời luồng hoặc hoàn thành ngay trên trang kết quả. Với công cụ có câu trả lời trực tiếp, đọc xong và không nhấp có thể là thành công. Với thư viện cần chọn mẫu để tạo dự án, nhấp là tín hiệu trung gian phù hợp hơn nhưng vẫn chưa phải kết quả cuối.

Không gọi lỗi hệ thống là “không có kết quả”. Không gọi một yêu cầu bị thay thế do người dùng gõ truy vấn mới là “bỏ dở sản phẩm”. Những trạng thái này cần cách xử lý khác nhau.

### 4.2. Chuẩn hóa truy vấn mà vẫn giữ ý nghĩa

Có thể chuẩn hóa khoảng trắng, chữ hoa/chữ thường và biểu diễn Unicode phù hợp để gộp những truy vấn tương đương về hình thức. Sau đó, phân tích thêm ngôn ngữ, nhóm ý định, bộ lọc và quyền truy cập.

Cần thận trọng với:

- Tiếng Việt có dấu và không dấu: có thể dùng nhóm so sánh, nhưng bỏ dấu không phải lúc nào cũng giữ nguyên ý nghĩa.
- Từ viết tắt, mã sản phẩm và thuật ngữ nội bộ: một ký tự khác có thể là một đối tượng khác.
- Từ phủ định hoặc số: bỏ chúng có thể đổi hoàn toàn nhu cầu.
- Từ đồng nghĩa: nên kiểm tra bằng mẫu truy vấn và nội dung thật, không gom chỉ vì chúng có vẻ gần nghĩa.

Nên giữ khả năng đối chiếu nhóm ý định với dữ liệu đã được xử lý an toàn. Không tự động biến truy vấn hiếm thành “nhu cầu mới cần xây tính năng” khi chưa hiểu người dùng muốn làm gì.

Truy vấn có thể chứa tên người, email, mã hợp đồng hoặc nội dung nhạy cảm. Chỉ thu thập mức cần thiết; ưu tiên che, loại bỏ hoặc phân loại trước khi đưa vào kho phân tích chung. Hạn chế truy cập dữ liệu chi tiết, quy định thời gian lưu và tránh phát tán truy vấn nguyên văn trong báo cáo. Ngưỡng tối thiểu về quy mô nhóm giúp giảm việc lộ các truy vấn hiếm nhưng không tự bảo đảm dữ liệu đã ẩn danh.

### 4.3. Định nghĩa chỉ số với mẫu số cụ thể

Ký hiệu sau đều tính trên yêu cầu đã đủ thời gian quan sát, được khử trùng lặp và theo cùng phạm vi sản phẩm:

- `S`: yêu cầu được gửi.
- `R`: yêu cầu có trạng thái kết quả đã hiển thị, bao gồm rỗng và không rỗng.
- `Z`: yêu cầu trong `R` có số kết quả bằng 0.
- `P = R − Z`: yêu cầu có ít nhất một kết quả hiển thị.
- `C`: yêu cầu trong `P` có ít nhất một lần nhấp hợp lệ trong cửa sổ nhấp.
- `E`: yêu cầu có trạng thái lỗi hiển thị.

| Chỉ số | Công thức minh họa | Cách đọc và giới hạn |
| --- | --- | --- |
| Tỷ lệ sử dụng tìm kiếm | Hành trình có ít nhất một lần tìm / Hành trình có cơ hội tìm | Cao có thể là nhu cầu tự nhiên hoặc dấu hiệu khó duyệt nội dung |
| Tỷ lệ không có kết quả | `Z / R` | Đo phần rỗng trong những yêu cầu đã hiển thị kết quả; cần báo riêng lỗi và phần chưa quan sát |
| Tỷ lệ lỗi hiển thị | `E / S` | Không đồng nhất với toàn bộ lỗi ở máy chủ nếu chưa xuất hiện trên giao diện |
| Tỷ lệ nhấp theo yêu cầu có kết quả | `C / P` | Một yêu cầu nhấp nhiều lần vẫn chỉ tính một lần ở tử số |
| Tỷ lệ không nhấp khi có kết quả | `(P − C) / P` | Không tự chứng minh người dùng không hài lòng |
| Tỷ lệ sửa truy vấn | Ý định tìm có ít nhất một lần sửa / Ý định tìm đủ điều kiện | Chỉ dùng khi đã định nghĩa được nhóm truy vấn thuộc cùng ý định |
| Tỷ lệ đạt mục tiêu sau tìm | Hành trình có tìm và đạt mục tiêu / Hành trình có tìm đủ cửa sổ | Là quan hệ quan sát; chưa phải tác động nhân quả của tìm kiếm |

Nếu mẫu số bằng 0, báo “không áp dụng” hoặc “chưa có dữ liệu”, không báo 0% như thể đã quan sát hiệu suất bằng 0.

Tỷ lệ nhấp cũng có thể được định nghĩa trên mọi yêu cầu gửi hoặc mọi lần hiển thị kết quả. Những cách đó không sai nếu được ghi rõ, nhưng không thể đem so trực tiếp với `C / P`. Tên báo cáo nên chứa đơn vị và điều kiện mẫu số, tránh dùng một nhãn “CTR” cho nhiều công thức.

### 4.4. Bổ sung chiều sâu thay vì chỉ nhìn một tỷ lệ tổng

- **Thời gian đến kết quả hiển thị:** tách thời gian phản hồi và thời gian giao diện thực sự sẵn sàng; xem phân bố và các nhóm chậm, không chỉ trung bình.
- **Thời gian đến lần nhấp hữu ích đầu tiên:** chỉ quan sát được cho những lần có nhấp. Cần báo song song tỷ lệ không nhấp để tránh làm mất nhóm khó khăn nhất.
- **Vị trí được chọn:** có thể gợi ý vấn đề xếp hạng, nhưng vị trí đầu thường được nhìn thấy nhiều hơn. Lượt nhấp theo vị trí không tự chứng minh độ liên quan.
- **Quay lại kết quả sau khi mở chi tiết:** có thể là kết quả chưa phù hợp hoặc hoạt động so sánh bình thường. Kết hợp thời gian, mục tiêu tác vụ và quan sát định tính.
- **Cụm truy vấn:** xem nhóm có kết quả rỗng, có kết quả nhưng không nhấp, có nhấp nhưng không đạt mục tiêu, hoặc lỗi tập trung.
- **Phạm vi danh mục và quyền:** nội dung đã tồn tại chưa, có được lập chỉ mục và có hiển thị cho đúng đối tượng không?

Ví dụ, người dùng tìm “kế hoạch ra mắt” trong khi thư viện gọi nội dung tương đương là “go-to-market”. Giả thuyết ban đầu có thể là thiếu từ đồng nghĩa, không nhất thiết là thiếu tính năng. Cần kiểm tra mẫu nội dung, kết quả trả về và mục đích của truy vấn trước khi chọn giải pháp.

## 5. Xác định điểm bỏ dở bằng một định nghĩa quan sát được

### 5.1. “Bỏ dở” là một quy tắc đo, không phải lời kể về tâm lý

Một định nghĩa có thể dùng:

> Hành trình đã bắt đầu tác vụ đủ điều kiện nhưng không có sự kiện xác nhận mục tiêu trong vòng 24 giờ kể từ lúc bắt đầu.

Theo định nghĩa đó:

```text
Tỷ lệ chưa hoàn tất trong cửa sổ
= Số hành trình đã đủ 24 giờ quan sát nhưng chưa có mục tiêu
  / Tổng hành trình đã đủ 24 giờ quan sát
```

Chỉ nên gọi ngắn là “tỷ lệ bỏ dở” khi báo cáo luôn kèm quy tắc này. Không thấy hoàn tất trong 24 giờ không có nghĩa người dùng sẽ không bao giờ hoàn tất hoặc đã rời sản phẩm vĩnh viễn.

Điểm cuối được ghi nhận cũng không nhất thiết là nguyên nhân. Một người dừng ở màn hình xác nhận có thể đang chờ đồng nghiệp phê duyệt; lỗi thật có thể phát sinh ở bước trước hoặc ngoài sản phẩm.

### 5.2. Tách tỷ lệ rơi theo bước và chưa hoàn tất toàn hành trình

Giả sử một phễu có 1.000 hành trình bắt đầu, 700 hành trình đạt bước chọn mẫu và 510 hành trình tạo dự án thành công trong cửa sổ. Mỗi hành trình được đếm một lần; hoàn tất phải đi qua bước chọn mẫu theo định nghĩa phễu này.

- Tỷ lệ chưa sang bước chọn mẫu: `(1.000 − 700) / 1.000 = 30%`.
- Tỷ lệ chưa hoàn tất trong nhóm đã chọn mẫu: `(700 − 510) / 700 ≈ 27,1%`.
- Tỷ lệ chưa hoàn tất toàn hành trình: `(1.000 − 510) / 1.000 = 49%`.

Không cộng 30% với 27,1% vì chúng có mẫu số khác nhau. Nếu sản phẩm cho phép tạo dự án trống không qua chọn mẫu, cần thêm nhánh hợp lệ hoặc định nghĩa lại phễu; không đếm những người đi lối đó thành thất bại.

### 5.3. Xử lý cửa sổ chưa kết thúc và việc quay lại

Nếu chốt dữ liệu vào cuối ngày, những hành trình mới bắt đầu gần thời điểm chốt chưa có đủ 24 giờ. Đây là các quan sát **chưa đủ hạn**: chưa biết kết quả cuối trong cửa sổ đã chọn. Tách chúng khỏi mẫu số của tỷ lệ hoàn tất 24 giờ hoặc dùng phương pháp phân tích thời gian đến kết quả phù hợp. Không tự gán chúng là bỏ dở.

Cũng cần thống nhất:

- Có tính hoàn tất ở phiên sau hoặc thiết bị khác không? Nếu có, dữ liệu định danh có hỗ trợ không?
- Khi người dùng bắt đầu lại, đó là hành trình mới hay tiếp tục hành trình cũ?
- Một sự kiện hoàn tất được gắn với hành trình nào? Không cho một lần hoàn tất “cứu” mọi lần bắt đầu trước đó.
- Thời gian chờ phê duyệt, chuyển sang luồng khác và hủy chủ động có được tách thành kết quả riêng không?
- Sự kiện đến muộn có làm báo cáo được cập nhật lại không?

Với tác vụ kéo dài, nên xem đường tích lũy hoàn tất theo thời gian, chẳng hạn sau một giờ, một ngày và bảy ngày, trên các nhóm đã đủ cửa sổ tương ứng. Nếu thay đổi cửa sổ giữa hai phiên bản, không coi chênh lệch tỷ lệ là tác động của tính năng.

### 5.4. Chọn nơi điều tra theo tác động và mức chắc chắn

Một điểm gián đoạn đáng ưu tiên thường có cả:

1. Số người hoặc hành trình bị ảnh hưởng đáng kể.
2. Liên hệ rõ với một kết quả người dùng quan trọng.
3. Dữ liệu đủ tin cậy và một giả thuyết có thể kiểm tra.
4. Khả năng can thiệp với chi phí và rủi ro phù hợp.

Không chỉ xếp hạng theo phần trăm rơi. Một bước ít người đến có thể rơi 90% nhưng ảnh hưởng ít hành trình; một bước rơi 10% trên lượng lớn có thể quan trọng hơn. Đồng thời, không bỏ qua lỗi hiếm gây mất dữ liệu hoặc chặn một nhóm người dùng thiết yếu chỉ vì số lượng nhỏ.

## 6. Sản phẩm mẫu: hồ sơ quyết định cải thiện thư viện mẫu

### 6.1. Dữ liệu minh họa và phạm vi

Toàn bộ số liệu dưới đây là giả lập để học, không phải số liệu chuẩn của ngành.

Một nhóm sản phẩm muốn cải thiện hành trình tạo dự án từ thư viện mẫu. Nhóm chọn 1.000 người dùng mới có quyền tạo dự án, mỗi người đóng góp một hành trình mở thư viện đủ điều kiện đầu tiên. Tất cả hành trình đã đủ 24 giờ quan sát; kết quả mục tiêu là `project_created` được gắn đúng hành trình.

- 400 hành trình từng sử dụng tìm kiếm; trong đó 180 hành trình đạt mục tiêu.
- 600 hành trình không sử dụng tìm kiếm; trong đó 330 hành trình đạt mục tiêu.
- Nhóm có tìm kiếm gửi tổng cộng 600 yêu cầu đã khử trùng lặp.

Đối với trạng thái yêu cầu, nhóm xem kết quả đầu tiên hướng tới người dùng trong 30 giây sau khi gửi. Yêu cầu nào chưa có trạng thái trong thời hạn được báo riêng. Không có yêu cầu hủy được ghi nhận trong ví dụ này. Cửa sổ nhấp là năm phút sau khi kết quả hiển thị và mọi yêu cầu liên quan đã đủ thời gian đó.

| Trạng thái yêu cầu trong 30 giây | Số yêu cầu |
| --- | ---: |
| Hiển thị ít nhất một kết quả | 420 |
| Hiển thị không có kết quả | 120 |
| Hiển thị lỗi | 30 |
| Chưa ghi nhận trạng thái kết quả, lỗi hoặc hủy | 30 |
| **Tổng yêu cầu được gửi** | **600** |

Trong 420 yêu cầu hiển thị kết quả không rỗng, có 300 yêu cầu được nhấp ít nhất một lần. Một hành trình có thể gửi nhiều yêu cầu và nhấp nhiều kết quả; các con số trên không phải các tập người dùng độc lập.

### 6.2. Tính đúng trước khi giải thích

| Chỉ số | Phép tính | Kết quả |
| --- | --- | ---: |
| Hành trình dùng tìm kiếm | `400 / 1.000` | 40% |
| Yêu cầu có kết quả rỗng trong số đã hiển thị kết quả | `120 / (420 + 120)` | 22,2% |
| Yêu cầu hiển thị lỗi trên số gửi | `30 / 600` | 5% |
| Yêu cầu chưa có trạng thái trong 30 giây | `30 / 600` | 5% |
| Yêu cầu có nhấp trong số có kết quả không rỗng | `300 / 420` | 71,4% |
| Yêu cầu không nhấp dù có kết quả | `120 / 420` | 28,6% |
| Hoàn tất trong nhóm có tìm kiếm | `180 / 400` | 45% |
| Hoàn tất trong nhóm không tìm kiếm | `330 / 600` | 55% |
| Hoàn tất toàn tập | `(180 + 330) / 1.000` | 51% |
| Chưa hoàn tất trong 24 giờ toàn tập | `490 / 1.000` | 49% |

Hai giá trị 120 xuất hiện ở bảng này là hai tập yêu cầu khác nhau: 120 yêu cầu kết quả rỗng và 120 yêu cầu có kết quả nhưng không nhấp. Không nhập chúng thành một loại vấn đề.

Không lấy 180 hành trình hoàn tất chia cho 300 yêu cầu có nhấp để gọi là tỷ lệ chuyển đổi sau nhấp. Tử số và mẫu số khác đơn vị, và chưa biết ánh xạ giữa chúng.

Cũng không gọi 30 yêu cầu chưa có trạng thái là 30 lỗi tìm kiếm đã xác nhận. Chúng có thể liên quan đến ghi nhận thiếu, điều hướng đi nơi khác, mất kết nối hoặc xử lý chậm. Cần điều tra thêm.

### 6.3. Điều dữ liệu cho phép nói và điều chưa cho phép

Có thể nói:

> Trong tập hành trình đã xác định, nhóm có tìm kiếm hoàn tất 45%, thấp hơn 10 điểm phần trăm so với nhóm không tìm kiếm. Trong những yêu cầu đã hiển thị kết quả, 22,2% là kết quả rỗng. Đây là hai vùng đáng điều tra.

Chưa thể nói:

> Tìm kiếm làm giảm tỷ lệ hoàn tất 10 điểm phần trăm.

Người tìm kiếm có thể có nhu cầu khó hơn, khác nguồn truy cập hoặc ít quen sản phẩm hơn. Hành động tìm kiếm cũng có thể xuất hiện sau khi người dùng đã gặp khó khăn. So sánh hai nhóm tự chọn hành vi không loại bỏ được những khác biệt này.

Bước tiếp theo có thể gồm:

- Tách truy vấn theo nhóm ý định để xem kết quả rỗng tập trung ở đâu.
- Kiểm tra nội dung tương ứng đã tồn tại, được lập chỉ mục và được phép hiển thị chưa.
- Xem đường đi ngay sau kết quả rỗng và sau kết quả không rỗng nhưng không nhấp.
- Đối chiếu nhóm nền tảng, phiên bản, ngôn ngữ và bộ lọc để tìm lỗi tập trung.
- Quan sát người dùng thực hiện tác vụ hoặc phỏng vấn về một tình huống cụ thể, với phạm vi dữ liệu được phép sử dụng.

Nên báo cả kích thước nhóm và mức độ bất định khi so sánh các phân đoạn nhỏ. Chia dữ liệu thành quá nhiều nhóm có thể tạo ra các chênh lệch ngẫu nhiên trông rất thuyết phục. Khi tổng quan và phân đoạn cho tín hiệu khác nhau, kiểm tra thành phần lưu lượng thay vì chọn con số thuận với giả thuyết sẵn có.

### 6.4. Sản phẩm đầu ra hoàn chỉnh: hồ sơ quyết định và quy tắc nghiệm thu

Từ dữ kiện mục 6.1–6.3, nhóm có thể lập hồ sơ sau để giao việc điều tra. Đây là quyết định minh họa, **không phải báo cáo một thử nghiệm đã chạy**.

| Thành phần | Nội dung đã chốt trong hồ sơ |
| --- | --- |
| Quyết định cần hỗ trợ | Có nên ưu tiên cải thiện khả năng tìm mẫu trước khi thêm loại mẫu mới không? |
| Phạm vi | 1.000 hành trình đủ điều kiện đầu tiên của 1.000 người dùng mới có quyền tạo; mỗi hành trình đã đủ 24 giờ; 600 yêu cầu tìm kiếm riêng biệt |
| Quan sát | Hoàn tất toàn tập 510/1.000 = 51%; nhóm có tìm kiếm 180/400 = 45%; kết quả rỗng 120/540 = 22,2%; lỗi hiển thị 30/600 = 5%; chưa có trạng thái 30/600 = 5% |
| Giới hạn | Chênh lệch với nhóm không tìm kiếm là tương quan; chưa biết truy vấn rỗng do thiếu nội dung, từ ngữ, bộ lọc hay quyền; chưa có dữ liệu chứng minh nhánh nào gây mất hoàn tất |
| Ưu tiên hiện tại | Ưu tiên xác minh dữ liệu và chẩn đoán nhóm truy vấn rỗng; chưa quyết định xây thêm mẫu hay triển khai từ đồng nghĩa trên diện rộng |
| Giả thuyết có điều kiện | Nếu mẫu phù hợp đã tồn tại và được phép xem nhưng người dùng gọi bằng tên khác, bổ sung từ đồng nghĩa giúp tăng tỷ lệ tạo dự án trong 24 giờ |
| Việc giao | Nhà phân tích đối soát 30 yêu cầu thiếu trạng thái và việc nối mục tiêu; người phụ trách tìm kiếm kiểm tra nội dung, chỉ mục, bộ lọc và quyền của nhóm ý định; PM tổng hợp kết quả trước khi chọn can thiệp |
| Đo sau can thiệp | Chỉ số chính: tỷ lệ tạo dự án trong 24 giờ trên toàn bộ tập đủ điều kiện theo nhóm được phân trước tiếp xúc; chẩn đoán: kết quả rỗng và nhấp theo yêu cầu; bảo vệ: lỗi tạo dự án và thời gian chờ hiển thị |
| Điều kiện chuyển bước | Chỉ thiết kế thử nghiệm từ đồng nghĩa khi xác nhận được khoảng cách từ ngữ trên nội dung có sẵn và hợp đồng sự kiện đạt nghiệm thu; nếu thiếu nội dung thì chuyển sang đánh giá bổ sung nội dung |
| Điểm xem lại | PM rà hồ sơ cùng nhà phân tích và người phụ trách tìm kiếm khi hoàn thành các kiểm tra trên; trước khi thử nghiệm phải chốt mức cải thiện có ý nghĩa, giới hạn bảo vệ, cỡ mẫu và thời gian quan sát, không tự lấy các tỷ lệ mô tả làm ngưỡng ra mắt |

Quy tắc nghiệm thu dữ liệu để nhóm triển khai và tự kiểm:

| Given — điều kiện ban đầu | When — điều xảy ra | Then — đầu ra cần có |
| --- | --- | --- |
| Một yêu cầu có mã R1, chưa có trạng thái | Kết quả không rỗng hiển thị trong 30 giây, người dùng nhấp hai lần trong năm phút | R1 thuộc nhóm có kết quả; tử số yêu cầu có nhấp tăng một, không tăng hai; lần nhấp giữ mã R1 |
| R1 đã có sự kiện hiển thị với mã sự kiện E1 | Kho dữ liệu nhận lại đúng E1 | Chỉ giữ một sự kiện hiệu lực; không tăng số yêu cầu, số hiển thị hay số hành trình |
| R2 được hủy do truy vấn mới thay thế và có sự kiện hủy trước kết quả | Phản hồi máy chủ R2 về nhưng không được hiển thị | R2 thuộc nhánh hủy theo quy tắc trạng thái đầu tiên; không nhập vào kết quả rỗng hay lỗi hiển thị; hành trình vẫn có thể tiếp tục |
| Hành trình J1 mở thư viện được 23 giờ tại thời điểm chốt | Chưa có xác nhận tạo dự án | J1 được báo riêng là chưa đủ hạn; không vào mẫu số tỷ lệ hoàn tất 24 giờ ở lần chốt này |
| Một yêu cầu đã đủ 30 giây nhưng chưa có trạng thái | Sự kiện hiển thị đến kho muộn, mang thời điểm xảy ra nằm trong 30 giây | Đối soát mã và thời điểm rồi cập nhật lại bản báo cáo có phiên bản; không giữ hai trạng thái hoặc âm thầm đổi số cũ |

**Ba lựa chọn thiết kế và lý do:**

1. Giữ riêng hành trình và yêu cầu để câu hỏi đạt mục tiêu không bị chi phối bởi một số người tìm lặp nhiều lần. Mã yêu cầu dùng để nối hiển thị với nhấp; mã hành trình dùng để nối với kết quả nghiệp vụ.
2. Tách rỗng, lỗi, hủy và thiếu quan sát để mỗi nhóm dẫn đến cách xử lý khác nhau. Bổ sung từ đồng nghĩa không sửa được mất sự kiện hoặc lỗi máy chủ.
3. Đặt xác minh trước triển khai và đo mục tiêu trên tập đủ điều kiện đã định trước để tránh chọn sẵn một giải pháp và so sánh các nhóm hành vi bị chính thay đổi làm dịch chuyển.

**Ngoại lệ cần giữ:** Nếu một phân đoạn không có yêu cầu nào hiển thị kết quả, tỷ lệ `Z/R` không xác định, dù vẫn có thể có yêu cầu lỗi hoặc hủy. Hồ sơ ghi “không áp dụng, R = 0” và lượng trạng thái còn lại; không xếp phân đoạn đó là tìm kiếm tốt nhất vì có “0% rỗng”.

## 7. Từ phát hiện đến ưu tiên, thử nghiệm và ra mắt

### 7.1. Lập chuỗi lập luận có thể phản biện

Một phát hiện tốt tách rõ năm lớp:

| Lớp | Ví dụ minh họa |
| --- | --- |
| Quan sát | Một cụm truy vấn về kế hoạch ra mắt có nhiều kết quả rỗng trong tập đã hiển thị kết quả |
| Vấn đề nghi ngờ | Người dùng khó tìm được các mẫu đã có vì cách gọi không khớp |
| Kiểm tra cần làm | Rà soát truy vấn đã xử lý an toàn, quyền xem, chỉ mục và mức phù hợp của mẫu hiện có |
| Can thiệp đề xuất | Thử bộ từ đồng nghĩa và cải thiện nhãn của mẫu tương ứng |
| Kết quả cần đo | Người có nhu cầu tương ứng tìm và dùng được mẫu để tạo dự án, không chỉ tăng lượt nhấp |

Nếu nội dung phù hợp thực sự chưa tồn tại, thêm từ đồng nghĩa có thể làm tăng nhấp vào kết quả không liên quan. Khi đó giải pháp có thể là bổ sung nội dung, thu hẹp lời hứa trên trang tìm kiếm hoặc hỗ trợ một lối đi khác. Nếu lỗi tập trung ở một phiên bản ứng dụng, cần xử lý lỗi thay vì thay thuật toán xếp hạng.

### 7.2. Không dùng hành vi sau can thiệp để định nghĩa nhóm so sánh chính

Khi thử một trải nghiệm thư viện mới, trải nghiệm đó có thể khiến người dùng tìm kiếm nhiều hơn hoặc ít hơn. Chỉ so sánh “những người đã tìm kiếm” giữa hai nhóm có thể đưa hai tập người khác nhau vào phân tích.

Một thiết kế phù hợp hơn thường là:

1. Xác định trước tập đủ điều kiện và đơn vị phân nhóm ổn định, chẳng hạn người dùng hoặc tài khoản nếu các thành viên có ảnh hưởng lẫn nhau.
2. Phân nhóm trước khi người dùng tiếp xúc với thay đổi.
3. Chọn chỉ số chính trên toàn bộ tập đủ điều kiện theo phân nhóm, chẳng hạn tỷ lệ tạo dự án trong 24 giờ.
4. Dùng các chỉ số tìm kiếm và đường đi làm chẩn đoán cơ chế, với định nghĩa nhóm phụ rõ ràng.
5. Theo dõi chỉ số bảo vệ như lỗi tạo dự án, thời gian chờ và chất lượng kết quả được sử dụng.

Với thay đổi chỉ áp dụng cho một tập truy vấn, có thể xác định thời điểm đủ điều kiện là lúc gửi yêu cầu phù hợp, rồi phân nhóm trước khi trả kết quả. Cần giữ trải nghiệm nhất quán cho đơn vị đã chọn và tính đến việc một người gửi nhiều yêu cầu. Không coi hàng trăm yêu cầu lặp của một người là hàng trăm người độc lập.

Nếu chưa thể thử nghiệm ngẫu nhiên, có thể triển khai giới hạn và so sánh với nhóm tương đồng hoặc cùng nhóm theo thời gian, nhưng phải ghi rõ giới hạn nhân quả. Theo dõi trước và sau còn bị ảnh hưởng bởi mùa vụ, chiến dịch, thay đổi nội dung và cơ cấu người dùng.

### 7.3. Chuẩn bị đo lường ngay trong kế hoạch ra mắt

Trước khi ra mắt, chốt:

- Giả thuyết, nhóm đủ điều kiện, phương án thay đổi và kết quả mong muốn.
- Định nghĩa chỉ số, cửa sổ, nguồn xác nhận và quy tắc xử lý dữ liệu muộn.
- Chỉ số chính, chỉ số chẩn đoán và chỉ số bảo vệ; tránh đổi chỉ số chính sau khi thấy kết quả.
- Thời gian quan sát và lượng dữ liệu cần thiết dựa trên quy mô hiệu ứng có ý nghĩa và mức bất định chấp nhận được.
- Điều kiện mở rộng, điều chỉnh hoặc dừng; ai chịu trách nhiệm kiểm tra.

Giảm tỷ lệ kết quả rỗng không tự bảo đảm thành công. Một thay đổi trả về nhiều kết quả kém liên quan có thể làm chỉ số này đẹp hơn nhưng khiến người dùng mất thời gian hơn. Tương tự, rút ngắn đường đi bằng cách bỏ bước giải thích có thể tăng tạo dự án nhưng tạo ra nhiều dự án bị xóa ngay sau đó. Cần kiểm tra kết quả thực của người dùng và hậu quả ngoài chỉ số chính.

## 8. Mẫu kết luận để nhóm sản phẩm có thể hành động

Khi chia sẻ một phát hiện, có thể dùng cấu trúc ngắn sau:

```text
Câu hỏi và quyết định cần hỗ trợ:
Tập đủ điều kiện, thời gian và đơn vị đếm:
Định nghĩa mục tiêu, cửa sổ và các mẫu số:
Quan sát chính, kèm số lượng tuyệt đối:
Kiểm tra chất lượng dữ liệu đã thực hiện:
Giải thích có khả năng và giải thích thay thế:
Điều chưa thể kết luận:
Can thiệp nhỏ nhất có thể kiểm tra:
Chỉ số kết quả, chỉ số bảo vệ và cách đánh giá:
Người phụ trách và mốc xem lại:
```

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Lấy người tải thành công chia cho yêu cầu có nhấp | Trộn đơn vị; một người gửi nhiều yêu cầu làm tỷ lệ không còn nghĩa chuyển đổi | Sai: `60 người / 90 yêu cầu`. Đúng: đếm người tải trong chính tập người có nhấp đủ điều kiện, hoặc định nghĩa nhất quán theo hành trình |
| Gộp lỗi và thiếu trạng thái vào kết quả rỗng | Đồng nhất việc không thấy dữ liệu với việc hệ thống trả 0 kết quả; có thể ưu tiên nhầm bổ sung nội dung | Phân loại rỗng, lỗi hiển thị, hủy, chưa quan sát riêng; chỉ tính `Z/R` khi R là yêu cầu thực sự hiển thị kết quả |
| Coi mọi hành trình mới chưa hoàn tất là bỏ dở | Chưa đủ cửa sổ khiến nhóm vào gần thời điểm chốt bị đánh giá thấp giả tạo | Chỉ đưa hành trình đã đủ 24 giờ vào tỷ lệ 24 giờ; tách nhóm chưa đủ hạn và ghi thời điểm chốt |
| Đếm lần nhận lại sự kiện hoặc gắn nhấp vào truy vấn gửi gần nhất | Thử lại và phản hồi sai thứ tự làm tăng lưu lượng hoặc nối sai ý định | Khử trùng lặp theo mã sự kiện; nối nhấp bằng mã yêu cầu đã hiển thị, không bằng vị trí trong danh sách thời gian gửi |
| Kết luận tìm kiếm gây giảm hoàn tất vì nhóm có tìm có tỷ lệ thấp | Hai nhóm tự chọn khác nhu cầu; giải pháp có thể thay đổi cả cơ cấu người tìm | Ghi đây là tương quan; kiểm chứng bằng phân nhóm trước tiếp xúc và chỉ số chính trên tập đủ điều kiện đã định |
| Sửa màn hình cuối cùng xuất hiện trước khi im lặng | Sự kiện cuối chỉ là vị trí quan sát được, không chỉ ra lỗi nằm ở đâu | Kiểm tra dữ liệu thiếu, bước trước đó và bối cảnh tác vụ; đặt giả thuyết rồi xác minh với một hành trình cụ thể |
| Chia sẻ nguyên văn truy vấn hiếm trong báo cáo rộng | Truy vấn có thể chứa thông tin riêng tư; xóa tên cột không loại được nội dung nhạy cảm | Chỉ chia sẻ nhóm ý định và số tổng hợp cần thiết; che hoặc loại dữ liệu nhạy cảm trước kho chung, giới hạn người xem và thời gian lưu chi tiết |

## Bài thực hành

Các bài là các ca giả lập độc lập, không cộng dữ kiện giữa các bài hoặc với sản phẩm mẫu. Làm từ tính chỉ số đến xử lý biên và lập quyết định thử nghiệm; phần đáp án được thu gọn ở dưới.

### Bài 1. Tính chỉ số tìm kiếm và nhận diện giới hạn

Một thư viện tài liệu ghi nhận 200 yêu cầu tìm kiếm hợp lệ trong một tập quan sát. Mỗi yêu cầu có mã riêng, đã được khử trùng lặp và đã đủ cửa sổ phân loại 30 giây. Không có yêu cầu hủy được ghi nhận. Các trạng thái đầu tiên hướng tới người dùng trong cửa sổ này là:

- 150 yêu cầu hiển thị ít nhất một kết quả.
- 30 yêu cầu hiển thị kết quả rỗng.
- 12 yêu cầu hiển thị lỗi.
- 8 yêu cầu chưa có trạng thái được ghi nhận.

Trong 150 yêu cầu có kết quả không rỗng, 90 yêu cầu có ít nhất một lần nhấp hợp lệ trong vòng năm phút. Tất cả đã đủ cửa sổ nhấp.

Một báo cáo khác nói rằng 60 người dùng đã tải thành công một tài liệu sau khi dùng tìm kiếm. Chưa cung cấp số người dùng có tìm kiếm, số hành trình, hoặc ánh xạ tải tài liệu với từng yêu cầu.

Hãy làm các việc sau:

1. Tính tỷ lệ kết quả rỗng trong số yêu cầu đã hiển thị kết quả, tỷ lệ lỗi trên số gửi và tỷ lệ chưa có trạng thái trong 30 giây.
2. Tính tỷ lệ nhấp và không nhấp theo yêu cầu có kết quả không rỗng.
3. Giải thích vì sao `60 / 90` không phải tỷ lệ tải thành công sau nhấp có thể sử dụng từ dữ kiện này.
4. Đề xuất hai nhánh điều tra khác nhau cho nhóm kết quả rỗng và nhóm có kết quả nhưng không nhấp.
5. Viết một giả thuyết cải tiến, một chỉ số kết quả và một chỉ số bảo vệ. Nêu dữ liệu bổ sung cần có để đo chúng.
6. Nêu vì sao chưa thể tính tỷ lệ bỏ dở toàn hành trình chỉ từ bảng yêu cầu tìm kiếm.

### Bài 2. Cửa sổ quan sát và nhóm chưa đủ hạn

Tại thời điểm chốt, có 120 hành trình đăng ký hợp lệ, mỗi người đóng góp một hành trình. Trong đó, 90 hành trình đã đủ 24 giờ: 54 hoàn tất trong 24 giờ và 36 chưa hoàn tất trong 24 giờ. Còn 30 hành trình mới được quan sát dưới 24 giờ, trong đó đã thấy 12 hoàn tất. Quy tắc báo cáo là tỷ lệ hoàn tất trong 24 giờ trên nhóm đã đủ hạn; dữ liệu không có trùng lặp hay mất sự kiện.

**Đầu ra:** Tính tỷ lệ hoàn tất và chưa hoàn tất 24 giờ hợp lệ; nêu cách trình bày 30 hành trình mới và vì sao `66/120` chưa phải tỷ lệ hoàn tất 24 giờ của toàn nhóm. Viết một câu kết luận không gán động cơ cho người chưa hoàn tất.

### Bài 3. Phản hồi sai thứ tự và yêu cầu bị thay thế

Một hành trình J1 có dấu vết dưới đây. Mỗi hàng có mã sự kiện riêng, trừ hai hàng E5 là cùng một sự kiện được nhận lại. Thời điểm là thời điểm xảy ra theo cùng đồng hồ; đã đủ 30 giây phân loại và năm phút theo dõi nhấp cho mọi yêu cầu liên quan. Không có trạng thái hoặc lần nhấp nào khác.

| Thời điểm | Mã sự kiện | Dấu vết |
| --- | --- | --- |
| 10:00:00 | E1 | Gửi R-A với truy vấn A |
| 10:00:02 | E2 | Gửi R-B với truy vấn B để thay thế A |
| 10:00:02.500 | E3 | Ghi nhận hủy R-A do bị thay thế |
| 10:00:03 | E4 | Máy chủ trả R-A, giao diện bỏ qua, không hiển thị |
| 10:00:04 | E5 | Hiển thị 5 kết quả cho R-B |
| 10:00:04 | E5 | Kho nhận lại bản sao sự kiện hiển thị R-B |
| 10:00:05 | E6 | Nhấp kết quả thứ 2 đang hiển thị của R-B |

**Đầu ra:** Lập bảng số yêu cầu gửi, hiển thị không rỗng, rỗng, lỗi hiển thị, hủy và thiếu trạng thái sau khử trùng lặp. Tính tỷ lệ nhấp trên yêu cầu hiển thị không rỗng; xác định mã yêu cầu của lần nhấp. Giải thích vì sao chưa thể báo J1 đã đạt mục tiêu nghiệp vụ và vì sao phản hồi R-A không được đếm là hiển thị.

### Bài 4. Quyết định mở rộng một thử nghiệm

Một thử nghiệm từ đồng nghĩa phân ngẫu nhiên theo người trước khi họ mở thư viện. Mỗi nhóm có 200 hành trình đủ điều kiện đầu tiên của 200 người, đã đủ 24 giờ; kết quả mục tiêu được nối đúng. Nhóm A có 120 hành trình hoàn tất, trong đó nhóm từng tìm kiếm gồm 100 hành trình và 60 hoàn tất. Nhóm B có 130 hành trình hoàn tất, trong đó nhóm từng tìm kiếm gồm 150 hành trình và 90 hoàn tất. Số hành trình gặp ít nhất một lỗi tạo dự án là A: 2, B: 14, tính trên toàn bộ 200 hành trình mỗi nhóm.

Nhóm đã chốt quy tắc an toàn vận hành: **tạm dừng mở rộng nếu tỷ lệ hành trình gặp lỗi của B cao hơn A trên 2 điểm phần trăm tại lần rà soát này**, không chờ kết luận hiệu quả thống kê. Chưa cung cấp kế hoạch cỡ mẫu, khoảng bất định hoặc kết quả kiểm tra phân nhóm.

**Đầu ra:** Tính chênh lệch hoàn tất trên toàn bộ tập đủ điều kiện và tỷ lệ hoàn tất trong nhóm từng tìm của từng nhánh. Giải thích vì sao không dùng riêng nhóm từng tìm làm so sánh nhân quả chính. Tính chỉ số lỗi, áp dụng quy tắc an toàn và viết một quyết định ngắn kèm ba kiểm tra cần làm trước khi cân nhắc mở rộng trở lại. Không tự tuyên bố ý nghĩa thống kê từ các tỷ lệ điểm.

## Câu hỏi tự kiểm tra

1. Tại sao đường đi ngược từ sự kiện hoàn tất không đủ để tìm được con đường làm tăng xác suất thành công?
2. Khi một phân đoạn không có yêu cầu nào hiển thị kết quả, nên báo tỷ lệ kết quả rỗng thế nào? Điều gì khác với 0% trên mẫu số dương?
3. Sự kiện cuối trước khi một hành trình im lặng cho biết điều gì và không cho biết điều gì?
4. Với trang trả lời trực tiếp câu hỏi ngay trong kết quả tìm kiếm, tại sao không nhấp có thể không phải là thất bại?
5. Vì sao gom truy vấn thành nhóm ý định và đặt ngưỡng quy mô nhóm chưa tự bảo đảm dữ liệu đã ẩn danh?
6. Điều gì xảy ra với khả năng so sánh nếu báo cáo cũ dùng cửa sổ một ngày còn báo cáo mới dùng bảy ngày?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1. Tính chỉ số tìm kiếm và nhận diện giới hạn

**1–2. Phép tính các chỉ số yêu cầu:**

- Kết quả rỗng trong số đã hiển thị kết quả: `30 / (150 + 30) ≈ 16,7%`.
- Hiển thị lỗi trên số gửi: `12 / 200 = 6%`.
- Chưa có trạng thái trong 30 giây: `8 / 200 = 4%`.
- Có nhấp trong số có kết quả không rỗng: `90 / 150 = 60%`.
- Không nhấp trong số có kết quả không rỗng: `(150 − 90) / 150 = 40%`.

`30 / 200 = 15%` cũng là một tỷ lệ mô tả được, nhưng đó là “yêu cầu có kết quả rỗng trên mọi yêu cầu gửi”, khác mẫu số với câu hỏi thứ nhất. Không thay hai cách đo cho nhau khi so sánh các giai đoạn có tỷ lệ lỗi khác nhau.

**3. Đơn vị đếm:** 60 là số người, 90 là số yêu cầu có nhấp. Một người có thể tạo nhiều yêu cầu. Cần tập người có nhấp đủ điều kiện và số người trong chính tập đó tải thành công trong một cửa sổ xác định, hoặc một mô hình theo hành trình/yêu cầu được định nghĩa riêng. Không thể sửa vấn đề chỉ bằng đổi tên tỷ lệ.

**4. Hướng điều tra:**

- Với kết quả rỗng: kiểm tra nội dung có tồn tại, chỉ mục có cập nhật, bộ lọc có loại hết kết quả, quyền truy cập có đúng và từ ngữ có khớp không.
- Với kết quả không rỗng nhưng không nhấp: kiểm tra độ liên quan, thông tin tóm tắt, vị trí hiển thị, khả năng mở kết quả và khả năng trang đã cung cấp đủ câu trả lời mà không cần nhấp.

**5. Giả thuyết và đo lường:** Một giả thuyết hợp lệ có thể là: “Với người tìm tài liệu theo tên gọi nội bộ đã được xác nhận, thêm từ đồng nghĩa sẽ giúp họ tải được tài liệu phù hợp trong hành trình.” Chỉ số kết quả có thể là tỷ lệ hành trình đủ điều kiện có tải thành công; chỉ số bảo vệ có thể là tỷ lệ lỗi tải hoặc phản hồi tài liệu không phù hợp. Cần mã hành trình, điều kiện đủ, sự kiện xác nhận tải, cách thu thập phản hồi và cửa sổ đã chốt. Không dùng riêng việc tăng lượt nhấp để chứng minh giả thuyết.

**6. Giới hạn tính bỏ dở:** Để tính bỏ dở toàn hành trình, còn cần điểm bắt đầu, mục tiêu, đơn vị phân tích, cách nối định danh, hạn quan sát và tập hành trình đã đủ hạn. Một yêu cầu không được nhấp chưa đồng nghĩa cả hành trình không hoàn thành.

### Bài 2. Cửa sổ quan sát và nhóm chưa đủ hạn

- Hoàn tất trong 24 giờ: `54/90 = 60%`.
- Chưa hoàn tất trong 24 giờ: `36/90 = 40%`.
- Báo riêng 30 hành trình chưa đủ hạn, trong đó 12 đã hoàn tất quan sát được. Không đưa phần còn lại thành bỏ dở vì họ vẫn còn thời gian để hoàn tất; nhóm này sẽ được đánh giá lại khi đủ hạn.
- `66/120 = 55%` chỉ mô tả phần đã thấy hoàn tất tại lúc chốt trên tập có thời gian quan sát khác nhau; chưa phải kết quả hoàn chỉnh trong 24 giờ của cả 120 hành trình.

Câu kết luận phù hợp: “Trong 90 hành trình đã đủ 24 giờ quan sát, 60% hoàn tất và 40% chưa ghi nhận hoàn tất trong cửa sổ; 30 hành trình mới được theo dõi riêng.” Câu này không suy đoán người dùng thất vọng hay rời sản phẩm vĩnh viễn.

### Bài 3. Phản hồi sai thứ tự và yêu cầu bị thay thế

| Loại | Số yêu cầu |
| --- | ---: |
| Gửi | 2 |
| Hiển thị không rỗng | 1 |
| Hiển thị rỗng | 0 |
| Hiển thị lỗi | 0 |
| Hủy được ghi nhận | 1 |
| Chưa có trạng thái trong 30 giây | 0 |

R-A được hủy trước phản hồi và phản hồi không vẽ lên giao diện, nên không thuộc nhóm đã hiển thị. R-B chỉ có một lần hiển thị hiệu lực sau khử bản sao E5; lần nhấp phải gắn R-B và chỉ làm tử số yêu cầu có nhấp tăng một. Tỷ lệ nhấp theo yêu cầu hiển thị không rỗng là `1/1 = 100%`, nhưng mẫu rất nhỏ, không chứng minh chất lượng cho tập người dùng rộng hơn. Chưa có sự kiện xác nhận mục tiêu nghiệp vụ của J1 nên không thể đổi nhấp thành hoàn tất; hủy R-A cũng không chứng minh J1 bỏ dở.

### Bài 4. Quyết định mở rộng một thử nghiệm

- Tỷ lệ hoàn tất toàn tập A: `120/200 = 60%`; B: `130/200 = 65%`; B cao hơn **5 điểm phần trăm**, là ước lượng điểm chưa kèm độ bất định.
- Trong nhóm từng tìm: A `60/100 = 60%`; B `90/150 = 60%`. Tìm kiếm là hành vi sau phân nhóm, có thể bị can thiệp thay đổi; hai nhóm phụ không còn là cùng một tập đủ điều kiện xác định trước tiếp xúc. Không dùng chênh lệch 0 ở nhóm phụ để phủ nhận, hoặc khẳng định, tác động trên toàn tập.
- Tỷ lệ gặp lỗi A: `2/200 = 1%`; B: `14/200 = 7%`; chênh lệch **+6 điểm phần trăm**, vượt quy tắc tạm dừng mở rộng là trên +2 điểm phần trăm.

Quyết định: “Tạm dừng mở rộng B theo quy tắc an toàn đã chốt; điều tra lỗi trước khi xét lợi ích +5 điểm phần trăm. Chưa kết luận B cải thiện chắc chắn hoặc xác định lỗi do cơ chế nào.”

Ba kiểm tra cần có: (1) xác minh phân nhóm, mức tiếp xúc và chất lượng nối sự kiện để loại lỗi đo; (2) chẩn đoán nhóm lỗi theo phiên bản, quyền và tác vụ rồi nghiệm thu bản sửa; (3) đối chiếu kế hoạch cỡ mẫu, thời gian quan sát, khoảng bất định và các chỉ số bảo vệ đã định trước. Quy tắc an toàn vận hành cho phép tạm dừng mà không cần biến dữ liệu hiện tại thành một kết luận nhân quả chắc chắn.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Đường đi ngược từ hoàn tất chỉ chọn người đã thành công và loại những người đi cùng đường nhưng không thành công. Nó mô tả đường đến kết quả trong nhóm được chọn, chưa có mẫu số so sánh để suy ra hiệu quả nhân quả.
2. Báo “không áp dụng, R = 0”, kèm số lượng các trạng thái khác. 0% trên mẫu số dương nghĩa là có quan sát kết quả nhưng không có yêu cầu rỗng; mẫu số 0 nghĩa là không có cơ sở tính tỷ lệ đó.
3. Sự kiện cuối là dấu vết cuối được ghi nhận theo quy tắc sắp thứ tự. Nó không xác nhận nguyên nhân dừng, trạng thái tâm lý hoặc việc người dùng không hoàn tất ngoài phạm vi ghi nhận.
4. Người dùng có thể đã đọc đủ câu trả lời mà không cần mở trang khác. Cần chỉ số gắn với mục tiêu tác vụ hoặc phản hồi phù hợp, không ép mọi thành công phải có nhấp.
5. Nhóm ý định hiếm hoặc kết hợp với thuộc tính khác vẫn có thể tiết lộ thông tin; dữ liệu gốc còn nguyên cũng vẫn nhạy cảm. Cần giảm dữ liệu, kiểm soát quyền và phạm vi chia sẻ, không chỉ đổi nhãn truy vấn.
6. Bảy ngày cho thêm cơ hội hoàn tất nên tỷ lệ có thể đổi ngay cả khi sản phẩm không thay đổi. Phải tính lại hai nhóm trên cùng cửa sổ và tập đã đủ hạn trước khi diễn giải chênh lệch.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi tỷ lệ có tử số, mẫu số, đơn vị đếm và điều kiện đủ được ghi rõ; tử số là tập con của đúng mẫu số.
- [ ] Đường đi ghi điểm neo, hướng, loại nút, quy tắc chọn lần xuất hiện và xử lý lặp; công bố nhánh khác hoặc nhánh bị ẩn.
- [ ] Kết quả rỗng, lỗi hiển thị, hủy và thiếu trạng thái được phân loại riêng theo cùng quy tắc thời hạn.
- [ ] Các hành trình chưa đủ cửa sổ được tách khỏi tỷ lệ cố định; thời điểm chốt, dữ liệu muộn và quy tắc cập nhật được công bố.
- [ ] Khử trùng lặp theo mã sự kiện và kiểm tra nhấp nối đúng yêu cầu thực sự hiển thị, kể cả khi đổi truy vấn nhanh.
- [ ] Mẫu số bằng 0 được báo không áp dụng; nhóm nhỏ được ghi kích thước và giới hạn suy luận, không xếp hạng chắc chắn.
- [ ] Từ “bỏ dở” đi kèm định nghĩa quan sát; sự kiện cuối không được viết như nguyên nhân hoặc động cơ đã xác nhận.
- [ ] Kết luận tách quan sát, giả thuyết, giải thích thay thế và điều chưa thể nói; không biến tương quan thành nhân quả.
- [ ] Báo cáo chỉ chứa dữ liệu truy vấn cần thiết đã xử lý an toàn, đúng phạm vi người xem và thời gian lưu chi tiết.
- [ ] Đề xuất có kết quả người dùng cần đạt, chỉ số bảo vệ, người phụ trách và điều kiện xem lại; không chỉ nhắm làm đẹp chỉ số nhấp hoặc tỷ lệ rỗng.

## Ghi nhớ

Phân tích đường đi cho biết nơi nên nhìn; tìm kiếm nội bộ cho thấy dấu hiệu về nhu cầu; đo điểm bỏ dở giúp lượng hóa khoảng cách đến kết quả. Khi ghép ba góc nhìn với định nghĩa đo lường rõ ràng và một phép kiểm chứng phù hợp, nhóm sản phẩm mới có cơ sở để ưu tiên, ra mắt và điều chỉnh hướng phát triển.

## Tài liệu tham khảo

- [Google Analytics — Path exploration](https://support.google.com/analytics/answer/9317498?hl=en): Tra cách chọn điểm đầu hoặc điểm cuối và mở rộng các nhánh đường đi xuôi, ngược.
- [Google Analytics — Funnel exploration](https://support.google.com/analytics/answer/9327974?hl=en): Tra quy tắc thứ tự bước và sự khác biệt giữa phễu mở, phễu đóng khi diễn giải điểm rơi.
- [Algolia — Why are some click events not used for click analytics?](https://support.algolia.com/hc/en-us/articles/4406981877649-Why-are-some-click-events-not-used-for-click-analytics): Tra vai trò của `queryID` trong việc nối sự kiện nhấp và chuyển đổi với tìm kiếm; đối chiếu với mã yêu cầu trong hợp đồng đo lường của bài.
- [Algolia — Why does a query appear in Searches Without Results even though it returns results when I test it?](https://support.algolia.com/hc/en-us/articles/49926439511569-Why-does-a-query-appear-in-Searches-Without-Results-even-though-it-returns-results-when-I-test-it): Tra ảnh hưởng của thay đổi chỉ mục và bộ lọc lúc gửi yêu cầu khi điều tra truy vấn rỗng.

Các nguồn mô tả công cụ cụ thể; công thức và cửa sổ 30 giây, năm phút, 24 giờ trong bài là hợp đồng minh họa đã nêu, không mặc nhiên là định nghĩa mặc định của những công cụ đó.
