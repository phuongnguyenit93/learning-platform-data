# Điểm số, điểm chữ và các ký hiệu chưa có kết quả

> **Trọng tâm bài học:** Phân biệt giá trị điểm, phân loại điểm chữ và trạng thái chưa thể kết luận để không biến dữ liệu thiếu thành điểm 0 hoặc kết quả trượt. **Nguyên tắc cốt lõi:** Mỗi kết quả phải truy được đúng lần đăng ký, lần thi được chọn, chương trình áp dụng cho khóa và phiên bản chính sách của cơ sở đào tạo trước khi dùng cho GPA hay điều kiện học vụ.

## Mục tiêu học tập

- Phân biệt điểm thành phần, điểm tổng kết, điểm chữ, điểm quy đổi và ký hiệu chưa có kết quả trên một hồ sơ học tập.
- Tính tổng kết và phân loại điểm theo đúng thứ tự làm tròn, ngưỡng bắt buộc của MH-GRADE-2025.2.
- Thiết kế các trạng thái NR, I, hoàn tất và công bố mà không làm mất căn cứ hoặc lịch sử kết quả.
- Kiểm chứng tác động của F, I, P và kết quả công nhận đến mẫu số GPA, tín chỉ tích lũy và điều kiện tiên quyết của CT-CNTT-2025.1.
- Xác định đầu ra và ngoại lệ cần nghiệm thu khi hoàn tất thi bổ sung, học lại hoặc điều chỉnh sau phúc khảo.

## 1. Mục tiêu và phạm vi

Trong quản lý đào tạo, một ô chưa có điểm không có cùng ý nghĩa với điểm 0. Tương tự, một ký tự như `I` không mặc nhiên là trượt, còn một kết quả “Đạt” không nhất thiết có điểm quy đổi để tính trung bình. Nếu trộn những ý nghĩa này, hệ thống có thể chặn nhầm đăng ký học phần, tính sai học bổng, yêu cầu học lại không đúng hoặc xét tốt nghiệp khi kết quả vẫn chưa hoàn tất.

Bài học tập trung vào cách phân tích và diễn giải ba nhóm thông tin:

- **Điểm số**: kết quả định lượng của thành phần đánh giá, lần thi hoặc toàn học phần.
- **Điểm chữ**: kết quả phân loại theo thang và quy tắc chuyển đổi của cơ sở đào tạo.
- **Ký hiệu chưa có kết quả**: thông tin về trạng thái học vụ chưa được kết luận, không phải một giá trị số thay thế.

Sau bài học, người học có thể xác định một kết quả thuộc lần đăng ký nào, đọc đúng một bảng điểm có cả kết quả chính thức và tạm thời, mô tả cách chuyển đổi điểm, cũng như nêu ảnh hưởng của từng loại kết quả đến tín chỉ, điểm trung bình và điều kiện học vụ.

> Các thang điểm, mã ký hiệu và thời hạn trong bài đều là **quy ước giả định phục vụ học tập**, không đại diện cho quy định chung của mọi trường. Khi áp dụng thực tế, phải thay bằng văn bản của đúng cơ sở đào tạo, chương trình áp dụng cho khóa và phiên bản chính sách có hiệu lực.

## 2. Trước hết phải biết kết quả đang thuộc đối tượng nào

### 2.1. Không đồng nhất học phần, lớp học phần và lần đăng ký

| Đối tượng | Ý nghĩa trong quản lý điểm | Ví dụ giả định |
|---|---|---|
| Học phần | Đơn vị kiến thức có mã, số tín chỉ và yêu cầu học tập; có thể có phiên bản đề cương | CSDL201, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy cụ thể trong một kỳ học | CSDL201-01 mở ở HK1 năm học 2025–2026 |
| Kỳ học | Ngữ cảnh tổ chức giảng dạy, công bố kết quả và tổng hợp học vụ | HK1 năm học 2025–2026 |
| Lần đăng ký | Lần một người học ghi danh học phần, gắn với lớp và kỳ cụ thể | ĐK-101 của sinh viên SV001 tại CSDL201-01 |
| Lần thi | Một lần tham gia hoặc được ghi nhận trong một đợt thi của lần đăng ký | Thi-101-1; thi bổ sung Thi-101-2 nếu được phép |
| Phiên bản kết quả | Một kết luận được lưu hoặc thay thế sau duyệt, sửa sai hay phúc khảo | KQ-101-v1 và KQ-101-v2 |

Một lần đăng ký có thể phát sinh nhiều lần thi nếu quy định cho phép. Thi bổ sung không tự động tạo một lần đăng ký mới. Ngược lại, học lại ở kỳ sau thường phải được nhận diện như một lần đăng ký khác, không phải sửa ngày của lần đăng ký cũ.

Phúc khảo là quá trình xem xét lại kết quả của lần đánh giá đã có; bản thân việc nộp đơn không tạo một lần thi mới. Công nhận tín chỉ là quyết định học vụ dựa trên kết quả đã học và quy tắc tương đương; không được giả lập thành một lần thi để có chỗ nhập điểm.

### 2.2. Điểm học phần không phải điểm của bất kỳ lần thi nào

Giả sử CSDL201 gồm điểm quá trình và điểm thi kết thúc học phần. Điểm thi kết thúc chỉ là một đầu vào. Điểm tổng kết còn phụ thuộc trọng số, điều kiện được dự thi, yêu cầu tối thiểu của từng thành phần và cách xử lý tình huống đặc biệt.

Khi một sinh viên có hai lần thi, phải xác định:

- Lần nào hợp lệ và đã có kết luận?
- Lần nào được dùng để tính kết quả cho lần đăng ký?
- Lần thi sau có thay thế hoàn toàn, chỉ bổ sung phần thiếu hay chịu mức trần?
- Việc lựa chọn kết quả có làm thay đổi điểm chữ và số tín chỉ đạt không?

Không mặc định lấy điểm cao nhất, điểm mới nhất hoặc trung bình các lần thi. Đó là quyết định của chính sách, không phải đặc tính tự nhiên của điểm số.

## 3. Năm lớp ý nghĩa cần tách biệt

| Lớp thông tin | Câu hỏi cần trả lời | Giá trị minh họa |
|---|---|---|
| Điểm thành phần | Người học được bao nhiêu ở từng hoạt động đánh giá? | Quá trình 7,00; thi 8,00 |
| Điểm tổng kết | Kết quả số của học phần sau công thức và làm tròn là bao nhiêu? | 7,6 trên thang 10 |
| Điểm chữ và điểm quy đổi | Theo thang áp dụng, kết quả thuộc mức nào và quy đổi ra bao nhiêu? | B; 3,0 trên thang 4 |
| Trạng thái kết quả | Đã đủ cơ sở kết luận hay còn chờ xử lý? | Hoàn tất; thiếu điểm; hoãn có duyệt |
| Trạng thái công bố | Người có thẩm quyền đã duyệt và cho phép sử dụng kết quả chưa? | Nháp; đã duyệt; đã công bố; đã điều chỉnh |

