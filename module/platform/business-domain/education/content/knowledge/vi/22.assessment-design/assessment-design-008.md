# Ngân hàng câu hỏi, ma trận và phiên bản đề thi

> **Trọng tâm bài học:** Nối ngân hàng câu hỏi có phiên bản với ma trận đã duyệt và hồ sơ đề thực tế của từng lần thi. **Nguyên tắc cốt lõi:** Đủ số câu và đủ tổng điểm chưa chứng minh đề hợp lệ; mọi quyết định tuyển chọn, phát hành hay điều chỉnh chấm phải giữ được căn cứ chương trình, chính sách và phiên bản đã sử dụng.

## Mục tiêu học tập

- Phân biệt phiên bản câu hỏi, phiên bản ma trận, phiên bản đề học thuật, bản phân phối và lần thi cá nhân.
- Kiểm chứng số mục, điểm từng chuẩn đầu ra, hình thức và độ khó của đề theo ma trận cụ thể.
- Xác định tập câu đủ điều kiện theo chương trình của khóa, đề cương và chính sách của cơ sở đào tạo.
- Thiết kế hồ sơ đóng băng, ánh xạ phân phối và tiêu chí nghiệm thu phát hành có thể truy vết.
- Xử lý thiếu nhóm câu độc lập, sai câu trước thi và nghi vấn khóa đáp án sau thi mà không sửa ngầm lịch sử.

## 1. Mục tiêu và phạm vi

Một đề thi có thể đủ số câu nhưng vẫn sai phạm vi chương trình, lệch mức độ đánh giá hoặc không thể giải trình khi sinh viên phúc khảo. Phân tích nghiệp vụ cần nối được ba việc:

- Quản lý câu hỏi như tài sản học thuật có nguồn gốc, người chịu trách nhiệm và lịch sử thay đổi.
- Biến yêu cầu đánh giá thành ma trận có thể kiểm tra trước khi tạo đề.
- Lưu đúng phiên bản đề, đáp án và hướng dẫn chấm đã dùng cho từng lần thi.

Bài này tập trung vào nghiệp vụ giáo dục và đào tạo, không lặp lại các kỹ thuật BA nền tảng. Đầu ra mong đợi là bộ quy tắc đủ rõ để phòng khảo thí, khoa, giảng viên và bộ phận học vụ thống nhất: ai được dùng câu hỏi nào, đề phải đáp ứng điều gì, thay đổi nào cần duyệt và kết quả nào bị ảnh hưởng.

**Mọi mã cơ sở đào tạo, chính sách và số liệu dưới đây đều là dữ liệu giả định để học tập.** Không coi các ngưỡng, thời hạn hay thẩm quyền trong ví dụ là quy định chung cho mọi trường.

## 2. Phân biệt các đối tượng trước khi thiết kế

| Đối tượng | Ý nghĩa trong nghiệp vụ | Không được nhầm với |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã, số tín chỉ và chuẩn đầu ra | Một lớp được mở ở một kỳ |
| Lớp học phần | Đợt tổ chức giảng dạy học phần cho một nhóm người học trong kỳ học | Mã học phần dùng lâu dài |
| Kỳ học | Khoảng tổ chức học tập, có lịch học vụ riêng | Phiên bản chương trình hoặc số lần thi |
| Lần đăng ký | Bản ghi một người học đăng ký vào lớp học phần; có trạng thái và lịch sử rút/hủy/học lại | Một lần dự thi |
| Lần thi | Một lần người học tham gia hoặc được ghi nhận xử lý đối với một kỳ đánh giá cụ thể | Lần đăng ký học phần hoặc mã đề |
| Câu hỏi | Định danh ổn định của một nội dung đánh giá | Bản nội dung mới nhất đang hiển thị |
| Phiên bản câu hỏi | Nội dung, dữ kiện, đáp án, hướng dẫn chấm và thuộc tính học thuật tại một lần phát hành | Một bản đảo thứ tự đáp án |
| Ma trận đề | Đặc tả nội dung, chuẩn đầu ra, mức độ và cơ cấu điểm cần được đánh giá | Danh sách câu hỏi cụ thể |
| Phiên bản đề thi | Bộ câu hỏi, điểm, chỉ dẫn và tài liệu chấm được đóng băng, duyệt cho một mục đích sử dụng | Mã đề in trên giấy |
| Bản phân phối | Cách một phiên bản đề được sắp thứ tự câu, đáp án hoặc gán bộ tham số cho thí sinh | Một lần thi mới của thí sinh |

Ví dụ: một sinh viên học lại Cơ sở dữ liệu ở kỳ sau có **lần đăng ký mới**. Trong một lần đăng ký, sinh viên có thể có lần thi chính và lần thi bổ sung nếu chính sách áp dụng cho phép. Hai sinh viên dùng mã đề khác nhau trong cùng đợt thi không vì thế mà có số lần đăng ký hoặc số lần thi khác nhau.

Nên xác định rõ cả **đợt thi**: sự kiện tổ chức đánh giá cho một hoặc nhiều lớp học phần. Đợt thi liên kết nhiều lần thi cá nhân; bản thân đợt thi không phải lần thi của một người.

## 3. Ngữ cảnh áp dụng: chương trình và chính sách phải có phiên bản

Giả sử Cơ sở đào tạo Minh Sơn quản lý học phần CSDL201, 3 tín chỉ:

| Thành phần ngữ cảnh | Giá trị giả định |
|---|---|
| Cơ sở đào tạo | MS |
| Khóa tuyển sinh | K24 |
| Chương trình áp dụng | CNTT-K24.v2 |
| Đề cương học phần | CSDL201-DC.v3, đã được xác nhận phù hợp với CNTT-K24.v2 |
| Kỳ học, lớp học phần | HK1-2026; CSDL201-L01 và CSDL201-L02 |
| Quy định học vụ | MS-HV-2026.1 |
| Quy định đánh giá | MS-DG-2026.2 |
| Thành phần đang thiết kế | Thi cuối kỳ, thang điểm đề 10 |
| Trọng số thành phần | 50% điểm học phần theo đề cương trong ví dụ |

Điểm đề thi 8/10 đóng góp 4 điểm vào tổng điểm học phần khi trọng số là 50%; **đề vẫn được thiết kế trên thang 10**, không phải thang 5. Các điều kiện như điểm tối thiểu của thành phần, cách làm tròn hoặc điều kiện được dự thi phải được đọc từ đúng chính sách, không suy ra từ trọng số.

Hai lớp cùng mã CSDL201 chưa đủ để kết luận dùng chung ma trận. Cần đối chiếu chương trình áp dụng cho người học, đề cương, chuẩn đầu ra, nội dung đã tổ chức học và chính sách đánh giá. Nếu có người học chuyển chương trình, quyết định chuyển tiếp phải chỉ rõ phiên bản được áp dụng.

Trường hợp một đề được dùng cho nhiều nhóm chương trình, hồ sơ duyệt phải nêu các nhóm đó và căn cứ tương thích. Không lấy chương trình mới nhất thay thế âm thầm cho chương trình của khóa cũ.

## 4. Thiết kế ngân hàng câu hỏi theo đơn vị có thể kiểm soát

### 4.1. Hồ sơ tối thiểu của một phiên bản câu hỏi

| Nhóm thông tin | Nội dung cần quản lý | Mục đích nghiệp vụ |
|---|---|---|
| Định danh | Mã câu hỏi, số phiên bản, nhóm câu tương tự, cơ sở sở hữu | Phân biệt câu độc lập với bản sửa hoặc câu dẫn xuất |
| Nội dung | Đề bài, hình ảnh, bảng dữ liệu, tệp đính kèm, yêu cầu trả lời | Tái hiện đầy đủ điều thí sinh đã thấy |
| Phạm vi học thuật | Học phần, chủ đề, chuẩn đầu ra, đề cương/chương trình tương thích | Chọn đúng nội dung người học cần được đánh giá |
| Hình thức | Một lựa chọn, nhiều lựa chọn, tự luận, bài thực hành, câu có dữ kiện chung | Xác định cách trình bày và chấm |
| Điểm và chấm | Điểm tối đa, khóa đáp án, tiêu chí chấm, điểm từng phần, điều kiện chấp nhận | Bảo đảm chấm nhất quán |
| Thuộc tính tuyển chọn | Mức nhận thức dự kiến, độ khó dự kiến, thời gian làm dự kiến | Kiểm tra ma trận và tải làm bài |
| Ràng buộc | Câu loại trừ nhau, nhóm phải đi cùng, tài liệu/công cụ được phép | Tránh lộ đáp án hoặc thiếu dữ kiện |
| Nguồn và quyền dùng | Người soạn, nguồn tài liệu, quyền sử dụng, phạm vi chia sẻ | Kiểm soát trách nhiệm và quyền khai thác |
| Vòng đời | Trạng thái, người duyệt, thời điểm hiệu lực, lý do tạm ngừng | Không sử dụng câu chưa đủ điều kiện |
| Lịch sử sử dụng | Đợt thi, nhóm thí sinh đã tiếp xúc, sự cố liên quan | Quản lý tái sử dụng và nguy cơ lộ đề |

**Độ khó dự kiến** là nhận định trước khi sử dụng. **Độ khó quan sát** là kết quả phân tích trên một nhóm bài làm cụ thể. Không ghi đè hai loại này lên nhau. Một câu hỏi có tỷ lệ trả lời đúng cao ở lớp chuyên sâu chưa chắc dễ với nhóm chương trình khác.

Với bài thực hành, môi trường làm bài cũng là một phần nội dung: bộ dữ liệu, phiên bản công cụ được phép, sản phẩm phải nộp và tiêu chí chấm. Không lưu mỗi câu “viết truy vấn” rồi để dữ liệu thực hành thay đổi theo kho hiện hành.

### 4.2. Câu độc lập, nhóm câu và câu sinh tham số

Một đoạn đọc hoặc bảng dữ liệu có thể dẫn tới nhiều câu. Cần phân biệt:

- **Dữ kiện chung:** phải phân phối cùng những câu phụ thuộc vào nó.
- **Nhóm loại trừ:** hai câu không được xuất hiện cùng một đề vì câu này tiết lộ đáp án câu kia.
- **Nhóm câu tương tự:** các câu thay tên, đổi số hoặc diễn đạt lại nhưng vẫn là cùng một mẫu học thuật.
- **Câu sinh tham số:** nội dung được tạo từ mẫu và bộ tham số đã kiểm tra.

Đếm ba câu đổi số từ cùng mẫu thành ba câu độc lập có thể làm sai đánh giá độ phủ ngân hàng và mức trùng lặp giữa các đề. Tính độc lập phải theo tiêu chí được đơn vị khảo thí chấp thuận.

Với câu sinh tham số, lưu mẫu phiên bản nào, bộ tham số thực tế, đáp án tương ứng và bản nội dung đã hiển thị. Khả năng sinh lại bằng một mã ngẫu nhiên không thay thế được bản lưu đề thực tế.

### 4.3. Vòng đời câu hỏi

Một vòng đời có thể là:

**Nháp → Chờ phản biện → Chờ duyệt → Được phép sử dụng → Tạm ngừng → Lưu trữ.**

Cơ sở đào tạo có thể đặt tên trạng thái khác, nhưng cần làm rõ:

1. Ai được tạo và sửa câu?
2. Người phản biện có được tự duyệt câu của mình không?
3. Phạm vi duyệt áp dụng cho phiên bản nào, chương trình nào và hình thức nào?
4. Câu đã duyệt có thời hạn hiệu lực hoặc giới hạn số lần sử dụng không?
5. Khi có nghi vấn sai hoặc lộ đề, ai được tạm ngừng ngay và ai ra quyết định cuối?
6. Tạm ngừng có ngăn tạo đề mới, phát đề chưa tổ chức hoặc cả hai không?

Phiên bản đã duyệt không nên bị sửa tại chỗ. Người soạn tạo phiên bản mới, thực hiện lại bước duyệt cần thiết. Phiên bản cũ vẫn được lưu để giải trình các lần thi đã dùng nó.

## 5. Ma trận đề: ràng buộc có thể kiểm chứng

Ma trận cần chỉ rõ ít nhất:

- Đối tượng áp dụng: cơ sở, học phần, chương trình/đề cương, thành phần điểm.
- Chuẩn đầu ra và nội dung cần bao phủ.
- Mức nhận thức cần đánh giá, không chỉ nhãn “dễ, vừa, khó”.
- Hình thức, số mục chấm, điểm và thời gian dự kiến.
- Những điều được phép dao động giữa các phiên bản đề.
- Ràng buộc bắt buộc và người có quyền duyệt ngoại lệ.

Chuẩn đầu ra mô tả năng lực; mức nhận thức mô tả yêu cầu thao tác trong câu hỏi; độ khó phản ánh mức thử thách. Ba thông tin này liên quan nhưng không thay thế nhau. Một câu khó do diễn đạt mơ hồ không phải bằng chứng rằng đề đã đánh giá tư duy phân tích.

### 5.1. Ma trận ví dụ MX-CSDL201.v1

Đề cuối kỳ có 90 phút, 23 mục chấm chính, tổng 10 điểm. Trong ví dụ, mỗi mục được gán **một chuẩn đầu ra chính** để tổng hợp điểm, dù có thể có thêm nhãn phụ.

| Nội dung / chuẩn đầu ra chính | Mức nhận thức chính | Trắc nghiệm, 0,25 điểm/câu | Tự luận ngắn, 1,5 điểm/câu | Tình huống, 2 điểm/câu | Tổng điểm |
|---|---|---:|---:|---:|---:|
| Mô hình quan hệ / CLO1 | Hiểu | 8 | 0 | 0 | 2,0 |
| Truy vấn SQL / CLO2 | Vận dụng | 8 | 1 | 0 | 3,5 |
| Giao dịch và nhất quán / CLO3 | Phân tích | 4 | 1 | 1 | 4,5 |
| **Tổng** | | **20** | **2** | **1** | **10,0** |

Các phép kiểm tra phải cho cùng một kết quả:

- Số mục: 20 + 2 + 1 = 23.
- Điểm: 20 × 0,25 + 2 × 1,5 + 1 × 2 = 10.
- Tỷ trọng theo chuẩn đầu ra chính: CLO1 20%, CLO2 35%, CLO3 45%.
- Thời gian dự kiến: trắc nghiệm 30 phút, tự luận ngắn 30 phút, tình huống 25 phút và rà soát bài 5 phút, tổng 90 phút.

Nếu câu tình huống có ba tiêu chí chấm thì vẫn là một mục chấm chính trong ma trận này. Tiêu chí chấm không tự trở thành ba câu bổ sung. Đơn vị đếm phải nhất quán từ đặc tả đến báo cáo.

Nếu cần phân bổ điểm cho nhiều chuẩn đầu ra trong một câu, phải khai báo phần điểm thuộc từng chuẩn và bảo đảm tổng không vượt điểm câu. Không cộng toàn bộ 2 điểm của một câu vào hai chuẩn rồi báo đề có 12 điểm bao phủ.

### 5.2. Chiều độ khó và mức dung sai

Ma trận ví dụ quy định thêm đối với 20 câu trắc nghiệm:

| Độ khó dự kiến | Số câu | Điểm |
|---|---:|---:|
| Dễ | 6 | 1,5 |
| Trung bình | 10 | 2,5 |
| Khó | 4 | 1,0 |
| **Tổng trắc nghiệm** | **20** | **5,0** |

Đây là một chiều ràng buộc khác, không thay thế bảng nội dung. Khi tạo đề phải đáp ứng **đồng thời** số câu từng chủ đề và tổng phân bố độ khó. Nếu chính sách còn yêu cầu số câu khó cho từng chủ đề, phải đặc tả các ô giao nhau; hai bảng tổng biên chưa đủ xác định chúng.

Với đề này, số câu và điểm từng hàng là ràng buộc cứng. Thời gian ước tính của câu có thể dùng để cảnh báo và phản biện; thời lượng thi 90 phút vẫn là điều kiện tổ chức cố định. Không tự biến một cảnh báo thời gian thành quyền tăng giờ hoặc giảm câu.

### 5.3. Quản lý phiên bản ma trận

Thay số câu, điểm từng chuẩn đầu ra hoặc hình thức thi có thể làm thay đổi cách đo năng lực. Vì vậy:

- Tạo ma trận phiên bản mới và ghi lý do thay đổi.
- Xác nhận lại sự phù hợp với đề cương và chính sách đánh giá.
- Ghi rõ áp dụng từ đợt thi, lớp hoặc nhóm người học nào.
- Không sửa ma trận đã dùng cho đợt thi cũ để báo cáo cũ trông hợp lệ.