Các lớp này liên quan nhưng không thể thay thế nhau.

Ví dụ, giảng viên có thể nhập đủ điểm và tính được B nhưng bảng điểm vẫn đang nháp. B đó chưa phải kết quả chính thức để xét tốt nghiệp. Ngược lại, một thông báo `I` đã được công bố chính thức vẫn có nghĩa là **chính thức xác nhận đang chưa hoàn tất**, không có nghĩa học phần đã có kết luận đạt hoặc trượt.

Khi đang phúc khảo, cần thêm trạng thái hồ sơ phúc khảo. Không tự xóa điểm đã công bố chỉ vì có một đơn phúc khảo đang mở. Việc kết quả hiện tại tiếp tục có hiệu lực hay bị tạm dừng sử dụng phải theo quyết định có thẩm quyền.

## 4. Bộ quy tắc minh họa có phạm vi rõ ràng

Các ví dụ tiếp theo sử dụng một cơ sở đào tạo giả định:

| Thuộc tính | Quy ước học tập |
|---|---|
| Cơ sở đào tạo | Trường Minh Học, mã MH |
| Chương trình | Công nghệ thông tin, phiên bản CT-CNTT-2025.1 |
| Khóa áp dụng | K2025 |
| Chính sách đánh giá | MH-GRADE-2025.2 |
| Phạm vi hiệu lực trong ví dụ | Các lần đăng ký từ HK1 năm học 2025–2026 của K2025 thuộc chương trình trên |
| Công thức của CSDL201 | 40% quá trình + 60% thi kết thúc |
| Điểm đầu vào | Từ 0 đến 10, tối đa hai chữ số thập phân |
| Làm tròn tổng kết | Tính trên đầu vào đã chốt, làm tròn một lần đến một chữ số thập phân; trường hợp đúng giữa hai mức thì làm tròn lên |
| Thứ tự phân loại | Dùng tổng kết đã làm tròn, sau đó áp dụng điều kiện bắt buộc của học phần |
| Điều kiện riêng CSDL201 | Điểm thi kết thúc được chọn phải từ 3,00 trở lên; thấp hơn thì kết luận F dù tổng kết số đủ ngưỡng D |
| Công bố | Chỉ kết quả đã duyệt và công bố mới được dùng làm kết quả chính thức trong ví dụ |

### 4.1. Thang điểm chữ của ví dụ

| Tổng kết đã làm tròn trên thang 10 | Điểm chữ thông thường | Điểm quy đổi | Kết luận thông thường |
|---|---|---:|---|
| Từ 8,5 đến 10,0 | A | 4,0 | Đạt |
| Từ 7,0 đến dưới 8,5 | B | 3,0 | Đạt |
| Từ 5,5 đến dưới 7,0 | C | 2,0 | Đạt |
| Từ 4,0 đến dưới 5,5 | D | 1,0 | Đạt |
| Từ 0,0 đến dưới 4,0 | F | 0,0 | Không đạt |

Bảng trên chỉ dùng cho học phần chấm điểm theo thang chữ này và có đủ dữ liệu để kết luận. Điều kiện bắt buộc của học phần có thể làm kết luận cuối cùng khác mức suy ra từ khoảng điểm; ví dụ thi dưới 3,00 tại CSDL201.

Để tránh mâu thuẫn khi triển khai, cần xác nhận riêng:

1. Quy tắc số học, làm tròn và thứ tự áp dụng.
2. Các điều kiện có thể chặn đạt dù tổng kết đủ cao.
3. Những loại học phần dùng thang khác, chẳng hạn Đạt/Không đạt.
4. Mối liên hệ giữa điểm chữ, tín chỉ tích lũy và điểm trung bình.

Chương trình mới của K2026 có thể dùng thang khác. Không áp thang mới cho K2025 chỉ vì hệ thống đã bước sang năm mới. Một quyết định chuyển tiếp có thể thay đổi phạm vi áp dụng, nhưng phải lưu rõ quyết định đó.

### 4.2. Ví dụ chuyển đổi có thể kiểm tra lại

| Tình huống | Phép tính hoặc đầu vào | Kết quả theo MH-GRADE-2025.2 |
|---|---|---|
| Đủ điểm và đủ điều kiện | Quá trình 7,00; thi 8,00 → 7,00 × 0,4 + 8,00 × 0,6 = 7,60 | Tổng kết 7,6; B; 3,0; đạt |
| Sát ranh A/B | Quá trình 8,40; thi 8,50 → tổng chưa làm tròn 8,46 | Tổng kết 8,5; A; 4,0 |
| Chưa chạm ranh sau làm tròn | Quá trình 8,40; thi 8,45 → tổng chưa làm tròn 8,43 | Tổng kết 8,4; B; 3,0 |
| Tổng đủ D nhưng không qua điều kiện thi | Quá trình 9,00; thi 2,50 → tổng chưa làm tròn 5,10 | Tổng kết 5,1; F; 0,0; lý do: điểm thi dưới 3,00 |
| Chưa có điểm thi | Quá trình 7,00; thi chưa có | Chưa tính tổng kết; chưa gán điểm chữ |

Ở dòng thứ tư, không sửa điểm thi thành 0 hay sửa tổng kết 5,1 thành 0 để “khớp” với F. Phải giữ số liệu và lý do áp quy tắc. Người đọc bảng điểm cần hiểu tại sao cùng tổng kết 5,1 mà một kết quả có thể đạt D, kết quả khác lại là F theo điều kiện riêng.

Ranh làm tròn cũng cần được kiểm thử riêng: nếu tổng chưa làm tròn bằng đúng 8,45 thì theo quy ước của ví dụ, tổng kết là 8,5. Một cơ sở dùng quy tắc khác có thể phân loại khác; không được coi ví dụ này là chuẩn chung.

## 5. Ký hiệu chưa có kết quả là trạng thái nghiệp vụ

### 5.1. Một bộ mã minh họa, không phải từ điển dùng chung

Trong MH-GRADE-2025.2, trường giả định sử dụng:

| Mã | Ý nghĩa được quy định trong ví dụ | Có điểm tổng kết chính thức? | Có kết luận đạt/trượt? |
|---|---|---|---|
| NR | Chưa nộp hoặc chưa xác nhận đủ dữ liệu điểm | Không | Chưa |
| I | Chưa hoàn tất do lý do đã được phê duyệt; có hạn hoàn tất riêng | Không | Chưa |
| P | Đạt đối với học phần chỉ đánh giá Đạt/Không đạt | Không có điểm số bắt buộc | Đạt |
| NP | Không đạt đối với học phần chỉ đánh giá Đạt/Không đạt | Không có điểm số bắt buộc | Không đạt |
| W | Đã rút học phần theo quyết định hợp lệ | Không | Không kết luận kết quả học tập của lần đăng ký đó |

`NR` và `I` là ký hiệu chưa có kết quả cuối cùng trong bộ mã này. `P` và `NP` đã có kết luận; `W` là kết thúc bằng quyết định rút, không phải đang đợi một điểm thi.

Trong bảng điểm thực tế có thể xuất hiện các chữ cái khác hoặc cùng chữ cái nhưng ý nghĩa khác. Không suy luận rằng `I`, `X`, `M`, `R` hay một dấu gạch luôn mang cùng ý nghĩa ở mọi trường. Khi nhập dữ liệu từ nơi khác, cần đối chiếu mã theo **cơ sở phát hành, loại bảng điểm, kỳ và phiên bản quy định**.

Quyết định công nhận tín chỉ nên có mã và hồ sơ riêng. Nếu một trường trình bày kết quả công nhận bằng một ký hiệu trên bảng điểm, vẫn phải phân biệt nguồn gốc công nhận với kết quả tự học tại trường.

### 5.2. Điểm 0 khác dữ liệu chưa có

| Biểu diễn | Điều có thể khẳng định | Điều không được tự suy ra |
|---|---|---|
| Điểm 0 đã được xác nhận | Có một giá trị đánh giá thực sự bằng 0 | Không biết nguyên nhân chỉ từ số 0 |
| Giá trị rỗng | Trường dữ liệu chưa có giá trị | Không biết là thiếu nhập, được hoãn hay không áp dụng |
| NR | Hồ sơ kết quả đang thiếu dữ liệu theo bộ mã ví dụ | Không được xem là F |
| I có quyết định | Nghĩa vụ đánh giá chưa hoàn tất, đã có cơ sở cho phép chờ | Không được xem là đã đạt |
| “Không áp dụng” | Thành phần không thuộc cách đánh giá của đối tượng này | Không phải điểm 0 và không phải lỗi chưa nhập |

Một ô rỗng không đủ để vận hành nghiệp vụ. Ví dụ, “chưa nhập điểm vì giảng viên đang chấm” và “được hoãn thi vì lý do đã duyệt” đều thiếu điểm thi, nhưng người chịu trách nhiệm và hành động tiếp theo hoàn toàn khác nhau.

Đối với mỗi trường hợp chưa có kết quả, cần biết ít nhất:

- Thiếu nội dung nào: bài thực hành, điểm thi hay xác nhận kết quả?
- Nguyên nhân và chứng cứ thuộc hồ sơ nào?
- Ai phải xử lý, ai được quyền chấp thuận?
- Có hạn hoàn tất hay lịch xử lý nào không?
- Khi quá hạn, phải ra quyết định gì và có quyền khiếu nại nào?
- Trong thời gian chờ, kết quả được dùng đến đâu cho đăng ký học phần và xét học vụ?

Không có thời hạn trong dữ liệu thì phải xem là thông tin cần làm rõ, không tự đặt một hạn chung cho mọi hồ sơ.

### 5.3. Vắng thi chưa phải một điểm chữ

Thông tin vắng thi thuộc lần thi. Kết luận học phần chỉ được xác định sau khi xử lý theo quy định:

- Nếu vắng có lý do được duyệt, hồ sơ có thể chuyển I và chờ lần thi bổ sung.
- Nếu vắng không được chấp thuận, quy định có thể yêu cầu cho điểm 0 ở thành phần thi, kết luận không đạt hoặc cách xử lý khác.
- Nếu chưa có quyết định về lý do vắng, không được tự chọn nhánh thuận lợi hoặc bất lợi cho sinh viên.

Trong ví dụ MH, quyết định vắng không được chấp thuận sẽ ghi nhận điểm thi 0,00; học phần CSDL201 khi đó không đạt điều kiện điểm thi tối thiểu và có kết luận F. Đây là quy tắc của ví dụ, không phải kết luận tự động từ chữ “vắng”.

## 6. Vòng đời từ thiếu điểm đến kết quả chính thức

Một luồng xử lý minh họa:

```mermaid
flowchart TD
    A["Lần đăng ký hợp lệ"] --> B["Ghi nhận thành phần và từng lần thi"]
    B --> C{"Đủ dữ liệu và căn cứ kết luận?"}
    C -->|"Thiếu dữ liệu hành chính"| D["NR: phân công bổ sung và xác nhận"]
    D --> B
    C -->|"Chưa hoàn tất có duyệt"| E["I: theo dõi quyết định và hạn hoàn tất"]
    E --> F{"Đã hoàn tất hợp lệ?"}
    F -->|"Có"| B
    F -->|"Quá hạn"| G["Người có thẩm quyền ra kết luận hoặc gia hạn"]
    G --> B
    C -->|"Đủ"| H["Chọn lần thi, tính tổng và phân loại có lý do"]
    H --> J["Duyệt kết quả"]
    J --> K["Công bố phiên bản kết quả"]
    K --> L{"Có điều chỉnh được duyệt?"}
    L -->|"Có"| M["Công bố bản thay thế và giữ lịch sử"]
    L -->|"Không"| N["Sử dụng bản hiện hành theo phạm vi"]
    M --> N
```

Luồng này không thay thế quy trình của từng trường. Chẳng hạn, hồ sơ rút học phần hợp lệ có thể kết thúc bằng W thay vì đi tiếp sang tính điểm.

### 6.1. Ví dụ hoàn chỉnh: từ I đến kết quả B được công bố

SV001 có lần đăng ký ĐK-101 của CSDL201 ở HK1 năm học 2025–2026, thuộc CT-CNTT-2025.1. Điểm quá trình là 7,00. Sinh viên vắng lần thi đầu, được duyệt hoãn; quyết định QĐ-17 cho hoàn tất trước ngày 15/03/2026.