Nếu thay đổi đòi hỏi sửa đề cương hoặc thông báo trước cho người học, quy trình phải dừng ở bước chờ phê duyệt đó; quyền duyệt đề không mặc nhiên bao gồm quyền đổi cơ cấu đánh giá.

## 6. Kiểm tra khả năng tạo đề trước khi bốc câu

Một câu được tính vào tập ứng viên khi đồng thời đạt điều kiện như:

1. Phiên bản đã được duyệt, còn hiệu lực và được phép dùng tại cơ sở này.
2. Phù hợp với học phần, đề cương và chương trình được khai báo cho đợt thi.
3. Có đủ dữ liệu chấm, tài nguyên đính kèm và hình thức phân phối phù hợp.
4. Không bị tạm ngừng, nghi lộ hoặc loại khỏi nhóm thí sinh theo quy tắc tái sử dụng.
5. Đáp ứng nhãn nội dung, mức nhận thức, độ khó và nhóm phụ thuộc.
6. Không vi phạm quyền sử dụng hoặc giới hạn khai thác.

Chỉ phiên bản đủ điều kiện được tính. Mười phiên bản lịch sử của cùng một câu không phải mười ứng viên độc lập.

### Ví dụ: đủ tổng câu nhưng không tạo được hai đề độc lập

Giả sử cần hai phiên bản đề A và B theo MX-CSDL201.v1, có yêu cầu **không dùng lại cùng nhóm câu tương tự giữa A và B** trong đợt thi này.

| Ô cần chọn | Nhu cầu mỗi đề | Mức tối thiểu cho hai đề nếu độc lập hoàn toàn |
|---|---:|---:|
| Trắc nghiệm CLO1 | 8 | 16 |
| Trắc nghiệm CLO2 | 8 | 16 |
| Trắc nghiệm CLO3 | 4 | 8 |
| Tự luận ngắn CLO2 | 1 | 2 |
| Tự luận ngắn CLO3 | 1 | 2 |
| Tình huống CLO3 | 1 | 2 |

Ngân hàng có hai câu tình huống Q410.v1 và Q411.v2. Cả hai đã duyệt nhưng đều là biến thể của nhóm F410. Sau khi xét quy tắc nhóm tương tự, chỉ còn **một nhóm độc lập**, thiếu một nhóm để tạo hai đề.

Kết quả đúng là báo chưa đủ điều kiện tạo hai đề độc lập, nêu ô thiếu và quy tắc gây thiếu. Các cách xử lý có thể trình người có thẩm quyền là bổ sung và duyệt câu mới, điều chỉnh phương án tổ chức hoặc xin ngoại lệ đúng quy trình. Không tự giảm số câu tình huống, dùng câu chưa duyệt hay lặng lẽ cho hai đề trùng nhóm.

Ngay cả khi mọi ô đều đạt mức tối thiểu, vẫn phải kiểm tra phối hợp: câu loại trừ nhau, dữ kiện chung, phân bố độ khó và các giới hạn sử dụng có thể khiến toàn bộ bài toán không khả thi.

## 7. Từ ma trận đến phiên bản đề thi

Quy trình nghiệp vụ nên có các điểm kiểm soát rõ:

1. **Khởi tạo yêu cầu ra đề:** xác định cơ sở, học phần, đợt thi, nhóm chương trình, chính sách, số phiên bản và cách phân phối.
2. **Chốt ma trận:** dùng đúng phiên bản đã được duyệt cho phạm vi đó.
3. **Lập tập ứng viên:** ghi nhận phiên bản câu hỏi và lý do đủ/không đủ điều kiện.
4. **Tuyển chọn:** thủ công, tự động hoặc kết hợp nhưng đều chịu cùng ràng buộc.
5. **Kiểm tra đề hoàn chỉnh:** tổng điểm, dữ kiện, đáp án, tính độc lập, tài liệu đính kèm và khả năng làm trong thời lượng.
6. **Duyệt và đóng băng:** người có thẩm quyền ký nhận bộ đề cùng tài liệu chấm.
7. **Phân phối có kiểm soát:** tạo mã đề/bản phân phối, chỉ cấp cho đúng đối tượng đúng đợt.
8. **Lưu hồ sơ sử dụng:** ghi phiên bản thực tế đã giao cho từng lần thi.

```mermaid
flowchart TD
    A["Yêu cầu ra đề và phạm vi chương trình"] --> B["Chọn ma trận và chính sách đã duyệt"]
    B --> C["Lọc phiên bản câu đủ điều kiện"]
    C --> D{"Đủ nhóm độc lập và tổ hợp khả thi?"}
    D -->|Không| E["Báo ô thiếu và chờ phương án được duyệt"]
    E --> C
    D -->|Có| F["Tuyển chọn và kiểm tra đề hoàn chỉnh"]
    F --> G{"Đạt toàn bộ ràng buộc?"}
    G -->|Không| F
    G -->|Có| H["Duyệt và đóng băng bộ đề cùng căn cứ chấm"]
    H --> I["Tạo bản phân phối và lưu ánh xạ thực tế"]
    I --> J["Ghi bản phân phối vào từng lần thi"]
    J --> K["Giữ hồ sơ gốc để chấm và phúc khảo"]
```

Nhánh quay lại tuyển chọn không cho phép tự nới ma trận. Nếu phương án xử lý làm đổi ma trận, đề cương hoặc phạm vi chương trình, phải quay về khâu phê duyệt tương ứng trước khi tiếp tục.

Tự động bốc câu là cách lựa chọn, không thay thế phản biện học thuật. Hai đề có cùng số câu dễ, vừa, khó cũng chưa được chứng minh là tương đương. Cần xem yêu cầu suy luận, thời gian, phạm vi kỹ năng và bằng chứng đánh giá phù hợp. Không hứa “ngẫu nhiên nên công bằng”.

### Bản đóng băng cần chứa gì?

| Thành phần | Vì sao phải chốt |
|---|---|
| Mã và phiên bản ma trận | Chứng minh yêu cầu thiết kế ban đầu |
| Danh sách câu theo mã và phiên bản | Tránh lấy nhầm nội dung mới sau khi đề được duyệt |
| Nội dung đề, tệp phụ trợ | Tái hiện đúng đề đã phân phối |
| Điểm từng câu, tổng điểm | Kiểm tra và giải trình kết quả |
| Đáp án, hướng dẫn chấm, tiêu chí chấm | Xác định căn cứ chấm gốc |
| Chỉ dẫn làm bài, công cụ được phép | Tránh khác điều kiện giữa các bản phân phối |
| Người duyệt, phạm vi sử dụng | Phân biệt đề nháp với đề được phép tổ chức |
| Bảng ánh xạ câu/đáp án | Quy đổi thứ tự khi đảo đề |
| Lịch sử phân phối và thay thế | Biết bản nào thật sự đến từng thí sinh |

Có thể dùng mã kiểm tra toàn vẹn cho bộ tệp, nhưng mã đó không thay thế chữ ký/phê duyệt nghiệp vụ, quyền truy cập và hồ sơ phân phối.

## 8. Phiên bản học thuật và mã đề phân phối

Giả sử phiên bản đề DE-CSDL201-FINAL.v1 đã được duyệt. Hai mã đề 101 và 102 chỉ đảo thứ tự câu, phương án lựa chọn, không đổi nội dung hoặc điểm.

Cần lưu ánh xạ để biết câu số 5 của mã 102 tương ứng câu hỏi nào, phiên bản nào, và đáp án hiển thị nào tương ứng phương án chuẩn. Không chấm theo số thứ tự câu hoặc chữ A/B/C/D nếu thiếu ánh xạ này.

| Thay đổi | Cách quản lý phù hợp |
|---|---|
| Đảo thứ tự các câu độc lập | Bản phân phối mới của cùng phiên bản đề nếu quy định cho phép |
| Đảo phương án của câu cho phép đảo | Bản phân phối mới; lưu ánh xạ phương án |
| Đổi dữ kiện, thêm bớt câu, thay điểm | Phiên bản đề học thuật mới, phải kiểm tra và duyệt lại |
| Sửa nội dung câu đã duyệt trong ngân hàng | Phiên bản câu hỏi mới; không tự cập nhật đề đã đóng băng |
| Thay đáp án do phát hiện sai sau thi | Quyết định điều chỉnh chấm có phiên bản, giữ nguyên căn cứ chấm gốc |
| In lại đúng bản đã duyệt do lỗi thiết bị | Lần phát hành/in lại có ghi nhận, không giả tạo thay đổi học thuật |

Không phải câu nào cũng đảo được. Các phương án như “cả A và B”, câu dựa vào thứ tự lập luận hoặc nhóm có dữ kiện chung cần quy tắc riêng. Việc đảo phải bảo toàn ý nghĩa, thứ tự phụ thuộc và khả năng chấm.

Khi cho phép bản phân phối cá nhân hóa, mỗi lần thi vẫn phải truy được nội dung thực tế người học nhận được. Không chỉ lưu tên thuật toán hoặc cấu hình “đảo ngẫu nhiên”.

## 9. Ba vòng đời không được gộp làm một

| Đối tượng | Trạng thái minh họa | Điều trạng thái trả lời |
|---|---|---|
| Phiên bản câu hỏi | Nháp, phản biện, duyệt, được dùng, tạm ngừng, lưu trữ | Câu này có được tuyển chọn không? |
| Phiên bản đề thi | Nháp, kiểm tra, chờ duyệt, đã đóng băng, được phát hành, thu hồi, lưu trữ | Bộ đề này có được phân phối không? |
| Lần thi cá nhân | Đủ điều kiện, đã giao đề, đang làm, đã nộp, vắng, chờ xử lý, có kết quả | Người học này đã trải qua việc gì? |

Câu hỏi bị tạm ngừng không có nghĩa mọi kết quả cũ tự động bị hủy. Đề bị thu hồi cũng không đủ thông tin để kết luận một sinh viên vắng thi. Mỗi chuyển trạng thái cần sự kiện, người có thẩm quyền và phạm vi ảnh hưởng riêng.

Danh sách đủ điều kiện dự thi đến từ nghiệp vụ học vụ theo đúng lần đăng ký và chính sách. Người đang ở danh sách chờ đăng ký lớp không tự động là thí sinh hợp lệ. Nếu chính sách cho dự thi có điều kiện, cần quyết định riêng và cách xử lý kết quả tương ứng.

Quy tắc tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ thuộc quyết định đăng ký học phần. Ngân hàng câu hỏi không được tự xét lại hoặc thay thế những quyết định đó. Tuy nhiên, khi chuẩn bị đợt thi, phải tham chiếu đúng danh sách đăng ký hợp lệ và ghi nhận các thay đổi từ học vụ.

## 10. Thay đổi sau duyệt và xử lý sự cố

### 10.1. Phát hiện sai trước khi thi

Khi Q205.v2 có dữ kiện sai nhưng đang nằm trong đề đã đóng băng:

1. Tạm ngừng việc sử dụng mới của phiên bản câu theo thẩm quyền.
2. Tra cứu tất cả đề chưa tổ chức đang tham chiếu Q205.v2.
3. Tạo câu hoặc phiên bản thay thế, kiểm tra lại ma trận và tổng điểm.
4. Duyệt phiên bản đề mới; xác định mã đề, tệp và bản in cũ cần thu hồi.
5. Xác nhận bộ phận tổ chức chỉ dùng phiên bản mới.

Tạo Q205.v3 trong ngân hàng chưa hoàn thành việc thay đề. Nếu DE-CSDL201-FINAL.v1 vẫn chứa Q205.v2 thì phiên bản cũ vẫn có nguy cơ bị phát ra.

### 10.2. Phát hiện sai sau khi đã làm bài

Không sửa âm thầm khóa đáp án trong ngân hàng rồi chạy lại điểm. Cần hồ sơ điều chỉnh gồm:

- Câu hỏi, phiên bản đề và bản phân phối bị ảnh hưởng.
- Phân tích lỗi cùng bằng chứng phản biện.
- Nhóm lần thi chịu tác động, kể cả nhóm dùng mã đề khác.
- Phương án xử lý theo chính sách cụ thể: sửa khóa đáp án, chấp nhận thêm đáp án, bỏ câu hoặc cách khác được phê duyệt.
- Công thức tính điểm mới nếu mẫu số hoặc tổng điểm thay đổi.
- Người duyệt, phiên bản quy tắc chấm mới và cách thông báo.
- Kết quả trước/sau và các hồ sơ phụ thuộc cần cập nhật.

**Không mặc định bỏ một câu là tự động quy đổi về thang 10.** Chính sách phải quy định hoặc quyết định có thẩm quyền phải chốt cách tính. Nếu kết quả đã được công bố hoặc dùng xét học vụ, cần đánh dấu trạng thái xử lý, kiểm soát việc cập nhật và thông báo theo phạm vi được phép.

### 10.3. Phúc khảo

Hồ sơ phúc khảo phải đối chiếu:

- Đề và bản phân phối thực tế.
- Bài làm đã nộp, dấu vết nộp bài và các tệp kèm theo.
- Khóa đáp án/tiêu chí chấm gốc.
- Các quyết định điều chỉnh đã áp dụng.
- Lần chấm, người chấm và kết quả theo đúng quyền truy cập.

Quyền phúc khảo, thời hạn, phí nếu có, phạm vi được xem bài và phương thức chấm lại đều gắn với MS-DG-2026.2 hoặc chính sách thực tế tương ứng. Không suy ra rằng phúc khảo luôn làm tăng điểm hoặc cho phép xem toàn bộ ngân hàng.

Nếu phát hiện lỗi hệ thống từ một hồ sơ phúc khảo, mở quy trình xem xét toàn bộ phạm vi có thể bị ảnh hưởng; không chỉ sửa người đã gửi đơn.

## 11. Liên kết với học lại, thi bổ sung và công nhận tín chỉ

### Học lại

Một lần đăng ký học lại có thể chịu chương trình chuyển tiếp hoặc đề cương khác. Việc chọn ma trận phải dựa trên quyết định áp dụng cho lần đăng ký mới đó, không tự sao chép đề cũ hoặc lấy đề hiện hành bất kể khóa.

Quy tắc hạn chế gặp lại câu từng làm phải xác định phạm vi: cùng câu chính xác, cùng nhóm câu tương tự hay cùng mẫu tham số; áp dụng trong khoảng nào và với dữ liệu lịch sử nào. Nếu không đủ câu thay thế, báo thiếu ngân hàng hoặc xin xử lý theo thẩm quyền, không tự nới quy tắc.

### Thi bổ sung hoặc tổ chức lại

Phân biệt một lần thi mới hợp lệ theo chính sách với việc tiếp tục một lần thi bị gián đoạn. Việc này quyết định mã lần thi, số lượt được tính, hồ sơ sự cố và bộ đề cần phân phối.

Một đề dự phòng chỉ được dùng nếu đã có phạm vi duyệt phù hợp và còn đáp ứng ma trận, chương trình, bảo mật. Nhãn “dự phòng” không miễn quy trình kiểm tra.

### Công nhận tín chỉ

Kết quả được công nhận từ cơ sở khác cần hồ sơ công nhận, phạm vi học phần tương đương và quyết định học vụ. Không tạo một lần thi nội bộ giả hoặc gán mã đề để làm đầy dữ liệu.

Nếu cơ sở yêu cầu đánh giá bổ sung cho phần năng lực còn thiếu, đó là hoạt động đánh giá có căn cứ riêng: cần ma trận, đề, lần thi và chính sách áp dụng tương ứng. Không mặc nhiên bắt người đã được công nhận tín chỉ thi lại toàn bộ.

## 12. Bảo mật và trách nhiệm học thuật

Ngân hàng vừa là nguồn học liệu có kiểm soát vừa có thể chứa nội dung mật trước kỳ thi. Cần tách:

- Người soạn câu với người duyệt theo nguyên tắc của cơ sở.
- Quyền xem câu trong phạm vi phụ trách với quyền xuất toàn bộ ngân hàng.
- Quyền phản biện với quyền xem đề cuối cùng sẽ tổ chức.
- Quyền phân phối đề với quyền xem khóa đáp án.
- Quyền phân tích thống kê với quyền đọc thông tin nhận diện sinh viên.

Nhật ký cần ghi những hành vi có ý nghĩa như xem đề mật, xuất tệp, duyệt, phát hành, thay thế và điều chỉnh chấm. Cơ chế lưu giữ, xóa và ẩn danh hồ sơ phải theo chính sách của cơ sở và yêu cầu pháp lý áp dụng; không đặt một thời hạn dùng chung tùy ý.