| Thời điểm nghiệp vụ | Dữ liệu và kết luận đúng |
|---|---|
| Sau khi duyệt hoãn | Thi-101-1 ghi nhận vắng có duyệt; ĐK-101 mang I; tổng kết và điểm chữ chưa có |
| Khi có lịch bổ sung | Tạo Thi-101-2 thuộc ĐK-101; không tạo một lần đăng ký học lại |
| Khi Thi-101-2 có điểm 8,00 và được chọn hợp lệ | Tính tổng 7,6, đề xuất B; chuyển sang duyệt và công bố |
| Sau công bố | ĐK-101 hoàn tất với B; lưu được lịch sử I và quyết định QĐ-17 |
| Nếu quá hạn mà chưa hoàn tất | Đưa vào danh sách xử lý theo MH-GRADE-2025.2; không tự xóa hồ sơ hoặc biến I thành F mà thiếu căn cứ |

Trong mô hình minh họa, quá hạn I phải được người có thẩm quyền xem xét và ban hành kết luận hoặc gia hạn theo quy định. Không có một phép toán chuyển I sang F chỉ vì ngày hiện tại lớn hơn hạn lưu trong hồ sơ.

**Đầu vào bổ sung để hoàn tất ca:** ĐK-101 thuộc lớp CSDL201-01, 3 tín chỉ; MH-GRADE-2025.2 cho phép dùng Thi-101-2 để hoàn tất phần thi được hoãn trong chính ĐK-101 theo QĐ-17. Ngày 10/03/2026, điểm 8,00 của Thi-101-2 được xác nhận hợp lệ; người có thẩm quyền duyệt và công bố kết quả. Không có phúc khảo, học lại hay kết quả tương đương khác trong ca này.

**Sản phẩm đầu ra nghiệp vụ sau công bố:**

| Trường/nhóm thông tin | Giá trị đã chốt cho SV001 |
|---|---|
| Căn cứ áp dụng | MH; K2025; CT-CNTT-2025.1; MH-GRADE-2025.2; HK1 năm học 2025–2026 |
| Đối tượng | CSDL201; CSDL201-01; ĐK-101; lần thi được chọn Thi-101-2 |
| Đầu vào đánh giá | Quá trình 7,00; Thi-101-1 vắng có duyệt; Thi-101-2 đạt 8,00 |
| Tính toán và điều kiện | 7,00 × 0,4 + 8,00 × 0,6 = 7,60; làm tròn 7,6; thi 8,00 ≥ 3,00 |
| Kết luận hiện hành | Hoàn tất; B; điểm quy đổi 3,0; đạt; đã duyệt và công bố ngày 10/03/2026 |
| Hiệu lực và lịch sử | KQ-101-v2 thay bản ghi I là KQ-101-v1; giữ QĐ-17, hạn hoàn tất, người xác nhận và người duyệt theo hồ sơ |
| Ảnh hưởng trong phạm vi ca | 3 tín chỉ đạt; 3 tín chỉ thuộc GPA; đóng góp tử số GPA là 9,0; đáp ứng yêu cầu điểm tối thiểu C của CSDL301 |

Sản phẩm trên là hồ sơ cần nghiệm thu, không phải chỉ một ô B. Việc đủ tiên quyết của CSDL301 chưa đồng nghĩa có đăng ký thành công: trùng lịch, suất cuối và danh sách chờ vẫn do luồng đăng ký kiểm tra, không do luồng điểm cấp chỗ.

| Mã tiêu chí | Given – When – Then để nghiệm thu đầu-cuối |
|---|---|
| AC-01 | **Given** ĐK-101 có I theo QĐ-17 và chưa có điểm bổ sung, **When** tổng hợp kết quả, **Then** không sinh tổng kết, F hoặc tín chỉ GPA từ điểm thi rỗng. |
| AC-02 | **Given** Thi-101-2 hợp lệ, điểm 8,00 và quá trình 7,00 đã chốt, **When** tính theo MH-GRADE-2025.2, **Then** tạo đề xuất 7,6/B/3,0, chưa sử dụng như kết quả chính thức trước công bố. |
| AC-03 | **Given** đề xuất được người có thẩm quyền duyệt, **When** công bố KQ-101-v2, **Then** bản hiện hành hoàn tất với B, lịch sử I và QĐ-17 vẫn tra cứu được. |
| AC-04 | **Given** I quá hạn mà chưa có lần thi hợp lệ, **When** chạy rà soát hạn, **Then** tạo việc xử lý cho học vụ, không tự tạo F hoặc xóa ĐK-101. |

Ba lựa chọn thiết kế cần giải thích:

1. **Giữ cùng ĐK-101, tách Thi-101-1 và Thi-101-2:** sinh viên chỉ hoàn tất nghĩa vụ còn thiếu, không học lại; tách đúng đối tượng tránh tăng sai số lần đăng ký.
2. **Tách kết luận khỏi công bố:** tính được B chưa đủ để mở quyền xét học vụ; cổng duyệt ngăn dùng kết quả nháp và vẫn cho phép công bố chính thức trạng thái I khi cần.
3. **Giữ cả căn cứ và phiên bản:** bản I giải thích vì sao trước ngày hoàn tất sinh viên chưa có tín chỉ, còn bản B giải thích quyền lợi hiện hành; báo cáo quá khứ không bị thay nghĩa khi đọc lại.

### 6.2. Kết quả có thể thay đổi nhưng lịch sử không được biến mất

Giả sử kết quả đã công bố là B, sau phúc khảo được duyệt trở thành A:

- Giữ bản B cùng thời điểm công bố và cơ sở tính.
- Ghi bản A là phiên bản thay thế, có căn cứ điều chỉnh, người duyệt và thời điểm hiệu lực.
- Xác định các kết quả tổng hợp đã dùng bản B cần được tính lại hay xem xét.
- Cho phép phân biệt “bảng điểm hiện hành” với “bảng điểm tại thời điểm xét học vụ trước đó”.

Một bản điều chỉnh có thể kéo theo thay đổi GPA, tín chỉ, điều kiện tiên quyết hoặc quyết định xét tốt nghiệp. Nhưng việc có kết quả mới không tự động cho phép sửa mọi quyết định lịch sử; phải xem thẩm quyền và quy tắc xử lý của từng quyết định.

## 7. Tín chỉ, điểm trung bình và điều kiện học vụ không phải một đại lượng

### 7.1. Các câu hỏi độc lập

Đối với một kết quả, cần trả lời riêng:

1. Lần đăng ký đã có kết luận chính thức chưa?
2. Học phần đã đạt chưa?
3. Có bao nhiêu tín chỉ được tính vào tích lũy của chương trình này?
4. Kết quả có thuộc phạm vi tính điểm trung bình đang xét không?
5. Nếu có, dùng số tín chỉ và điểm quy đổi nào?
6. Có đáp ứng yêu cầu riêng như đạt tối thiểu C ở học phần tiên quyết không?