Đề phát cho thí sinh không được chứa đáp án hoặc ghi chú phản biện ẩn trong tệp. Tệp đính kèm, bản in thử, bản dịch và bản dành cho nhu cầu hỗ trợ cũng cần nằm trong hồ sơ kiểm soát.

Với người học có điều chỉnh điều kiện dự thi, chỉ chia sẻ thông tin cần cho tổ chức thi. Quyết định hỗ trợ, thời lượng hoặc hình thức thay thế phải có căn cứ và thẩm quyền; cần xác nhận vẫn đo đúng chuẩn đầu ra. Không dùng chính nhãn hỗ trợ để suy diễn năng lực hoặc tự giảm yêu cầu học thuật.

Sau thi, thống kê câu hỏi là tín hiệu để phản biện. Tỷ lệ đúng thấp có thể do câu khó, sai dữ kiện, giảng dạy chưa phù hợp hoặc nhóm thí sinh khác nhau. Không tự động loại câu hay đổi điểm chỉ vì một chỉ số xấu, nhất là với mẫu nhỏ.

## 13. Quy tắc và tình huống kiểm chứng nghiệp vụ

Các quy tắc dưới đây minh họa cho phạm vi MS và các phiên bản chính sách trong bài; khi áp dụng thực tế phải được cơ sở đào tạo xác nhận.

| Mã | Quy tắc cần thể hiện |
|---|---|
| QT01 | Chỉ tuyển chọn phiên bản câu được phép sử dụng và phù hợp phạm vi chương trình/đề cương đã duyệt |
| QT02 | Đề phải thỏa đồng thời số mục, điểm, nội dung, mức nhận thức và các ràng buộc liên quan của ma trận |
| QT03 | Phiên bản đề đã duyệt phải đóng băng cả nội dung, tài nguyên, đáp án và tiêu chí chấm |
| QT04 | Mỗi bản phân phối có ánh xạ đầy đủ về câu hỏi/phiên bản và phương án chuẩn |
| QT05 | Mỗi lần thi truy được chính xác bộ đề đã phân phối, không chỉ mã học phần hoặc mã đợt thi |
| QT06 | Thay đổi sau khi đề được sử dụng phải giữ căn cứ gốc và có quyết định xử lý theo phạm vi ảnh hưởng |
| QT07 | Không dùng phiên bản chính sách hoặc chương trình mới nhất để diễn giải lại lịch sử một cách ngầm định |

### Các ca kiểm chứng quan trọng

| Tình huống | Kết quả nghiệp vụ mong đợi |
|---|---|
| Đề đủ 23 mục và 10 điểm nhưng CLO3 chỉ có 3,5 điểm | Không đạt ma trận v1; nêu rõ thiếu 1 điểm CLO3 |
| Có 2 câu tình huống nhưng cùng nhóm F410, trong khi cần 2 đề độc lập theo nhóm | Không xác nhận đủ ngân hàng; cần thêm một nhóm độc lập hoặc quyết định ngoại lệ hợp lệ |
| Q205.v3 vừa được duyệt, đề cũ đã chốt Q205.v2 | Đề cũ giữ v2; nếu v2 không còn được dùng thì thực hiện quy trình thay thế đề |
| Mã 101 và 102 đảo đáp án khác nhau | Chấm theo ánh xạ thực tế từng bản; không dùng chung vị trí A/B/C/D |
| Người học K24 và K25 cùng mã học phần | Kiểm tra tính tương thích chương trình/đề cương trước khi duyệt dùng chung đề |
| Sinh viên còn ở danh sách chờ đăng ký lớp | Không tự tạo quyền dự thi chỉ từ danh sách chờ; chuyển đúng quy trình học vụ |
| Lỗi khóa đáp án xuất hiện ở mọi mã đề | Xác định toàn bộ lần thi liên quan và xử lý theo quyết định, không chỉ sửa một mã hoặc một đơn phúc khảo |
| Người học được công nhận tín chỉ | Lưu quyết định công nhận; không dựng bài thi hoặc phiên bản đề không tồn tại |

Một ca kiểm chứng tốt phải nêu được căn cứ nào khiến hệ thống cho qua hoặc chặn lại. Thông báo “đề không hợp lệ” mà không chỉ rõ ma trận, ô thiếu hoặc phiên bản xung đột sẽ khó giúp phòng khảo thí xử lý.

## Sản phẩm mẫu: hồ sơ nghiệm thu phát hành một đề

### Bối cảnh và đầu vào

Đây là một đợt minh họa **độc lập** với ca tạo hai đề A/B ở mục 6. Phòng khảo thí MS nhận yêu cầu DT-MAU-01: thi cuối kỳ CSDL201 cho K24, hai lớp CSDL201-L01/L02 trong HK1-2026, dùng CNTT-K24.v2, CSDL201-DC.v3, MS-HV-2026.1, MS-DG-2026.2 và MX-CSDL201.v1. Yêu cầu chỉ có **một phiên bản đề học thuật và một bản phân phối M01 không đảo câu/phương án**, không phải hai đề độc lập.

Giả định hồ sơ học vụ đã xác nhận danh sách dự thi theo từng lần đăng ký. Phản biện đã xác nhận các phiên bản câu dưới đây được phép sử dụng, có đủ nội dung/tệp phụ trợ/khóa đáp án/tiêu chí chấm, không có phụ thuộc hoặc loại trừ chưa giải quyết. Các nhóm câu trong bộ chọn là độc lập. Thời lượng làm bài dự kiến là 30 + 30 + 25 + 5 = 90 phút, đúng ma trận; điều kiện công cụ được phép được chốt theo đề cương. Đây là dữ kiện của ca mẫu, không phải kết luận tự động từ số câu.

### Đầu ra 1: danh mục tuyển chọn đã chốt

Trong mỗi ô danh sách dưới đây, thứ tự mã câu tương ứng lần lượt với vị trí M01; mọi câu đều chỉ có một chuẩn đầu ra chính. Mã câu là dữ liệu học tập, không phải nội dung một đề thi thật.

| Vị trí M01 | Phiên bản câu hỏi theo thứ tự | Chuẩn / hình thức | Cơ cấu độ khó trắc nghiệm | Điểm mỗi câu | Điểm nhóm |
|---|---|---|---|---:|---:|
| 1–8 | Q001.v1, Q002.v1, Q003.v1, Q004.v1, Q005.v1, Q006.v1, Q007.v1, Q008.v1 | CLO1 / trắc nghiệm | 3 dễ, 4 trung bình, 1 khó | 0,25 | 2,0 |
| 9–16 | Q101.v1, Q102.v1, Q103.v1, Q104.v1, Q105.v1, Q106.v1, Q107.v1, Q108.v1 | CLO2 / trắc nghiệm | 2 dễ, 4 trung bình, 2 khó | 0,25 | 2,0 |
| 17–20 | Q201.v1, Q202.v1, Q203.v1, Q204.v1 | CLO3 / trắc nghiệm | 1 dễ, 2 trung bình, 1 khó | 0,25 | 1,0 |
| 21 | Q301.v1 | CLO2 / tự luận ngắn | Không thuộc chiều 20 câu trắc nghiệm | 1,5 | 1,5 |
| 22 | Q302.v1 | CLO3 / tự luận ngắn | Không thuộc chiều 20 câu trắc nghiệm | 1,5 | 1,5 |
| 23 | Q410.v1 | CLO3 / tình huống | Không thuộc chiều 20 câu trắc nghiệm | 2,0 | 2,0 |
| **Tổng** | **23 phiên bản câu được chọn** | **20 trắc nghiệm, 2 tự luận, 1 tình huống** | **6 dễ, 10 trung bình, 4 khó** | | **10,0** |

Điểm CLO1/CLO2/CLO3 lần lượt là 2,0/3,5/4,5, nên tỷ trọng là 20%/35%/45%. M01 giữ nguyên vị trí phương án chuẩn của từng câu, nhưng hồ sơ vẫn lưu ánh xạ phương án thực tế, không suy từ nhãn “không đảo”.

### Đầu ra 2: bộ quy tắc quyết định phát hành

G1–G5 là các cổng trước phát hành: chỉ khi cả năm đạt mới được phép giao đề, cổng không đạt phải ghi lý do cụ thể. G6 là bước xác nhận sau giao đề; chỉ đánh dấu hoàn tất giao khi có liên kết và bằng chứng thực tế, không đòi bằng chứng đã giao để cấp phép phát hành lần đầu.

| Cổng | Điều kiện chấp nhận | Kết quả của ca DT-MAU-01 | Nếu không đạt |
|---|---|---|---|
| G1 — Phạm vi | Hồ sơ có đủ cơ sở, khóa, chương trình, đề cương, kỳ/lớp, chính sách và ma trận đã duyệt | Đạt trong phạm vi K24 đã nêu | Chờ xác nhận phạm vi; không lấy bản mới nhất để thay thế |
| G2 — Câu hỏi | Đúng 23 phiên bản trong danh mục; đủ quyền dùng, tài nguyên chấm, trạng thái và ràng buộc nhóm | Đạt theo đầu vào phản biện | Ghi câu/phiên bản và lý do bị loại, tuyển chọn lại |
| G3 — Ma trận | Đạt đồng thời 23 mục, 10 điểm, tỷ trọng CLO, hình thức, độ khó và thời lượng | Đạt theo các phép tính trên | Chỉ rõ ô/ràng buộc sai, không bù bằng tổng điểm |
| G4 — Phê duyệt | Người đúng thẩm quyền chốt cả đề, tài nguyên, căn cứ chấm và phạm vi dùng | Hồ sơ duyệt mẫu PD-MAU-01 chốt DE-MAU-01.v1 | Giữ trạng thái chờ duyệt, chưa phân phối |
| G5 — Phân phối | M01 có nội dung thực tế, ánh xạ câu/phương án, chỉ dẫn và phạm vi người nhận; tệp thí sinh không chứa đáp án/ghi chú ẩn | Đạt sau kiểm tra bản xuất; lưu bộ hồ sơ HS-MAU-01 | Giữ phát hành; sửa bản phân phối và nghiệm thu lại |
| G6 — Xác nhận giao | Lần thi liên kết đúng lần đăng ký đủ điều kiện và đúng M01 của DE-MAU-01.v1 | Sau giao: LT-MAU-001 → DK-MAU-001 → CSDL201-L01; bản giao là M01 | Không đánh dấu đã giao khi thiếu liên kết hoặc bằng chứng giao |

HS-MAU-01 là tên hồ sơ trong ca học tập. Bộ hồ sơ gồm yêu cầu DT-MAU-01, danh mục phiên bản câu, kết quả kiểm tra G1–G6, bản ma trận, đề/tài nguyên đã đóng băng, căn cứ chấm gốc, PD-MAU-01, bản xuất M01 cùng ánh xạ và bản ghi giao đề LT-MAU-001. Đầu ra BA ở đây là **danh mục và bộ quy tắc nghiệm thu đầy đủ**, không phải khẳng định đã có tệp đề thật chỉ vì đặt tên hồ sơ.

### Đầu ra 3: tiêu chí nghiệm thu và luồng đầu-cuối

| Mã | Given — dữ kiện | When — sự kiện | Then — kết quả cần quan sát |
|---|---|---|---|
| AC01 | Đúng phạm vi DT-MAU-01 và các câu đủ điều kiện | Chạy kiểm tra ma trận | Báo 23 mục, 10 điểm, CLO 2,0/3,5/4,5 và độ khó 6/10/4; các cổng học thuật đạt |
| AC02 | G1–G3 đạt, có PD-MAU-01 đúng thẩm quyền | Chốt đề | Tạo bản đóng băng DE-MAU-01.v1, không cho cập nhật theo phiên bản câu mới |
| AC03 | Bản M01 đã được nghiệm thu theo G5, DK-MAU-001 đủ điều kiện | Giao đề cho LT-MAU-001 | Ghi đúng M01, DE-MAU-01.v1, bằng chứng giao và giữ nguyên nội dung đã giao để chấm/phúc khảo |
| AC04 | Q410.v1 bị tạm ngừng sau đóng băng nhưng trước giao đề | Yêu cầu phát hành M01 | Giữ phát hành, ghi sự cố và phạm vi ảnh hưởng; không tự lấy phiên bản mới thay vào bản đóng băng |
| AC05 | Chỉ có phê duyệt phạm vi K24 | Yêu cầu dùng DE-MAU-01.v1 cho K25 | Chờ kiểm chứng tương thích và duyệt mở rộng phạm vi; cùng mã học phần không đủ căn cứ |

Luồng thành công đi từ yêu cầu → xác nhận phạm vi → lọc câu → kiểm tra ma trận → duyệt/đóng băng → nghiệm thu M01 → ghi bản giao cho từng lần thi → chấm và lưu căn cứ gốc. Với AC04, phòng khảo thí truy các bản chưa giao đang dùng Q410.v1, chuẩn bị phương án câu thay thế đã duyệt, kiểm lại toàn bộ ràng buộc, duyệt phiên bản đề mới và thu hồi bản cũ theo MS-DG-2026.2; chỉ mở lại phát hành khi các cổng đạt. Nếu chưa có câu thay thế hợp lệ thì tiếp tục chờ, không tự giảm câu tình huống.

**Ba điểm phân tích thiết kế:** (1) Chốt câu theo phiên bản giúp tái hiện đúng lịch sử, thay vì phụ thuộc ngân hàng hiện hành. (2) Tách các cổng học thuật, phê duyệt và phân phối giúp chỉ rõ “đạt ma trận” chưa đồng nghĩa “được giao đề”. (3) Gắn bản phân phối vào lần thi, không chỉ vào lớp, giúp phúc khảo đúng bài và không tạo lần thi giả cho người được công nhận tín chỉ. Thêm một mã phân phối không tự biến một đề học thuật thành hai đề độc lập đáp ứng ràng buộc nhóm câu của một yêu cầu khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| “Đề có 10 điểm nên đạt” dù CLO3 thiếu điểm | Chỉ kiểm tổng, làm lệch năng lực cần đánh giá | Đối chiếu từng ô MX-CSDL201.v1; CLO3 phải đủ 4,5 điểm và đúng hình thức, không lấy điểm CLO1 bù ngầm |
| Đếm Q410.v1 và Q411.v2 là hai lựa chọn độc lập | Bỏ qua cùng nhóm F410 nên hai đề lặp mẫu bị cấm | Tính khả thi theo nhóm tương tự sau lọc; báo thiếu một nhóm độc lập cho hai đề |
| Đề đã duyệt chỉ giữ mã Q080 và lấy nội dung mới nhất | Không chốt phiên bản, khiến đề cũ và căn cứ chấm đổi theo v3 | Lưu mã câu kèm phiên bản cùng nội dung/tài nguyên/chấm đóng băng; v3 chỉ dùng theo phạm vi duyệt mới |
| Chấm mọi mã đề theo đáp án A của mã 101 | Nhầm ký hiệu hiển thị với định danh phương án chuẩn, chấm sai mã 102 | Dùng ánh xạ riêng mã đề → vị trí câu → phiên bản câu → phương án chuẩn trước khi đối chiếu khóa |
| Câu có 2 điểm và hai nhãn CLO được cộng 2 điểm cho từng CLO | Đếm kép điểm bao phủ, báo cáo vượt điểm thật | Khai báo phân bổ điểm theo CLO với tổng không vượt 2; hoặc chọn một CLO chính như ma trận mẫu |
| Sửa khóa đáp án gốc sau một đơn phúc khảo rồi chạy lại mọi điểm | Bỏ qua thẩm quyền và phạm vi ảnh hưởng; mất căn cứ trước điều chỉnh | Lưu gốc, lập hồ sơ phản biện, quyết định/công thức chấm mới, rà toàn bộ lần thi liên quan và ghi điểm trước/sau |
| Dùng chung đề cho K24/K25 chỉ vì cùng mã CSDL201 | Không kiểm chương trình của khóa và quyết định chuyển tiếp; có thể đánh giá sai nội dung | Kiểm CNTT-K24.v2 và chương trình áp dụng cho K25, đề cương/chính sách và căn cứ tương thích; chờ duyệt nếu thiếu |

## Bài thực hành

Các bài độc lập, không ghép tập câu hoặc sự cố giữa các bài. Dùng bối cảnh MS và các phiên bản chương trình/chính sách đã nêu, trừ dữ kiện riêng được ghi rõ.

### Bài 1 — Kiểm tra một đề ứng viên