Theo MH-GRADE-2025.2:

- A, B, C, D: đạt và tính vào GPA theo điểm quy đổi, nếu thuộc phạm vi tổng hợp.
- F: không đạt nhưng vẫn nằm trong mẫu số GPA của lần đăng ký được chọn tính.
- NR và I: chưa đưa vào tử số lẫn mẫu số GPA; không tạo tín chỉ tích lũy.
- P: đạt và có thể tạo tín chỉ tích lũy theo chương trình; không tính GPA.
- NP: không đạt, không tạo tín chỉ tích lũy; không tính GPA do học phần thuộc thang Đạt/Không đạt.
- W hợp lệ: không tính GPA và không tích lũy tín chỉ từ lần đăng ký đã rút.

Đây là lựa chọn của bộ chính sách minh họa. Một cơ sở có thể có cách xử lý khác đối với rút muộn, học lại hoặc học phần Đạt/Không đạt.

### 7.2. Ví dụ tính GPA không biến kết quả chờ thành 0

Giả sử cả năm kết quả sau đều thuộc cùng phạm vi tổng hợp, chưa có học lại hoặc thay thế kết quả:

| Học phần | Tín chỉ | Kết quả hiện hành | Điểm quy đổi | Tín chỉ đưa vào mẫu số GPA | Tín chỉ đạt |
|---|---:|---|---:|---:|---:|
| CSDL201 | 3 | A | 4,0 | 3 | 3 |
| OOP201 | 2 | B | 3,0 | 2 | 2 |
| NET201 | 3 | F | 0,0 | 3 | 0 |
| STAT201 | 2 | I | Không có | 0 | 0 |
| SKILL101 | 3 | P | Không áp dụng | 0 | 3 |
| **Tổng** | **13** | | | **8** | **8** |

```text
Tổng điểm có trọng số = 3 × 4,0 + 2 × 3,0 + 3 × 0,0 = 18
Tổng tín chỉ thuộc GPA = 3 + 2 + 3 = 8
GPA = 18 / 8 = 2,25
```

Có 13 tín chỉ đăng ký trong bảng, 8 tín chỉ đạt, 2 tín chỉ đang chờ và 3 tín chỉ không đạt. Không dùng 13 làm mẫu số GPA. Nếu coi I hoặc P là 0, GPA bị giảm sai. Nếu loại cả F khỏi mẫu số, GPA lại tăng sai.

Khi không có kết quả nào thuộc phạm vi tính GPA, mẫu số bằng 0. Kết quả hiển thị phải là “chưa có GPA” hoặc biểu diễn được quy định, không thực hiện phép chia cho 0 và không gán GPA bằng 0 như thể sinh viên đã có kết quả kém.

Tín chỉ đạt ở bảng ví dụ chỉ được tính một lần trong trường hợp chưa có trùng lặp. Với học lại hoặc công nhận tương đương, phải tiếp tục kiểm tra quy tắc không tích lũy trùng vào chương trình.

### 7.3. Điều kiện tiên quyết phải đọc từ chương trình áp dụng

CT-CNTT-2025.1 của K2025 quy định học phần CSDL301 yêu cầu CSDL201 đạt **ít nhất C**.

- CSDL201 đạt D: đã đạt học phần nhưng chưa đủ điều kiện tiên quyết này.
- CSDL201 đang I: chưa có bằng chứng đáp ứng; không được xử lý như F hoặc như đã đạt.
- CSDL201 được công nhận tín chỉ: phải kiểm tra quyết định công nhận có đáp ứng đúng điều kiện của CSDL301 hay không; không tự gán C.
- CSDL201 có B đã công bố nhưng đang phúc khảo: dùng kết quả nào tùy quy định hiệu lực; không mặc định mọi đơn phúc khảo đều chặn đăng ký.

Nếu trường cho phép đăng ký có điều kiện khi đang chờ kết quả, cần có quyết định riêng, hạn kiểm tra lại và cách xử lý nếu điều kiện không được đáp ứng. Việc đủ điểm chỉ là một cổng đăng ký. Nó không tự giải quyết trùng lịch, vượt số tín chỉ, hết chỗ hoặc thứ tự danh sách chờ. Khi tranh suất cuối, các cổng đó vẫn phải được kiểm tra nhất quán theo nghiệp vụ đăng ký, không được sửa ký hiệu I thành “đạt” để lách kiểm tra.

## 8. Học lại, cải thiện và công nhận tín chỉ

### 8.1. Học lại không xóa kết quả của lần đăng ký trước

Một sinh viên có:

- ĐK-201 ở HK1: CSDL201 đạt F.
- ĐK-305 ở HK2: học lại CSDL201 và đạt B.

Cần giữ cả hai lần đăng ký và các lần thi tương ứng. Sau đó áp dụng quy tắc chọn kết quả cho từng mục đích: GPA học kỳ, GPA tích lũy, cảnh báo học vụ, số lần học hoặc bảng điểm tốt nghiệp có thể không dùng cùng một phạm vi.

Bài này không quy định một cách chọn chung cho học lại. Khi chưa có chính sách cụ thể, không chọn ngầm “lần cuối” hay “lần cao nhất”. Đặc biệt, một lần đăng ký cải thiện đang NR không được tự thay thế kết quả đạt trước đó.

### 8.2. Công nhận tín chỉ không có nghĩa là nội suy điểm

Quyết định công nhận có thể xác nhận 3 tín chỉ tương đương CSDL201 nhưng không quy đổi GPA. Khi đó:

- Ghi kết quả nguồn và cơ sở phát hành theo hồ sơ được phép sử dụng.
- Ghi quyết định tương đương với yêu cầu của CT-CNTT-2025.1.
- Tách số tín chỉ được công nhận với điểm quy đổi GPA.
- Xác định rõ có đáp ứng điều kiện “ít nhất C” hay chỉ được miễn học.
- Tránh cộng lần nữa nếu sinh viên đồng thời có kết quả CSDL201 tại trường.

Không lấy ký hiệu “Đạt” từ trường nguồn để tự suy ra B hoặc 3,0. Nếu chính sách cho phép quy đổi, phải có bảng quy đổi và phạm vi áp dụng cụ thể.

## 9. Dữ liệu nghiệp vụ tối thiểu để giải thích một kết quả

Đây là danh sách thông tin cần làm rõ, không bắt buộc là một thiết kế bảng cơ sở dữ liệu.