Một đề cho K24 có 8 trắc nghiệm CLO1, 8 trắc nghiệm và 1 tự luận ngắn CLO2, 4 trắc nghiệm, 1 tự luận ngắn và 1 tình huống CLO3. Điểm mỗi hình thức đúng MX-CSDL201.v1. Hai mươi câu trắc nghiệm có 5 câu dễ, 11 trung bình, 4 khó; các điều kiện ngoài độ khó đều đã đạt.

**Yêu cầu đầu ra:** Lập bảng số mục và điểm từng CLO, tính tổng; kết luận có được chuyển duyệt theo ma trận v1 không, nêu độ lệch và phương án sửa không đổi ma trận.

### Bài 2 — Kiểm chứng ánh xạ khi chấm

Câu Q150.v1 có phương án chuẩn K2 đúng, trị giá 0,25 điểm; chọn sai được 0, không có trừ điểm. Mã 101 đặt câu tại vị trí 7 với A→K2, B→K1, C→K4, D→K3. Mã 102 đặt tại vị trí 11 với A→K4, B→K3, C→K2, D→K1. LT-01 nhận 101 và chọn A; LT-02 nhận 102 và chọn A. Cả hai bản giao đã được lưu đầy đủ.

**Yêu cầu đầu ra:** Lập bảng lần thi, vị trí, phương án chuẩn đã chọn và điểm câu. Nêu đáp án hiển thị đúng của từng mã và ít nhất ba dữ liệu phải giữ để giải trình chấm. Không sử dụng nhãn A của mã này làm khóa chung cho mã kia.

### Bài 3 — Thiếu nhóm độc lập và nghi vấn khóa đáp án

Dùng nguyên ngữ cảnh MS, chương trình CNTT-K24.v2 và ma trận MX-CSDL201.v1 trong bài. Đợt thi cần hai đề A/B, không dùng lại cùng nhóm câu tương tự giữa hai đề.

Có các dữ kiện:

1. Sau khi lọc các điều kiện khác, mọi ô của ma trận đều đủ cho hai đề, trừ tình huống CLO3: chỉ có Q410.v1 và Q411.v2, cùng nhóm F410.
2. Chuyên viên đề xuất giảm mỗi đề từ một tình huống 2 điểm xuống không có tình huống, tăng thêm tám câu trắc nghiệm 0,25 điểm để vẫn đủ 10 điểm.
3. Ở một đợt thi độc lập đã kết thúc, câu Q080.v2 có trong hai mã đề 101/102 với thứ tự đáp án khác nhau. Khóa đáp án gốc vừa được nghi là sai; chưa có quyết định điều chỉnh.
4. Q080.v3 đã được soạn và duyệt cho các lần sử dụng tiếp theo.

Hãy trả lời:

- Hai đề A/B đã đủ điều kiện tạo chưa? Thiếu gì?
- Đề xuất ở mục 2 có thể được xem là giữ nguyên ma trận không?
- Q080.v3 có tự thay đổi đề và điểm của đợt thi đã kết thúc không?
- Cần những hồ sơ nào để xử lý sự cố chấm của đợt thi đó?

Không cộng dồn hai đợt thi hoặc giả định Q080 thuộc tập câu đang tạo cho A/B.

**Yêu cầu đầu ra:** Báo cáo bốn kết luận tương ứng bốn câu hỏi trên, kèm phép tính cho đề xuất đổi cơ cấu và danh mục hồ sơ xử lý sự cố chấm.

### Bài 4 — Thiết kế kiểm soát trước phát hành

Trong một đợt thi khác của MS cho K24, DE-CSDL201-FINAL.v1 đã đóng băng nhưng chưa phát bản nào. Câu Q205.v2 trong đề vừa được kết luận sai dữ kiện và bị tạm ngừng dùng mới lẫn phát đề chưa tổ chức. Q205.v3 mới ở trạng thái nháp, chưa có câu dự phòng đã duyệt. Các phần còn lại của đề đạt ma trận. Khoa đồng thời đề nghị dùng cùng đề cho K25 nhưng chưa cung cấp chương trình/đề cương của K25 hoặc căn cứ tương thích.

**Yêu cầu đầu ra:** Thiết kế bảng quyết định cho hai yêu cầu “phát đề hiện tại cho K24” và “mở rộng cho K25”; lập thứ tự xử lý từ giữ phát hành đến điều kiện được mở lại; viết hai tiêu chí Given–When–Then kiểm chứng hệ thống không tự thay câu nháp và không tự mở rộng phạm vi.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4 sau khi tự làm</summary>

### Bài 1

| Chuẩn | Số mục chấm chính | Phép tính điểm | Tổng điểm |
|---|---:|---|---:|
| CLO1 | 8 | 8 × 0,25 | 2,0 |
| CLO2 | 9 | 8 × 0,25 + 1,5 | 3,5 |
| CLO3 | 6 | 4 × 0,25 + 1,5 + 2 | 4,5 |
| **Tổng** | **23** | **5 + 3 + 2** | **10,0** |

Chưa đạt ma trận để chuyển duyệt: thiếu 1 câu dễ và thừa 1 câu trung bình so với 6/10/4. Cần thay một câu trung bình bằng câu dễ đủ điều kiện trong đúng ô nội dung/hình thức phù hợp, sau đó kiểm lại mọi ràng buộc. Nếu không có tổ hợp phù hợp thì báo không khả thi; không sửa nhãn độ khó chỉ để bảng đạt. Đúng tổng điểm và CLO không bù được sai chiều độ khó.

### Bài 2

| Lần thi | Mã đề / vị trí | Chọn hiển thị | Phương án chuẩn đã chọn | Điểm |
|---|---|---|---|---:|
| LT-01 | 101 / 7 | A | K2 | 0,25 |
| LT-02 | 102 / 11 | A | K4 | 0 |

Đáp án đúng hiển thị là A của 101 và C của 102 vì cả hai cùng ánh xạ về K2. Cần giữ ít nhất: đề/bản phân phối và ánh xạ thực tế; câu Q150.v1 cùng khóa gốc K2 và quy tắc điểm; lựa chọn đã nộp gắn với từng lần thi. Chỉ giữ chữ A sẽ không biết người học thật sự chọn phương án chuẩn nào.

### Bài 3

**1. Chưa đủ điều kiện.** Ô tình huống cần hai nhóm độc lập, trong khi chỉ có một nhóm F410. Hai mã câu khác nhau không khắc phục được ràng buộc tương tự. Cần bổ sung nhóm độc lập đủ điều kiện hoặc xử lý ngoại lệ có phê duyệt; không tự nới quy tắc.

**2. Không giữ nguyên ma trận.** Mỗi đề sẽ có 28 câu trắc nghiệm, 2 câu tự luận ngắn, 0 tình huống: 30 mục chấm chính thay vì 23. Điểm vẫn bằng 28 × 0,25 + 2 × 1,5 = 10, nhưng hình thức, số mục và yêu cầu đánh giá đã thay đổi. Ngay cả nếu tám câu mới đều gán CLO3 để giữ tỷ trọng 45%, việc đó vẫn không chứng minh tương đương với tình huống phân tích. Cần phê duyệt thay đổi học thuật và các điều kiện liên quan trước khi áp dụng.

**3. Không tự thay đổi.** Đợt thi cũ vẫn tham chiếu Q080.v2 và căn cứ chấm gốc. Việc duyệt v3 cho tương lai không phải quyết định điều chỉnh kết quả đã phát sinh.

**4. Hồ sơ tối thiểu** gồm đề đóng băng, ánh xạ 101/102, nội dung Q080.v2, bài làm và đáp án thực tế, khóa/tiêu chí chấm gốc, danh sách lần thi bị ảnh hưởng, kết luận phản biện, quyết định xử lý và công thức tính điểm được duyệt, phiên bản chấm mới, điểm trước/sau và lịch sử thông báo. Chưa có quyết định thì chưa được tự công bố điểm đã sửa.

### Bài 4

| Yêu cầu | Quyết định hiện tại | Điều kiện để xem xét lại |
|---|---|---|
| Phát DE-CSDL201-FINAL.v1 cho K24 | Giữ phát hành vì Q205.v2 bị tạm ngừng trong cả phạm vi đề chưa tổ chức | Có phương án thay thế đủ điều kiện, kiểm lại ma trận, duyệt bản đề thay thế và xác nhận thu hồi bản cũ |
| Mở rộng đề cho K25 | Chưa chấp nhận vì thiếu căn cứ tương thích, đồng thời đề hiện tại còn lỗi | Xác nhận chương trình/đề cương/chính sách của K25 và duyệt phạm vi phù hợp trên bộ đề hợp lệ |