| Nhóm thông tin | Nội dung cần có | Vì sao quan trọng |
|---|---|---|
| Định danh | Người học, học phần/phiên bản, lớp học phần, kỳ học, lần đăng ký | Tránh ghi nhầm sang lớp hoặc lần học khác |
| Căn cứ chương trình | Cơ sở đào tạo, khóa, chương trình áp dụng và quyết định chuyển tiếp nếu có | Biết yêu cầu học tập nào đang được kiểm chứng |
| Căn cứ đánh giá | Phiên bản đề cương, thang điểm, trọng số, quy tắc làm tròn, chính sách | Giải thích được cách sinh điểm chữ |
| Dữ liệu đầu vào | Điểm thành phần, lần thi, nguồn và tình trạng xác nhận | Không nhầm thiếu điểm với điểm 0 |
| Kết quả | Tổng chưa làm tròn khi cần đối chiếu, tổng chính thức, điểm chữ, điểm quy đổi, kết luận đạt | Phân biệt số đo với kết luận |
| Ngoại lệ | Mã NR/I/W hoặc mã được trường quy định, lý do, căn cứ, thời hạn, người xử lý | Biết phải chờ ai và làm gì tiếp |
| Hiệu lực | Người duyệt, thời điểm công bố, phiên bản hiện hành, bản bị thay thế | Ngăn dùng nhầm kết quả nháp hoặc đã bị thay |
| Ảnh hưởng tổng hợp | Có tích lũy tín chỉ không, có tính GPA không, phạm vi chọn kết quả | Không dùng một cờ “đạt” thay cho mọi quyết định |

Quyền xem và sửa điểm cần phân biệt. Người tổng hợp học vụ có thể được xem kết quả để xét điều kiện nhưng không vì vậy có quyền sửa điểm thành phần. Khi thay đổi kết quả, phải biết thay đổi nào do tính lại theo quy tắc, thay đổi nào do quyết định chuyên môn.

## 10. Các quy tắc kiểm tra và tình huống dễ sai

### 10.1. Kiểm tra dữ liệu và tính nhất quán

- Điểm số phải nằm trong miền hợp lệ của thang đang áp dụng; không chấp nhận 12 trên thang 10.
- Trọng số của các thành phần được dùng phải đủ theo đề cương; không tự chia lại trọng số khi thiếu điểm.
- Chỉ phân loại điểm chữ khi có đủ dữ liệu và căn cứ kết luận.
- Các khoảng chuyển đổi không chồng lấn, không bỏ sót giá trị hợp lệ tại ranh.
- NR/I không đồng thời mang một điểm chữ cuối cùng mới được tính từ dữ liệu thiếu. Nếu giữ kết quả cũ trong lúc xử lý, phải thể hiện rõ đó là phiên bản nào.
- Điểm quy đổi phải khớp điểm chữ và thang áp dụng; không nhập B nhưng giữ điểm quy đổi của A.
- Mã từ nguồn ngoài chỉ được hiểu sau khi đối chiếu bộ mã đúng phạm vi.
- Học phần được công nhận hoặc học lại không làm tín chỉ tích lũy trùng.
- Một kết quả điều chỉnh không được làm mất người duyệt, lý do và dấu vết của bản trước.
- Bộ quy tắc cần giải thích được kết quả tại thời điểm quá khứ, không chỉ kết quả hiện tại.

### 10.2. Ma trận tình huống cần xác nhận với bộ phận học vụ

| Tình huống | Câu hỏi nghiệp vụ bắt buộc |
|---|---|
| Quá trình có điểm, thi đang rỗng | Thiếu nhập hay sinh viên chưa thi? Ai chịu trách nhiệm xác minh? |
| Vắng thi và hồ sơ lý do chưa duyệt | Giữ trạng thái nào, khi nào được kết luận, ai phê duyệt? |
| Điểm tổng kết đúng ranh | Làm tròn trước hay sau chuyển đổi? Quy tắc xử lý số giữa là gì? |
| Tổng đạt nhưng thi dưới ngưỡng bắt buộc | Giữ tổng bao nhiêu, điểm chữ nào và mã lý do nào? |
| Chỉ có học phần Đạt/Không đạt | Hiển thị GPA không có dữ liệu thế nào? Tín chỉ đạt có được tính không? |
| I hết hạn | Ai được gia hạn hoặc ra kết luận? Có cần thông báo và quyết định không? |
| Phúc khảo sau khi đã xét điều kiện | Bản cũ còn hiệu lực không? Quyết định nào cần xem xét lại? |
| Chuyển khóa/chuyển chương trình | Quy định nào áp cho kết quả đã có và lần đăng ký mới? |
| Nhận bảng điểm từ cơ sở khác | Bộ mã và thang nguồn nào? Có quy tắc công nhận được duyệt chưa? |
| Học lại trong kỳ sau | Kết quả nào dùng cho từng loại GPA, lần học và tín chỉ tích lũy? |

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thiếu điểm thi thì lưu 0 để đủ công thức | Trộn “chưa biết” với giá trị đánh giá; I có thể thành F và bị yêu cầu học lại sai | Giữ giá trị chưa có; xác minh thiếu nhập hay hoãn có duyệt để gắn NR/I; chỉ ghi 0 khi có kết quả hoặc quyết định hợp lệ. |
| Tổng 5,1 được tự động gán D ở CSDL201 dù thi 2,50 | Chỉ xét khoảng điểm, bỏ điều kiện bắt buộc của học phần | Giữ 5,1 nhưng kết luận F/0,0, lưu lý do thi dưới 3,00 theo MH-GRADE-2025.2. |
| Đổi 8,46 thành B trước rồi mới làm tròn để hiển thị 8,5 | Sai thứ tự quy tắc làm tổng kết và điểm chữ mâu thuẫn | Tính tổng trên đầu vào chốt, làm tròn một lần thành 8,5 rồi phân loại A, sau đó kiểm tra điều kiện riêng. |
| Coi I như F hoặc P như điểm quy đổi 0 trong GPA | Dùng chung cờ “không có điểm số” cho các ý nghĩa khác nhau; mẫu số GPA tăng sai | Tách cờ thuộc GPA với tín chỉ đạt; I không vào cả tử/mẫu, P có thể tạo tín chỉ đạt nhưng không vào GPA theo chính sách ví dụ. |
| Phúc khảo tạo lần thi mới và ghi đè bản B | Nhầm xem xét lại đánh giá với tổ chức thi; mất dấu vết quyết định trước đó | Giữ lần thi đã đánh giá, tạo hồ sơ phúc khảo và phiên bản điều chỉnh A có căn cứ, người duyệt, thời điểm thay thế B. |
| Học lại hoặc công nhận tín chỉ được cộng thêm 3 tín chỉ cho cùng yêu cầu chương trình | Chọn kết quả hoặc đếm tín chỉ theo từng dòng bảng điểm, không theo yêu cầu CT-CNTT-2025.1 | Giữ hồ sơ nguồn riêng, áp quy tắc chọn cho từng phạm vi GPA và đối chiếu yêu cầu chương trình để chỉ tích lũy một lần. |

## Bài thực hành

Các bài độc lập, dùng MH, K2025, CT-CNTT-2025.1 và MH-GRADE-2025.2 đã nêu. Điểm đầu vào đều đã được xác nhận; không tự bổ sung chính sách học lại ngoài dữ kiện đề.

1. **Tính và phân loại có điều kiện.** SV020 có quá trình 8,10, thi 8,70; SV021 có quá trình 9,50, thi 2,50. Mỗi sinh viên có một ĐK CSDL201 riêng và một lần thi hợp lệ. Lập bảng đầu ra gồm tổng chưa làm tròn, tổng kết, điểm chữ, điểm quy đổi, đạt/không đạt và lý do; chưa gán trạng thái đã công bố khi đề chưa có quyết định công bố.
2. **Phân loại hồ sơ thiếu và điểm 0.** Ba ĐK CSDL201 độc lập đều có quá trình 6,00: ĐK-301 chưa được giảng viên nộp điểm thi và học vụ đã xác minh là thiếu nộp; ĐK-302 vắng có quyết định hoãn QĐ-22, hạn hoàn tất trước 20/03/2026, chưa thi bổ sung; ĐK-303 vắng không được chấp thuận và đã có quyết định ghi điểm thi 0,00. Lập ba dòng trạng thái, điểm thi/tổng kết/điểm chữ và hành động tiếp theo; phân biệt trường hợp có thể tính với trường hợp phải chờ.
3. **Tổng hợp có mẫu số đúng.** Một sinh viên có năm kết quả đã công bố trong cùng phạm vi GPA, không học lại hoặc tương đương: CSDL201 3 tín chỉ A; NET201 2 tín chỉ F; SKILL101 2 tín chỉ P; STAT201 3 tín chỉ I; OOP201 1 tín chỉ NR. Tính tổng tín chỉ đăng ký, tín chỉ đạt, tín chỉ không đạt, tín chỉ đang chờ, mẫu số và GPA. Kết luận riêng về yêu cầu CSDL201 ít nhất C của CSDL301, không kết luận đã được cấp suất học.
4. **Thiết kế kiểm soát điều chỉnh và trùng tín chỉ.** SV030 có ĐK-401 CSDL201 3 tín chỉ F ở HK1; ĐK-502 học lại ở HK2 đạt B đã công bố, đang phúc khảo. Quyết định phúc khảo được duyệt làm ĐK-502 thành A; sinh viên đồng thời nộp hồ sơ công nhận 3 tín chỉ tương đương CSDL201 nhưng chưa được quyết định. Chưa có văn bản quy tắc chọn kết quả học lại cho GPA tích lũy. Lập ít nhất bốn tiêu chí Given–When–Then cho lịch sử, hiệu lực và công nhận; liệt kê dữ liệu còn thiếu; nêu đại lượng nào xác định được ngay và đại lượng nào chưa thể chốt. Không tự chọn “điểm cao nhất” để tính GPA tích lũy.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. SV020: 8,10 × 0,4 + 8,70 × 0,6 = **8,46**, tổng kết **8,5**, **A/4,0**, đạt vì thi 8,70 vượt ngưỡng. SV021: 9,50 × 0,4 + 2,50 × 0,6 = **5,30**, tổng kết **5,3**, **F/0,0**, không đạt vì thi dưới 3,00 dù tổng nằm trong khoảng D. Đây là kết quả tính/đề xuất, chưa có bằng chứng công bố.
2. ĐK-301: **NR**, điểm thi và tổng kết chưa có, chưa có điểm chữ; yêu cầu người phụ trách nộp và xác nhận dữ liệu. ĐK-302: **I**, điểm thi/tổng kết/điểm chữ chưa có; theo dõi QĐ-22 và tạo lần thi bổ sung thuộc cùng ĐK nếu được phép, quá hạn chuyển người có thẩm quyền xử lý. ĐK-303: điểm thi **0,00** có căn cứ; tổng 6,00 × 0,4 = **2,40**, tổng kết **2,4**, **F/0,0** vì không qua ngưỡng thi; chuyển duyệt/công bố và giữ quyết định. Chỉ dòng thứ ba đủ cơ sở số học, không thay ô thiếu của hai dòng đầu bằng 0.
3. Tổng đăng ký **11** tín chỉ; đạt **5** gồm A 3 và P 2; không đạt **2** từ F; đang chờ **4** từ I 3 và NR 1. Mẫu số GPA **5** gồm A 3 và F 2; tử số **12**; GPA **2,40**. CSDL201 A đáp ứng ngưỡng ít nhất C của chương trình, nhưng phải kiểm tra các cổng đăng ký khác mới kết luận có chỗ.
4. Một bộ tiêu chí tối thiểu: **Given** ĐK-401 F và ĐK-502 B, **When** duyệt phúc khảo, **Then** giữ cả hai ĐK, không tạo lần thi hay lần đăng ký mới chỉ vì phúc khảo. **Given** A được duyệt nhưng chưa công bố thay thế, **When** xét một quyền lợi, **Then** xác định bản còn hiệu lực theo quyết định, không dùng A nháp. **Given** A đã công bố thay B, **When** đọc bảng điểm hiện hành, **Then** thấy A cùng liên kết về B và căn cứ điều chỉnh, còn báo cáo quá khứ truy được bản đã dùng. **Given** hồ sơ công nhận chưa có quyết định, **When** tích lũy tín chỉ, **Then** không cộng thêm 3 tín chỉ từ hồ sơ đó. Xác định được ĐK-502 đạt học phần và tối đa 3 tín chỉ cho yêu cầu CSDL201 không bị đếm trùng; chưa chốt GPA tích lũy vì thiếu quy tắc chọn kết quả học lại. Cần bổ sung văn bản chọn kết quả, phạm vi/hạn hiệu lực điều chỉnh, quyết định công nhận và cách đáp ứng yêu cầu chương trình; sau đó rà các tổng hợp đã sử dụng B, không tự sửa mọi quyết định quá khứ.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Sử dụng đúng CT-CNTT-2025.1 và MH-GRADE-2025.2 trong bài; không áp dụng quy định của một trường khác.