Thứ tự xử lý: ghi sự cố và khóa phát bản bị ảnh hưởng; xác định mọi bản in/tệp đang tham chiếu Q205.v2; đưa v3 hoặc phương án khác qua phản biện/duyệt câu theo thẩm quyền; tuyển chọn và kiểm lại toàn bộ ma trận; duyệt, đóng băng bản đề thay thế; thu hồi bản cũ, tạo và nghiệm thu các bản phân phối; chỉ sau đó mở lại phát hành cho phạm vi đã duyệt. Nhãn “nháp” của v3 không đủ điều kiện thay thế, và bản đề mới không tự mở rộng sang K25.

- **AC-B4-1:** Given Q205.v2 bị tạm ngừng và Q205.v3 còn nháp, When yêu cầu thay tự động để phát đề, Then chặn phát hành và báo chưa có câu thay thế hợp lệ; bản đóng băng cũ không bị ghi đè.
- **AC-B4-2:** Given phê duyệt chỉ bao gồm K24 và hồ sơ K25 còn thiếu, When yêu cầu cấp bản phân phối cho lần thi của K25, Then giữ yêu cầu ở trạng thái chờ xác nhận phạm vi; không đánh dấu đã giao đề.

Hai cổng khác nhau phải được xử lý độc lập: sửa câu hỏi không chứng minh chương trình tương thích, còn phê duyệt phạm vi không làm câu sai thành hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã đề 101 và 102 có thể thuộc cùng một phiên bản đề học thuật nhưng vẫn cần ánh xạ riêng?
2. Mức nhận thức, độ khó dự kiến và độ khó quan sát khác nhau thế nào? Vì sao không dùng một nhãn “khó” thay tất cả?
3. Một câu được gắn hai CLO có làm điểm bao phủ tăng gấp đôi không? Cần quy tắc tổng hợp nào?
4. Ngân hàng có đủ số câu theo từng ô có bảo đảm luôn tạo được đề không? Hãy nêu một ràng buộc phối hợp có thể làm thất bại.
5. Người ở danh sách chờ đăng ký lớp và người được công nhận tín chỉ có được tự tạo lần thi để đủ dữ liệu không? Vì sao?
6. Nếu phúc khảo cho thấy lỗi khóa đáp án có thể ảnh hưởng cả đợt thi, vì sao không chỉ sửa kết quả người nộp đơn?

## Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. Hai mã có thể chỉ thay thứ tự câu/phương án, không đổi nội dung và điểm học thuật. Ánh xạ riêng nối biểu diễn thí sinh đã thấy với phiên bản câu và phương án chuẩn, nhờ đó chấm và phúc khảo đúng bản giao.
2. Mức nhận thức là thao tác cần thực hiện; độ khó dự kiến là nhận định trước thi; độ khó quan sát dựa trên kết quả của một nhóm cụ thể. Một câu khó vì mơ hồ không chứng minh đo năng lực phân tích, và tỷ lệ đúng của nhóm này không đại diện mặc định cho nhóm khác.
3. Không. Dùng một CLO chính như ví dụ hoặc phân bổ phần điểm cho từng CLO sao cho tổng không vượt điểm câu; nếu cộng toàn bộ cho cả hai sẽ báo cáo bao phủ lớn hơn điểm thực có.
4. Không bảo đảm. Hai ô có thể cùng cần các câu thuộc nhóm loại trừ nhau hoặc phải đi cùng dữ kiện chung không phù hợp tổ hợp còn lại. Cần kiểm tính khả thi của toàn bộ tổ hợp, không chỉ đếm từng ô riêng lẻ.
5. Không. Danh sách chờ chưa xác lập quyền dự thi theo lần đăng ký hợp lệ; công nhận tín chỉ cần quyết định học vụ chứ không phải một kỳ thi nội bộ giả. Chỉ tạo lần thi khi có hoạt động đánh giá thực và căn cứ chính sách tương ứng.
6. Khóa sai có thể ảnh hưởng nhiều bản phân phối và người không nộp đơn. Phải xác định toàn bộ phạm vi, giữ căn cứ gốc và xử lý theo quyết định/công thức được duyệt để chấm nhất quán, không biến phúc khảo thành quyền lợi chỉ dành cho người phát hiện lỗi.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ nêu rõ cơ sở, khóa, chương trình, đề cương, lớp/kỳ và phiên bản chính sách áp dụng; không dùng bản mới nhất thay ngầm lịch sử.
- [ ] Ma trận được duyệt nêu đủ số mục, điểm, CLO, hình thức, mức nhận thức, độ khó và các ràng buộc bắt buộc.
- [ ] Mỗi câu được chọn có mã và phiên bản đủ điều kiện sử dụng trong phạm vi đợt thi; không đếm các phiên bản lịch sử như câu độc lập.
- [ ] Kiểm tính khả thi cả nhóm tương tự, loại trừ, dữ kiện chung và lịch sử tiếp xúc theo chính sách; báo được ô/ràng buộc gây thiếu.
- [ ] Tổng số mục, tổng điểm và từng chiều của ma trận khớp; không đếm kép điểm câu vào nhiều CLO.
- [ ] Đề, tài nguyên, chỉ dẫn, khóa đáp án và tiêu chí chấm được chốt cùng phê duyệt đúng thẩm quyền.
- [ ] Mỗi bản phân phối lưu nội dung và ánh xạ câu/phương án thực tế; bản gửi thí sinh không còn đáp án hoặc ghi chú phản biện ẩn.
- [ ] Mỗi lần thi truy được đúng bản phân phối và lần đăng ký đủ điều kiện; không coi danh sách chờ là danh sách dự thi.
- [ ] Có ca chặn phát hành khi câu bị tạm ngừng trước thi và ca không tự lấy phiên bản câu mới thay bản đóng băng.
- [ ] Hồ sơ điều chỉnh sau thi/phúc khảo giữ căn cứ gốc, phạm vi lần thi bị ảnh hưởng, quyết định, công thức chấm và điểm trước/sau.
- [ ] Quyền xem/xuất ngân hàng, duyệt đề và điều chỉnh chấm được tách theo chính sách; nhật ký ghi hành vi có ý nghĩa và hồ sơ theo chế độ lưu giữ đã duyệt.
- [ ] Học lại được đối chiếu chương trình áp dụng cho lần đăng ký mới; công nhận tín chỉ dùng hồ sơ quyết định, không dựng lần thi giả.

## Điểm ghi nhớ

- Ngân hàng phải quản lý đúng phiên bản câu, không chỉ danh sách mã câu.
- Ma trận kiểm soát cả nội dung và cấu trúc đánh giá; đủ số câu hoặc đủ 10 điểm chưa đủ.
- Số câu có sẵn không đồng nghĩa số lựa chọn độc lập đủ dùng.
- Phiên bản đề học thuật, mã đề phân phối và lần thi cá nhân là ba đối tượng khác nhau.
- Đề, đáp án và tiêu chí chấm đã dùng phải được giữ nguyên làm căn cứ lịch sử.
- Học lại, phúc khảo và công nhận tín chỉ cần liên kết đúng hồ sơ học vụ, chương trình của khóa và phiên bản chính sách cụ thể.

## Tài liệu tham khảo

- [1EdTech — QTI Specification Documents](https://www.1edtech.org/standards/qti/index): Tra cứu bộ đặc tả Question & Test Interoperability về trao đổi câu hỏi, đề và dữ liệu kết quả giữa các công cụ. Đây là chuẩn trao đổi, không thay thế ma trận hay thẩm quyền duyệt của cơ sở.
- [AERA, APA và NCME — Standards for Educational and Psychological Testing, bản 2014](https://www.aera.net/publications/books/standards-for-educational-psychological-testing-2014-edition): Tra cứu tài liệu chuẩn về phát triển và sử dụng phép đánh giá giáo dục, làm căn cứ đọc sâu về chất lượng đề và lập luận sử dụng kết quả. Không coi đây là quy chế học vụ Việt Nam.
- [MoodleDocs — Question banks, tài liệu phiên bản 5.1](https://docs.moodle.org/501/en/Question_banks): Đối chiếu một cách triển khai ngân hàng và lựa chọn phiên bản câu cố định thay vì “Always latest”. Cơ chế sản phẩm là ví dụ tham khảo, không tự chứng minh quy trình phê duyệt của MS đã được đáp ứng.