1. SV010 học CSDL201, quá trình 8,20 và thi 8,60. Tính tổng chưa làm tròn, tổng kết, điểm chữ và điểm quy đổi.
2. SV011 học CSDL201, quá trình 10,00 và thi 2,00. Có thể kết luận D từ tổng số không? Những giá trị và lý do nào cần lưu?
3. SV012 có quá trình 6,00, vắng thi có quyết định hoãn hợp lệ nhưng chưa có điểm thi bổ sung. Có được tính tổng bằng cách thay điểm thi trống bằng 0 không?
4. SV013 có CSDL201 đạt D đã công bố. Sinh viên có đáp ứng điều kiện tiên quyết CSDL301 không?
5. Một bảng tổng hợp chỉ có 2 tín chỉ I và 3 tín chỉ P, không có kết quả nào khác. Xác định tín chỉ đạt, tín chỉ thuộc GPA và cách diễn đạt GPA.
6. Một ký hiệu `I` xuất hiện trên bảng điểm chuyển đến từ trường khác. Có đủ căn cứ áp ý nghĩa I của MH không?
7. SV014 đã công bố CSDL201 đạt B, sau phúc khảo được duyệt thành A. Có được ghi đè B mà không lưu lịch sử không? Cần kiểm tra ảnh hưởng nào?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Tổng chưa làm tròn: 8,20 × 0,4 + 8,60 × 0,6 = 3,28 + 5,16 = **8,44**. Tổng kết **8,4**, điểm chữ **B**, quy đổi **3,0**; điểm thi đáp ứng ngưỡng tối thiểu.
2. Tổng chưa làm tròn là **5,20**, tổng kết **5,2**. Tuy nằm trong khoảng D thông thường, điểm thi 2,00 thấp hơn 3,00 nên kết luận **F**, quy đổi **0,0**. Giữ nguyên điểm thành phần, tổng số và lý do áp điều kiện bắt buộc.
3. Không. Đây là **I**, chưa có tổng kết và điểm chữ. Theo dõi quyết định, hạn hoàn tất và lần thi bổ sung của cùng lần đăng ký.
4. Không. D là đạt học phần nhưng CT-CNTT-2025.1 đòi ít nhất C cho điều kiện này.
5. Có **3 tín chỉ đạt**, **0 tín chỉ thuộc GPA**, **2 tín chỉ đang chờ**. GPA là **chưa có**, không phải 0,00.
6. Chưa đủ. Phải đọc chú giải và quy định của cơ sở phát hành theo đúng phiên bản; sau đó mới áp quy tắc công nhận hoặc chuyển đổi được duyệt.
7. Không ghi đè mất lịch sử. Cần bản điều chỉnh có căn cứ và hiệu lực; kiểm tra lại GPA, điều kiện học vụ, điều kiện đăng ký, các quyết định xét tốt nghiệp hoặc quyền lợi đã dùng kết quả cũ trong phạm vi liên quan.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Truy một kết quả mẫu về đúng người học, học phần, lớp học phần, kỳ học, lần đăng ký và lần thi được chọn; không dùng một mã chung thay cho các đối tượng này.
- [ ] Xác nhận MH, khóa K2025, CT-CNTT-2025.1 và MH-GRADE-2025.2 trên hồ sơ; thay bộ chính sách khác không được ngầm áp hồi tố.
- [ ] Kiểm tra hai đầu vào 0–10 và trọng số 40%/60%; ca thiếu điểm không được tự chia lại trọng số hoặc thay bằng 0.
- [ ] Chạy ca ranh tổng 8,45 và ca tổng 5,1 nhưng thi 2,50; lần lượt thu được A/4,0 và F/0,0 với lý do đúng.
- [ ] Đối chiếu từng mã NR, I, P, NP, W với bộ mã của MH; I có quyết định và hạn hoàn tất, mã nguồn ngoài chưa được tự ánh xạ.
- [ ] Thử I quá hạn: tạo việc cho người có thẩm quyền, không sinh F khi chưa có căn cứ; thi bổ sung không tạo ĐK học lại.
- [ ] Đối chiếu ví dụ GPA 18/8 = 2,25 và ca mẫu số bằng 0; F vào mẫu số còn I/P không vào, mẫu số 0 hiển thị chưa có GPA.
- [ ] Thử D của CSDL201: đạt học phần nhưng không đủ điều kiện ít nhất C cho CSDL301; đủ điểm cũng không tự bỏ qua trùng lịch, suất cuối hay danh sách chờ.
- [ ] Đọc bản kết quả nháp, công bố và điều chỉnh sau phúc khảo: chỉ sử dụng bản có hiệu lực, vẫn truy được căn cứ và lịch sử bản cũ.
- [ ] Đối chiếu học lại/công nhận với yêu cầu chương trình: không tích lũy trùng tín chỉ và không tự gán điểm quy đổi khi thiếu quy tắc được duyệt.

## 12. Kết luận

Một kết quả học tập đáng tin cậy phải trả lời được ba câu hỏi: **đã có kết luận chưa, kết luận được tạo bằng quy tắc nào, và được dùng cho quyết định gì**.

Điểm số biểu thị lượng đánh giá; điểm chữ biểu thị phân loại theo chính sách; ký hiệu chưa có kết quả biểu thị việc chưa thể kết luận. Gắn chúng với đúng lần đăng ký, lần thi, chương trình của khóa và phiên bản chính sách là nền tảng để tính điểm trung bình, kiểm tra tiên quyết, xử lý học lại và xét tốt nghiệp mà không đánh đồng “chưa biết” với “không đạt”.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách phân tích, không thay thế MH-GRADE-2025.2 trong bài tập. Khi triển khai tại trường, phải xác nhận văn bản còn hiệu lực và quy chế cụ thể của cơ sở thay vì sao chép bộ mã hoặc thang điểm của nơi khác.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học, Điều 9–10.** Tra cứu quy định về đánh giá kết quả học tập, điểm học phần và tính điểm trung bình; đối chiếu bản áp dụng cùng quy chế đào tạo của trường. Cổng văn bản chính thức: [Bộ GDĐT](https://moet.gov.vn/).
2. **European Commission, ECTS Users' Guide (2015), các phần về grading, recognition và Transcript of Records.** Tra cứu phân bố/chuyển đổi điểm và thông tin cần có khi công nhận kết quả, tránh đồng nhất tín chỉ công nhận với điểm GPA. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **MIT Registrar, Grading policies và các hướng dẫn về grades.** Tra cứu ví dụ một cơ sở đào tạo định nghĩa ký hiệu và điều kiện xử lý kết quả chưa hoàn tất; dùng để nhận diện sự khác nhau giữa bộ mã của từng trường, không áp mã MIT cho MH. Nguồn chính thức: [MIT Registrar](https://registrar.mit.edu/).
