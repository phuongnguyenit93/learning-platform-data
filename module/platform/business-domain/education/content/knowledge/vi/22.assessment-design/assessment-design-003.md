# Điểm tối thiểu của thành phần bắt buộc

> **Trọng tâm bài học:** Xét ngưỡng của từng thành phần bắt buộc độc lập với điểm tổng, trên đúng điểm có hiệu lực của một lần đăng ký. **Nguyên tắc cốt lõi:** Chỉ công nhận kết quả khi đồng thời thỏa điều kiện dữ liệu, ngưỡng thành phần và ngưỡng tổng theo chương trình của khóa, cơ sở đào tạo và phiên bản chính sách áp dụng.

## Mục tiêu học tập

- Phân biệt yêu cầu tham gia đánh giá, điểm sàn thành phần, ngưỡng tổng và kết quả học phần.
- Xác định phạm vi chính sách theo cơ sở đào tạo, chương trình của khóa, lớp học phần và lần đăng ký.
- Tính và kiểm chứng kết quả ở các giá trị bằng ngưỡng, dưới ngưỡng và khác nhau do làm tròn.
- Xử lý thiếu điểm, thi bù, thi lại, học lại và phúc khảo mà vẫn bảo toàn nguồn điểm cùng lịch sử quyết định.
- Thiết kế hồ sơ kết quả giải thích được và xác định tác động tới tiên quyết, công nhận tín chỉ mà không tự thay đổi đăng ký học.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một học phần có thể được tính điểm từ bài tập, thực hành, dự án và thi kết thúc học phần. Tuy nhiên, điểm tổng kết cao không nhất thiết đồng nghĩa người học đã đạt tất cả yêu cầu. Cơ sở đào tạo có thể quy định một số thành phần phải đạt điểm tối thiểu độc lập, nhằm bảo đảm người học không dùng điểm ở phần khác để bù cho năng lực cốt lõi chưa đạt.

Ví dụ, một học phần có thực hành bắt buộc. Sinh viên đạt điểm quá trình và thi viết rất cao nhưng chưa làm được bài thực hành vẫn có thể không đạt học phần. Vấn đề không nằm ở công thức cộng điểm mà nằm ở điều kiện công nhận kết quả.

Bài này tập trung vào cách phân tích và mô hình hóa **ngưỡng điểm của thành phần bắt buộc** trong nghiệp vụ giáo dục: xác định phạm vi áp dụng, tính kết quả, xử lý thiếu điểm, thi lại, học lại và phúc khảo. Không trình bày lại các kỹ thuật BA cơ bản.

> Toàn bộ cơ sở đào tạo, mã học phần, phiên bản chính sách và các ngưỡng số trong bài là dữ liệu giả định phục vụ học tập. Chúng không phải quy định chung cho mọi trường. Khi triển khai thực tế, phải lấy quy chế và đề cương đã được cơ sở đào tạo có thẩm quyền phê duyệt.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa | Câu hỏi phải trả lời |
|---|---|---|
| Thành phần bắt buộc tham gia | Người học phải dự thi, nộp bài hoặc thực hiện một hoạt động | Không tham gia thì vắng, chưa hoàn thành hay bị xử lý thế nào? |
| Thành phần có ngưỡng điểm tối thiểu | Kết quả của thành phần phải đạt một ngưỡng độc lập | Ngưỡng là bao nhiêu, xét trên điểm nào và có bao gồm đúng bằng ngưỡng không? |
| Điểm tổng kết | Điểm tổng hợp theo công thức được duyệt | Trọng số, cách thay thế điểm và độ chính xác tính toán là gì? |
| Kết quả học phần | Quyết định nghiệp vụ sau khi xét đầy đủ điều kiện | Đạt, không đạt, đang chờ hay được công nhận theo quyết định riêng? |

Một thành phần có thể bắt buộc tham gia nhưng không có điểm sàn độc lập. Ngược lại, quy tắc điểm sàn không thể được diễn giải đơn giản thành “chỉ cần có mặt”.

Cũng cần phân biệt:

- **Ngưỡng hợp lệ của thang điểm:** điểm phải nằm trong khoảng cho phép, chẳng hạn từ 0 đến 10. Đây là kiểm tra dữ liệu.
- **Ngưỡng đạt thành phần:** chẳng hạn thực hành phải từ 5,00 trở lên. Đây là điều kiện học vụ.
- **Ngưỡng đạt điểm tổng kết:** chẳng hạn điểm tổng kết phải từ 5,00 trở lên. Đây là một điều kiện khác.
- **Điều kiện được dự thi:** có thể liên quan chuyên cần, bài tập, học phí hoặc các điều kiện khác nếu chính sách quy định. Không tự suy điều kiện dự thi từ ngưỡng điểm tối thiểu.

Nếu hệ thống chỉ có một trường “điểm đạt”, các ý nghĩa này rất dễ bị trộn lẫn.

## 3. Đặt quy tắc vào đúng đối tượng và đúng phiên bản

### 3.1. Học phần không phải lớp học phần

| Đối tượng | Ví dụ giả định | Vai trò đối với việc xét điểm |
|---|---|---|
| Học phần | CS201 – Cơ sở dữ liệu | Xác định nội dung và yêu cầu đánh giá của học phần |
| Chương trình áp dụng cho khóa | CNTT-K2025-v1 | Xác định CS201 nằm ở đâu trong chương trình của khóa 2025 và quan hệ tiên quyết |
| Kỳ học | HK1-2026-2027 | Xác định đợt tổ chức giảng dạy, thi và công bố kết quả |
| Lớp học phần | CS201-261-01 | Một lần mở lớp có giảng viên, danh sách học và kế hoạch đánh giá được duyệt |
| Lần đăng ký | REG-001 | Một sinh viên đăng ký học phần trong một đợt học cụ thể; kết quả được xét cho lần này |
| Lần thi | EX-001, EX-002 | Các lần sinh viên dự một thành phần thi trong phạm vi lần đăng ký, nếu được phép |
| Thành phần đánh giá | QT, TH, CK | Các đầu vào dùng để xét ngưỡng và tính điểm tổng kết |

Thi lại không mặc nhiên tạo một lần đăng ký học phần mới. Học lại không phải là sửa điểm của lần đăng ký cũ. Phúc khảo không phải một lần thi mới.

Các phân biệt này quyết định hệ thống lấy đúng điểm nào. Không được lấy thực hành của lần đăng ký cũ, thi cuối kỳ của lớp mới và trọng số của một chương trình khác rồi gộp thành một kết quả.

### 3.2. Hồ sơ chính sách phải đủ để tái hiện quyết định

Một kết quả cần truy ngược được ít nhất:

- Cơ sở đào tạo ban hành quy tắc.
- Chương trình và phiên bản áp dụng cho khóa của sinh viên.
- Phiên bản quy chế đánh giá áp dụng cho lần đăng ký.
- Kế hoạch đánh giá của lớp học phần đã được duyệt.
- Thời điểm hiệu lực, phạm vi đối tượng và quy định chuyển tiếp.
- Quyết định ngoại lệ có thẩm quyền, nếu có.

Không chỉ chọn quy chế theo ngày hôm nay hoặc theo ngày nhập điểm. Một quy chế mới có thể chỉ áp dụng cho khóa mới, kỳ mới hoặc các lần đăng ký phát sinh sau một mốc nhất định. Phải phân tích điều kiện chuyển tiếp trước khi chọn phiên bản.

Nếu hai văn bản đang có hiệu lực đưa ra quy tắc mâu thuẫn mà chưa xác định được thẩm quyền ưu tiên, kết quả phải được giữ chờ xử lý chính sách. Hệ thống không tự chọn ngưỡng thấp hơn để cho sinh viên đạt.

### 3.3. Không thay đổi ngưỡng bằng một lần sửa cấu hình toàn cục

Giả sử khóa 2025 xét TH tối thiểu 5,00, còn một chương trình của khóa khác xét TH tối thiểu 4,00. Cả hai cùng học một học phần nhưng chưa chắc dùng cùng điều kiện đánh giá.

Đổi một trường cấu hình chung từ 5,00 xuống 4,00 có thể làm thay đổi hàng loạt kết quả lịch sử. Thiết kế đúng phải giữ được phiên bản đã áp dụng cho từng lần đăng ký. Việc điều chỉnh hồi tố chỉ thực hiện khi có quyết định và phạm vi rõ ràng, không phải tác dụng phụ của việc sửa cấu hình.

## 4. Bộ dữ kiện xuyên suốt: chính sách giả định của Học viện Minh Học

Xét riêng sinh viên thuộc chương trình **CNTT-K2025-v1**, học CS201 tại lớp **CS201-261-01**, kỳ **HK1-2026-2027**. Kế hoạch đánh giá **AP-CS201-261-v1** đã được phê duyệt, áp dụng theo quy chế **MH-ĐG-2026.1** của Học viện Minh Học.

### 4.1. Cấu trúc điểm

| Mã | Thành phần | Trọng số | Có ngưỡng điểm độc lập? | Quy tắc |
|---|---|---:|---|---|
| QT | Quá trình | 20% | Không | Phải có điểm chính thức hoặc cách xử lý được duyệt |
| TH | Thực hành | 30% | Có | TH ≥ 5,00 |
| CK | Thi kết thúc học phần | 50% | Có | CK ≥ 4,00 |

Quy tắc bổ sung của ví dụ:

1. Tất cả thành phần dùng thang 10 và lưu được đến hai chữ số thập phân.
2. Chỉ xét kết quả chính thức khi các điểm cần thiết đã được chốt hoặc có quyết định xử lý hợp lệ.
3. Mọi ngưỡng đều bao gồm trường hợp bằng ngưỡng.
4. Điểm dùng xét ngưỡng thành phần là điểm chính thức chưa làm tròn để hiển thị.
5. Điểm tổng kết tính theo trọng số; ngưỡng tổng kết là 5,00, xét trên giá trị tính chính xác trước khi làm tròn.
6. Điểm tổng kết hiển thị một chữ số thập phân theo quy tắc làm tròn nửa lên. Việc hiển thị không làm thay đổi kết quả xét ngưỡng.
7. Không có điều kiện học vụ nào khác trong phạm vi ví dụ này.

Công thức:

```text
T = 0,20 × QT + 0,30 × TH + 0,50 × CK

Đạt học phần khi đồng thời:
  dữ liệu đã đủ và chính thức;
  TH ≥ 5,00;
  CK ≥ 4,00;
  T ≥ 5,00.
```

Từ “đồng thời” là quan trọng: đây là quan hệ **VÀ**, không phải **HOẶC**.

Một học phần khác có thể cho phép đạt một trong hai hình thức đánh giá thay thế. Khi đó phải mô tả nhóm lựa chọn và ngưỡng của từng lựa chọn, không dùng mô hình “mọi thành phần đều bắt buộc” một cách máy móc.

### 4.2. Những điều bộ dữ kiện không cho phép suy ra

Các con số trên không cho biết điểm chữ, cách tính GPA, số tín chỉ học lại được phép, mức học phí hay điều kiện tốt nghiệp. Những quyết định đó cần chính sách riêng.

Tương tự, TH đạt ngưỡng không có nghĩa sinh viên tự động được dự mọi lần thi lại. Điều kiện và số lần thi lại phải được quy định tách biệt.

## 5. Trình tự xét kết quả: đủ dữ liệu, xét ngưỡng, rồi công nhận

Một trình tự nghiệp vụ an toàn gồm sáu bước:

1. **Xác định phạm vi:** đúng sinh viên, chương trình áp dụng cho khóa, lớp học phần, kỳ học và lần đăng ký.
2. **Chọn chính sách:** lấy đúng phiên bản và kế hoạch đánh giá đã được phê duyệt.
3. **Chọn điểm có hiệu lực:** xác định điểm nào đã chốt, điểm nào được thay thế, điểm nào đang phúc khảo hoặc còn thiếu.
4. **Kiểm tra ngưỡng thành phần:** xét từng điều kiện bắt buộc trên thang điểm và độ chính xác được quy định.
5. **Tính tổng và xét ngưỡng tổng:** tính theo công thức, giữ riêng giá trị tính và giá trị hiển thị.
6. **Chốt và công bố:** lưu kết quả, lý do, phiên bản chính sách và bằng chứng tính toán trước khi chuyển sang các nghiệp vụ phụ thuộc.

Có thể tính trước một điểm tổng dự kiến để giảng viên đối chiếu. Nhưng điểm dự kiến không được trình bày như kết quả đạt chính thức khi dữ liệu chưa hoàn tất.

```mermaid
flowchart TD
    A["Xác định lần đăng ký và chương trình của khóa"] --> B{"Xác định được chính sách áp dụng?"}
    B -->|Không| C["Chờ xử lý chính sách"]
    B -->|Có| D{"Có quyết định miễn hoặc công nhận?"}
    D -->|Có| E["Xử lý riêng đúng phạm vi quyết định"]
    D -->|Không| F{"Đủ điểm có hiệu lực và hợp lệ?"}
    F -->|Không| G["Chờ hoàn tất điểm hoặc xử lý dữ liệu"]
    F -->|Có| H{"Mọi điểm sàn thành phần đều đạt?"}
    H -->|Không| I["Dự kiến không đạt do thành phần"]
    H -->|Có| J["Tính tổng chính xác theo trọng số"]
    J --> K{"Tổng đạt ngưỡng theo chính sách?"}
    K -->|Không| L["Dự kiến không đạt do tổng"]
    K -->|Có| M["Dự kiến đạt học phần"]
    I --> N{"Phiên bản đầu vào còn nhất quán?"}
    L --> N
    M --> N
    N -->|Không| O["Đọc lại đầu vào và tính lại"]
    O --> B
    N -->|Có| P["Chốt kết quả cùng lý do và dấu vết"]
```

Nhánh miễn/công nhận cần đủ nội dung quyết định trước khi chốt theo luồng riêng. Sơ đồ không cho phép bỏ qua dữ liệu chưa hợp lệ hoặc chốt một kết quả dự kiến khi điểm nguồn đã thay đổi.

### 5.1. Bảng quyết định

| Tình trạng dữ liệu/chính sách | Ngưỡng thành phần | Ngưỡng tổng | Kết quả nghiệp vụ |
|---|---|---|---|
| Không xác định được chính sách áp dụng | Chưa xét | Chưa xét | Chờ xử lý chính sách |
| Có điểm thiếu, điểm nháp hoặc chưa hoàn tất xử lý vắng | Chưa đủ căn cứ chốt | Có thể chỉ là dự kiến | Chờ hoàn tất điểm |
| Đã đủ điểm chính thức | Có ít nhất một ngưỡng không đạt | Bất kỳ | Không đạt do thành phần bắt buộc |
| Đã đủ điểm chính thức | Tất cả đều đạt | Không đạt | Không đạt do điểm tổng kết |
| Đã đủ điểm chính thức | Tất cả đều đạt | Đạt | Đạt học phần |
| Có quyết định công nhận tín chỉ hoặc miễn thành phần | Theo phạm vi quyết định | Theo quy tắc riêng được duyệt | Xử lý theo luồng ngoại lệ, không tự gán điểm giả |

Nếu vừa có một điểm chính thức dưới ngưỡng vừa có một điểm khác chưa chốt, hệ thống có thể cảnh báo “đã ghi nhận thành phần dưới ngưỡng”. Tuy nhiên, trong chính sách ví dụ, trạng thái chính thức vẫn là chờ hoàn tất điểm. Không biến cảnh báo sớm thành kết quả học vụ cuối cùng.

### 5.2. Lưu lý do cụ thể thay vì chỉ có nhãn “trượt”

Một kết quả nên chỉ ra được:

```text
Lần đăng ký: REG-001
Chính sách: MH-ĐG-2026.1
Kế hoạch đánh giá: AP-CS201-261-v1
Điểm tổng tính được: 7,50
Điểm tổng hiển thị: 7,5
Kết quả: KHÔNG ĐẠT
Lý do: TH = 4,00 < 5,00
```

Nếu nhiều ngưỡng cùng không đạt, giữ đầy đủ các lý do. Một mã lỗi duy nhất như “điểm thấp” không giúp sinh viên hiểu cần thi lại hay phải học lại.

## 6. Các trường hợp tính toán dễ bị hiểu sai

Tất cả điểm trong bảng dưới đây đã chính thức và dùng đúng chính sách giả định ở mục 4.

| QT | TH | CK | T chính xác | T hiển thị | Kết quả và lý do |
|---:|---:|---:|---:|---:|---|
| 9,00 | 4,00 | 9,00 | 7,50 | 7,5 | Không đạt: TH dưới 5,00 |
| 9,00 | 5,00 | 4,00 | 5,30 | 5,3 | Đạt: đúng bằng hai ngưỡng thành phần vẫn được chấp nhận |
| 10,00 | 5,00 | 3,90 | 5,45 | 5,5 | Không đạt: CK dưới 4,00 |
| 9,00 | 4,96 | 9,00 | 7,788 | 7,8 | Không đạt: TH chưa đạt 5,00, dù khi hiển thị một chữ số có thể thành 5,0 |
| 0,00 | 5,00 | 6,98 | 4,99 | 5,0 | Không đạt: ngưỡng thành phần đạt nhưng T chính xác dưới 5,00 |
| 0,00 | 5,00 | 7,00 | 5,00 | 5,0 | Đạt: mọi ngưỡng đều đạt |

### 6.1. Điểm tổng cao không bù được điểm sàn

Trường hợp đầu có điểm tổng 7,50 nhưng thực hành chỉ 4,00. Điều kiện TH là một cửa kiểm tra độc lập. Nếu hệ thống chỉ so sánh điểm tổng với 5,00, kết quả sẽ sai.

### 6.2. Không dùng điểm hiển thị để ra quyết định

TH = 4,96 và TH = 5,00 là hai giá trị khác nhau về điều kiện đạt. Nếu bảng điểm chỉ hiển thị một chữ số thập phân, cả hai có thể cùng hiện 5,0 nhưng không có cùng kết quả xét ngưỡng.

Giao diện cần hiển thị đủ độ chính xác khi giải thích quyết định, chẳng hạn “TH 4,96; yêu cầu tối thiểu 5,00”. Không để sinh viên chỉ nhìn thấy “5,0 nhưng không đạt” mà không có lời giải thích.

Tương tự, điểm tổng 4,99 hiển thị 5,0 vẫn không đạt theo chính sách ví dụ. Nếu một cơ sở đào tạo quy định ngưỡng được xét sau khi làm tròn, phải mô hình hóa thành chính sách khác và kiểm thử lại, không tự áp dụng cách hiểu trong bài.

### 6.3. Chuẩn hóa thang điểm phải có quy tắc

Một bài thực hành có thể được chấm trên thang 100 nhưng ngưỡng được định nghĩa trên thang 10. Không so sánh trực tiếp 49,6 với 5,00.

Nếu kế hoạch được duyệt quy định quy đổi tuyến tính thì 49,6/100 tương ứng 4,96/10. Nếu dùng rubric hoặc bảng chuyển đổi phi tuyến, phải dùng đúng bảng đó. Lưu được điểm gốc, cách chuyển đổi, phiên bản chuyển đổi và điểm đem xét.

Không mặc định mọi thành phần cùng thang chỉ vì được hiển thị trong cùng một bảng điểm.

## 7. Thiếu điểm, điểm 0, vắng thi và miễn đánh giá

### 7.1. Giá trị rỗng không phải điểm 0

Cần phân biệt ít nhất các trạng thái:

- Chưa tổ chức đánh giá.
- Đã đánh giá nhưng chưa nhập điểm.
- Đã nhập điểm nháp.
- Đã có điểm chính thức.
- Vắng đang xác minh.
- Vắng có phép, chờ bố trí đánh giá bù.
- Vắng không phép đã được xác nhận và xử lý theo chính sách.
- Được miễn hoặc được công nhận theo quyết định có thẩm quyền.

Một trường điểm rỗng có thể là bất kỳ trạng thái chưa có điểm nào. Tự chuyển rỗng thành 0 sẽ tạo kết quả không đạt giả và có thể làm sinh viên bị chặn đăng ký học phần tiếp theo.

Điểm 0 chỉ trở thành đầu vào xét ngưỡng khi đó là điểm chính thức hoặc kết quả xử lý vắng được chính sách cho phép và đã hoàn tất phê duyệt.

### 7.2. Hai tình huống vắng thi khác nhau

**Sinh viên A vắng CK có phép, đang chờ thi bù:**

- Không có điểm CK chính thức để tính kết quả.
- Kết quả lần đăng ký là chờ hoàn tất điểm.
- Thi bù được liên kết với lần đăng ký và thành phần CK theo quy định.
- Không đồng nhất thi bù do vắng có phép với thi lại vì đã không đạt.

**Sinh viên B vắng CK không phép, đã hoàn tất xử lý:**

Giả sử chính sách của cơ sở đào tạo quy định trường hợp này nhận điểm CK = 0,00. Khi quyết định đã có hiệu lực, hệ thống xét CK dưới ngưỡng và cho kết quả không đạt. Cần lưu cả sự kiện vắng và căn cứ chuyển thành điểm 0, không chỉ lưu một con số không rõ nguồn.

### 7.3. Miễn thành phần không có nghĩa đạt ngưỡng bằng một điểm tự sinh

Nếu TH được miễn theo một quyết định hợp lệ, không tự nhập TH = 10 để vượt điều kiện. Cần xác định:

- Quyết định miễn chỉ miễn tham gia hay miễn cả yêu cầu điểm sàn?
- Trọng số TH được xử lý thế nào?
- Có thành phần thay thế không?
- Điểm tổng còn được tính hay chuyển sang hình thức kết quả khác?
- Ai phê duyệt và miễn cho lần đăng ký nào?

Nếu quyết định chưa nói rõ cách xử lý, kết quả phải chờ giải quyết thay vì chia lại trọng số tùy ý.

Đối với công nhận tín chỉ, kiểm tra phạm vi theo chương trình áp dụng cho khóa, học phần được đối sánh và quyết định công nhận. Không bắt buộc điền giả các điểm QT, TH, CK của lớp nội bộ khi sinh viên thực tế không tham gia lớp đó. Việc kết quả được tính vào GPA hay chỉ tích lũy tín chỉ phụ thuộc chính sách công nhận riêng.

## 8. Thi lại, học lại và phúc khảo ảnh hưởng ngưỡng như thế nào?

### 8.1. Thi lại: thay đúng đầu vào được phép

Bổ sung riêng cho tình huống luyện tập:

- Quy chế MH-ĐG-2026.1 cho phép một lần thi lại CK trong cùng lần đăng ký khi TH đã đạt nhưng CK chưa đạt.
- QT và TH được bảo lưu trong lần đăng ký đó.
- Điểm CK chính thức của lần thi lại thay điểm CK ban đầu để tính lại kết quả, kể cả khi điểm mới thấp hơn.
- Nếu TH không đạt, sinh viên không đủ điều kiện dùng luồng thi lại CK này.

Đây chỉ là chính sách giả định; không suy ra quyền thi lại cho mọi cơ sở đào tạo.

Ví dụ REG-002 có QT = 8,00; TH = 5,00; CK lần đầu = 3,00:

```text
T lần đầu = 0,20 × 8 + 0,30 × 5 + 0,50 × 3
           = 4,60
Kết quả: không đạt, CK dưới 4,00.
```

Sau lần thi lại được phép, CK = 6,00:

```text
T tính lại = 0,20 × 8 + 0,30 × 5 + 0,50 × 6
           = 6,10
Kết quả: đạt.
```

Không lấy trung bình CK của hai lần thi; không tự lấy điểm cao nhất. Trong ví dụ này, cách chọn điểm là “lần thi lại chính thức thay thế”, đã được quy định rõ.

Điểm cũ và kết quả cũ vẫn tồn tại trong lịch sử. Kết quả hiện hành trỏ đến lần thi được chọn, phiên bản điểm và lần tính tương ứng.

### 8.2. Học lại: một lần đăng ký khác

Sinh viên có TH = 4,00 và CK = 9,00 không thể sửa việc không đạt TH chỉ bằng một lần thi lại CK theo chính sách trên. Nếu phải học lại, đó là một lần đăng ký mới ở lớp học phần khác hoặc kỳ khác.

Cần xác định lại chương trình áp dụng và phiên bản chính sách cho lần đăng ký mới, kể cả quy định chuyển tiếp. Không mặc định sinh viên học lại sẽ dùng toàn bộ quy tắc của khóa mới đang học chung lớp.

Việc bảo lưu thành phần của lần đăng ký cũ chỉ được thực hiện khi có quy định cho phép. Nếu không có, mỗi lần đăng ký có bộ điểm của chính nó. Sau đó, việc chọn kết quả nào cho tích lũy, GPA và xét tốt nghiệp là một quyết định khác với việc xét đạt từng lần đăng ký.

Học phí học lại hoặc thi lại cũng là luồng nghiệp vụ riêng. Không tự sinh hoặc hủy khoản thu chỉ vì nhãn kết quả vừa đổi.

### 8.3. Phúc khảo: sửa kết quả của cùng một lần đánh giá

REG-003 có QT = 9,00; TH = 4,96; CK = 9,00, đang không đạt do TH dưới ngưỡng.

Nếu quy chế cho phép phúc khảo TH và quyết định phúc khảo chính thức điều chỉnh TH thành 5,00:

- Không tạo một lần thi mới.
- Giữ điểm trước phúc khảo trong lịch sử.
- Lưu căn cứ, người duyệt và phiên bản điểm mới.
- Tính lại trên đúng chính sách đang áp dụng cho REG-003.
- Điểm tổng mới là 7,80 và kết quả chuyển thành đạt.

Không giả định mọi thành phần đều được phúc khảo. Một số hình thức đánh giá có thể có quy trình xem xét riêng. Trong thời gian chờ, việc giữ hiệu lực kết quả cũ hay tạm treo kết quả phải theo chính sách đã được xác định, không để lập trình viên tự quyết.

Nếu sau phúc khảo kết quả giảm xuống dưới ngưỡng, cũng phải có cơ chế cập nhật kết quả và thông báo tác động, thay vì chỉ hỗ trợ chiều tăng điểm.

## 9. Dữ liệu cần lưu để giải thích và kiểm tra lại

| Nhóm dữ liệu | Nội dung quan trọng | Mục đích |
|---|---|---|
| Phạm vi người học | Sinh viên, khóa, chương trình áp dụng | Không xét nhầm chính sách giữa các khóa |
| Phạm vi học tập | Học phần, kỳ học, lớp học phần, lần đăng ký | Không trộn điểm từ các lần học |
| Cấu trúc đánh giá | Kế hoạch đánh giá, thành phần, trọng số, thang điểm | Tái hiện công thức |
| Quy tắc ngưỡng | Giá trị ngưỡng, toán tử so sánh, điểm được so sánh, độ chính xác | Xử lý đúng các giá trị biên |
| Phiên bản chính sách | Cơ sở đào tạo, mã phiên bản, hiệu lực, phạm vi chuyển tiếp | Giải thích vì sao áp dụng quy tắc này |
| Điểm nguồn | Giá trị gốc, giá trị quy đổi, trạng thái, lần thi, phiên bản điểm | Biết đầu vào nào có hiệu lực |
| Quyết định ngoại lệ | Miễn, đánh giá bù, công nhận, điều chỉnh và phạm vi | Không thay thế ngoại lệ bằng số điểm giả |
| Kết quả tính | Tổng chính xác, tổng hiển thị, từng ngưỡng đạt/chưa đạt, lý do | Minh bạch quyết định |
| Dấu vết chốt điểm | Người thực hiện, người duyệt, thời điểm, phiên bản tính, lý do thay đổi | Kiểm soát thay đổi sau công bố |

Mỗi lần tính kết quả phải tham chiếu một tập đầu vào nhất quán. Nếu điểm TH được sửa trong khi người khác đang chốt kết quả, không được lưu một kết quả sử dụng nửa dữ liệu cũ, nửa dữ liệu mới.

Ở mức yêu cầu nghiệp vụ, cần quy định:

- Chỉ chốt khi phiên bản đầu vào vẫn là phiên bản đã kiểm tra.
- Nếu có thay đổi đồng thời, phải tính lại hoặc yêu cầu xác nhận lại.
- Gửi lại cùng một yêu cầu chốt không tạo hai kết quả hiện hành hay hai thông báo công nhận tín chỉ.
- Điểm đã công bố không bị sửa âm thầm; phải qua quy trình điều chỉnh có dấu vết.
- Chính sách đã được gắn với kết quả không tự thay đổi do một bản cấu hình mới được ban hành.

Đây là yêu cầu về tính nhất quán của hồ sơ học vụ, không bắt buộc một công nghệ triển khai cụ thể.

## 10. Vai trò, công bố và thông báo kết quả

Trong một mô hình vận hành giả định:

- **Giảng viên:** nhập điểm, kiểm tra bằng chứng và giải trình dữ liệu.
- **Đơn vị phụ trách học phần:** kiểm tra kế hoạch đánh giá, đề xuất hoặc xác nhận điều chỉnh theo thẩm quyền.
- **Phòng đào tạo/khảo thí:** quản lý phiên bản quy chế, lịch công bố và quy trình chốt kết quả.
- **Người có thẩm quyền phê duyệt:** quyết định ngoại lệ hoặc điều chỉnh sau công bố.
- **Sinh viên:** xem điểm, lý do chưa đạt, thời hạn và kênh đề nghị xem xét.

Phân quyền cụ thể phải theo cơ cấu của cơ sở đào tạo. Quyền nhập điểm không tự bao gồm quyền sửa ngưỡng hay duyệt miễn thành phần cho chính sinh viên đó.

Một thông báo kết quả hữu ích nên có:

> CS201: Không đạt do điểm thực hành 4,00 thấp hơn mức tối thiểu 5,00 theo kế hoạch AP-CS201-261-v1. Điểm tổng kết là 7,5. Xem hướng xử lý và thời hạn đề nghị xem xét trong thông báo học vụ của lớp.

Không hiển thị “không đạt” chỉ vì giá trị rỗng. Không công khai điểm cá nhân hoặc thông tin xử lý vắng cho người không có quyền xem. Trên bảng điểm cá nhân, có thể hiển thị thêm nguồn chính sách và lịch sử điều chỉnh phù hợp với quyền truy cập.

## 11. Tác động sang đăng ký học phần và tiến độ chương trình

Ngưỡng thành phần có thể làm kết quả khác với điều người dùng dự đoán khi nhìn điểm tổng. Vì vậy, các nghiệp vụ phía sau phải dùng **kết quả học vụ có hiệu lực**, không chỉ đọc điểm tổng.

### 11.1. Điều kiện tiên quyết

Giả sử chương trình CNTT-K2025-v1 quy định CS201 là học phần phải đạt trước khi đăng ký CS301.

Sinh viên có CS201 tổng 7,50 nhưng TH = 4,00 vẫn chưa đạt CS201 theo chính sách ví dụ. Không dùng điểm tổng 7,50 để mở khóa CS301.

Nếu phúc khảo hoặc thi lại làm kết quả CS201 chuyển thành đạt, hệ thống có thể cập nhật khả năng đáp ứng tiên quyết. Nhưng đáp ứng tiên quyết chỉ là một điều kiện đăng ký, không tự tạo chỗ học.

### 11.2. Trùng lịch, suất cuối và danh sách chờ

Sau khi đủ tiên quyết, yêu cầu đăng ký CS301 vẫn phải được kiểm tra:

- Đúng chương trình áp dụng cho khóa và đúng kỳ đăng ký.
- Không trùng lịch theo quy tắc áp dụng.
- Còn chỗ tại thời điểm xác nhận.
- Đúng cơ chế xét ưu tiên hoặc danh sách chờ.

Hai sinh viên cùng được cập nhật đạt sau phúc khảo có thể cùng tranh suất cuối. Việc họ đồng thời đủ điều kiện không có nghĩa cả hai đều được nhận chỗ. Quyết định giữ chỗ phải bảo đảm sĩ số không vượt giới hạn và áp dụng chính sách hàng chờ của cơ sở đào tạo.

Không ghi trạng thái “đã đăng ký CS301” ngay trong thao tác sửa điểm CS201. Hai quyết định thuộc hai quy trình nghiệp vụ khác nhau.

### 11.3. Công nhận tín chỉ và xét tốt nghiệp

Một quyết định công nhận CS201 có thể đáp ứng tiên quyết hoặc yêu cầu tín chỉ nếu chương trình CNTT-K2025-v1 chấp nhận. Cần dùng chính phạm vi công nhận đã được duyệt, không suy từ một điểm tổng ngoại trường.

Khi xét tốt nghiệp, hệ thống phải xác định kết quả học phần nào có hiệu lực, kết quả nào thay thế, học phần nào đã được công nhận và các yêu cầu khác của chương trình. Không chỉ đếm mọi lần đăng ký có điểm tổng từ 5,00 trở lên.

Nếu điểm đã công bố bị điều chỉnh làm thay đổi điều kiện tiên quyết hoặc tích lũy, cần xác định hồ sơ phụ thuộc và chuyển sang xử lý theo chính sách. Không tự xóa lớp sinh viên đang học hoặc tự hủy quyết định tốt nghiệp vì một thao tác tính lại điểm.

## 12. Những câu hỏi phải làm rõ với đơn vị đào tạo

Trước khi chốt yêu cầu, cần có câu trả lời chính thức cho các điểm sau:

1. Thành phần nào bắt buộc tham gia, thành phần nào có điểm sàn? Hai danh sách có khác nhau không?
2. Ngưỡng áp dụng ở cấp học phần, chương trình, khóa hay lớp học phần? Ai được phê duyệt khác biệt?
3. Ngưỡng dùng phép so sánh nào? Đúng bằng ngưỡng có đạt không?
4. So sánh điểm trước hay sau làm tròn? Làm tròn ở công đoạn nào và theo cách nào?
5. Mỗi thành phần dùng thang điểm nào? Nếu quy đổi, dùng công thức hoặc bảng chuyển đổi nào?
6. Khi thiếu điểm, vắng thi, vi phạm thi hoặc chưa hoàn tất phúc khảo, trạng thái chính thức là gì?
7. Thi lại, thi bù và học lại có điều kiện nào? Được thay điểm nào, chọn lần nào, có bảo lưu hay giới hạn điểm không?
8. Miễn thành phần hoặc công nhận tín chỉ có loại bỏ yêu cầu điểm sàn hay cần điều kiện thay thế?
9. Khi quy chế mới có hiệu lực, các khóa cũ, lớp đang học và lần thi lại dùng phiên bản nào?
10. Sau điều chỉnh điểm, những hồ sơ nào cần tính lại, ai được quyết định xử lý và thông báo cho ai?

Câu trả lời phải được gắn với cơ sở đào tạo và văn bản/phiên bản cụ thể. “Trường nào cũng làm vậy” không phải căn cứ đủ cho một quy tắc học vụ.

## Sản phẩm mẫu: hồ sơ kết quả REG-003 từ chốt điểm đến phúc khảo

**Bối cảnh đầu vào:** REG-003 của sinh viên thuộc CNTT-K2025-v1, học CS201 tại lớp CS201-261-01 trong HK1-2026-2027, Học viện Minh Học. Áp dụng MH-ĐG-2026.1 và AP-CS201-261-v1 như mục 4. QT = 9,00; TH = 4,96; CK = 9,00 đều đã chính thức. Quy trình giả định cho phép phúc khảo TH; quyết định hợp lệ sau đó sửa TH thành 5,00. Không có quyết định miễn hoặc công nhận tín chỉ trong ca này.

**Sản phẩm đầu ra hoàn chỉnh:** Hai phiên bản hồ sơ kết quả dưới đây là đầu ra nghiệp vụ của cùng lần đăng ký, không phải hai lần học. Các nhãn “bộ điểm 1/2” và “kết quả 1/2” chỉ là nhãn giả định để minh họa dấu vết.

| Trường hồ sơ | Kết quả 1: trước phúc khảo | Kết quả 2: sau quyết định phúc khảo có hiệu lực |
|---|---|---|
| Phạm vi đào tạo | Học viện Minh Học; CNTT-K2025-v1 | Giữ nguyên |
| Phạm vi học tập | CS201; HK1-2026-2027; CS201-261-01; REG-003 | Giữ nguyên, không sinh lần đăng ký mới |
| Chính sách và kế hoạch | MH-ĐG-2026.1; AP-CS201-261-v1 | Giữ nguyên |
| Nguồn điểm được chọn | Bộ điểm 1: QT 9,00; TH 4,96; CK 9,00 | Bộ điểm 2: QT 9,00; TH 5,00; CK 9,00 |
| Căn cứ nguồn điểm | Bảng điểm thành phần chính thức ban đầu | QT, CK kế thừa đúng nguồn; TH liên kết quyết định phúc khảo đã duyệt và điểm gốc 4,96 |
| Kiểm tra ngưỡng TH | 4,96 < 5,00: không đạt | 5,00 ≥ 5,00: đạt |
| Kiểm tra ngưỡng CK | 9,00 ≥ 4,00: đạt | 9,00 ≥ 4,00: đạt |
| Tổng chính xác | 0,20 × 9 + 0,30 × 4,96 + 0,50 × 9 = 7,788 | 0,20 × 9 + 0,30 × 5 + 0,50 × 9 = 7,80 |
| Tổng hiển thị | 7,8 | 7,8 |
| Kiểm tra ngưỡng tổng | 7,788 ≥ 5,00: đạt | 7,80 ≥ 5,00: đạt |
| Kết quả và lý do | Không đạt do TH dưới sàn; tổng đạt không bù TH | Đạt vì đủ dữ liệu và cả ba điều kiện ngưỡng đều đạt |
| Quan hệ hiệu lực sau điều chỉnh | Giữ trong lịch sử, được kết quả 2 thay thế | Kết quả hiện hành của REG-003, tham chiếu kết quả 1 và quyết định phúc khảo |
| Dấu vết bắt buộc | Người chốt/người duyệt theo phân quyền, thời điểm chốt, bộ điểm 1 | Người duyệt điều chỉnh, thời điểm quyết định có hiệu lực và thời điểm chốt lại, bộ điểm 2 |
| Công bố cho sinh viên | Nêu TH 4,96 dưới mức 5,00, kênh đề nghị xem xét | Thông báo kết quả điều chỉnh, căn cứ, điểm TH mới và hiệu lực thay thế |

**Trình tự đầu-cuối:** Xác nhận phạm vi → kiểm tra bộ điểm 1 và chốt kết quả 1 → tiếp nhận phúc khảo theo quy trình được phép → nhận quyết định có thẩm quyền → lập bộ điểm 2, kiểm tra phiên bản và tính lại → chốt kết quả 2, giữ lịch sử → công bố điều chỉnh và chuyển yêu cầu rà soát hồ sơ phụ thuộc. Bổ sung riêng cho ca mẫu: khi đang chờ quyết định phúc khảo, kết quả 1 vẫn có hiệu lực; sau khi quyết định điều chỉnh có hiệu lực thì phải tính và chốt lại theo quy trình, không lấy điểm đề nghị hoặc điểm dự kiến làm điểm chính thức. Đây là lựa chọn giả định cho vấn đề cần làm rõ ở mục 8.3, không phải quy tắc chung.

Bốn lựa chọn thiết kế cần giải thích:

1. **Tách quyết định đạt khỏi tổng hiển thị:** hai hồ sơ đều hiện 7,8 nhưng khác kết quả vì TH vượt ngưỡng chỉ ở phiên bản sau. Lưu từng phép kiểm tra giúp giải thích thay đổi.
2. **Giữ cùng REG-003 và nguồn lần đánh giá:** phúc khảo điều chỉnh điểm của lần đánh giá cũ, không tăng số lần thi. Giữ phiên bản nguồn để không vô tình lấy TH của lần học lại khác.
3. **Khóa phạm vi chính sách vào hồ sơ:** dùng MH-ĐG-2026.1 đã áp dụng cho REG-003, không lấy cấu hình mới ở ngày xử lý phúc khảo. Chỉ thay chính sách hồi tố khi có căn cứ riêng được duyệt.
4. **Tách rà soát tiên quyết khỏi cấp chỗ học:** nếu CS201 là tiên quyết được CNTT-K2025-v1 chấp nhận, kết quả 2 có thể cập nhật điều kiện này. Đăng ký CS301 vẫn xét kỳ đăng ký, trùng lịch, suất cuối và thứ tự danh sách chờ.

**Nhánh biên:** Nếu người chốt đã kiểm tra bộ điểm 1 nhưng quyết định phúc khảo có hiệu lực trước khi chốt xong, không công bố kết quả từ bộ điểm lỗi thời. Đọc lại bộ điểm 2, tính lại và duyệt theo đúng thẩm quyền; yêu cầu chốt gửi lặp không được tạo hai kết quả hiện hành. Nếu quyết định chỉ nói “được xem xét lại” mà chưa có điểm chính thức, chưa lập bộ điểm 2.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ so tổng với 5,00 để kết luận đạt | Bỏ qua cửa kiểm tra thành phần; QT 9, TH 4, CK 9 có tổng 7,50 bị công nhận sai | Sai: tổng cao nên đạt → Đúng: kiểm tra TH ≥ 5,00, CK ≥ 4,00 và T ≥ 5,00 đồng thời |
| Dùng TH hiển thị 5,0 thay điểm 4,96 | Làm tròn trước phép so sánh, xóa khác biệt ngay dưới ngưỡng | Dùng TH chính thức 4,96 để xét; giải thích đủ hai chữ số và chỉ làm tròn ở bước hiển thị được duyệt |
| Đổi CK rỗng thành 0 khi vắng có phép | Trộn thiếu dữ liệu với điểm đã chốt, có thể chặn tiên quyết sai | Ghi trạng thái chờ thi bù, liên kết hồ sơ vắng và lần đánh giá bù; chỉ tính khi đủ căn cứ |
| Áp ngưỡng TH mới cho mọi khóa đang chung lớp | Không xét chương trình theo khóa và chuyển tiếp, làm thay đổi kết quả lịch sử | Gắn cơ sở, chương trình, phiên bản quy chế và kế hoạch vào từng lần đăng ký; tách phạm vi hồi tố được duyệt |
| Lấy TH lần học cũ ghép CK lần đăng ký mới hoặc ghi phúc khảo thành thi lại | Đồng nhất lần đăng ký với lần thi; sai điều kiện bảo lưu và số lần thi | Thi lại chọn đúng lần thi trong REG được phép; học lại có REG mới; phúc khảo lưu phiên bản điểm của cùng lần đánh giá |
| Gán TH = 10 cho người được miễn hoặc công nhận tín chỉ | Quyết định ngoại lệ bị biến thành điểm giả, làm sai tổng và tích lũy | Lưu quyết định cùng phạm vi miễn/công nhận, cách xử lý trọng số/GPA; thiếu nội dung thì chờ giải quyết, không tự chia lại |
| Vừa sửa điểm vừa tự đăng ký lớp tiếp theo | Đánh đồng đạt tiên quyết với có suất học; hai người có thể cùng nhận suất cuối | Chỉ cập nhật căn cứ xét tiên quyết; yêu cầu đăng ký riêng phải kiểm tra trùng lịch, sĩ số và danh sách chờ tại lúc xác nhận |

## Bài thực hành

Dùng nguyên bộ chính sách giả định ở mục 4; bài 5 dùng thêm quy tắc thi lại CK ở mục 8.1. Sáu bài độc lập, giữ nhãn ca A–F của bộ dữ liệu để tiện đối chiếu; không cộng dồn điểm hay lịch sử giữa các ca. Thứ tự đi từ xét ngưỡng cơ bản, biên làm tròn đến hồ sơ ngoại lệ và tác động liên nghiệp vụ.

1. **Bài 1 — Ca B, đúng bằng ngưỡng:** QT = 0,00; TH = 5,00; CK = 7,00. Tất cả điểm đã chính thức. Lập một dòng hồ sơ kết quả, chứng minh việc QT = 0 có tự làm trượt học phần hay không.
2. **Bài 2 — Ca A, tổng cao nhưng hụt điểm sàn:** QT = 8,00; TH = 4,99; CK = 8,00. Tất cả điểm đã chính thức. Tính kết quả và viết câu giải thích cho sinh viên, thể hiện đủ độ chính xác để không gây hiểu nhầm.
3. **Bài 3 — Ca F, biên tổng kết:** QT = 0,00; TH = 5,00; CK = 6,98. Tất cả điểm đã chính thức. So sánh kết quả dùng tổng chính xác với cách làm sai dùng tổng hiển thị; chỉ ra điều kiện không đạt.
4. **Bài 4 — Ca C, vắng có phép:** QT = 9,00; TH = 6,00; CK chưa có do vắng có phép, đang chờ thi bù. Đề xuất trạng thái hiện hành, dữ liệu còn thiếu và hồ sơ cần liên kết trước khi được chốt; không tự đặt điểm CK.
5. **Bài 5 — Ca D, thi lại được phép:** QT = 8,00; TH = 5,00; CK lần đầu = 3,00; CK thi lại = 4,00. Cả lần thi lại và việc thay thế điểm đã được chốt. Lập kết quả trước/sau, chỉ ra điểm CK được chọn và những liên kết phải giữ để không tạo lần đăng ký mới.
6. **Bài 6 — Ca E, phúc khảo và suất cuối:** QT = 9,00; TH ban đầu = 4,96; CK = 9,00. Quyết định phúc khảo hợp lệ sửa TH thành 5,00 và đã có hiệu lực. Lập kết quả trước/sau, mô tả dấu vết điều chỉnh. CS201 là tiên quyết của CS301 theo CNTT-K2025-v1 và lớp CS301 chỉ còn một suất: nêu vì sao kết quả đạt mới chưa đủ để tự động đưa sinh viên vào lớp.

Đầu ra chung cho mỗi bài:

1. Đã đủ căn cứ chốt kết quả chưa?
2. Điểm nào được chọn và có thành phần nào không đạt ngưỡng?
3. Điểm tổng chính xác, điểm hiển thị và kết quả học phần là gì?
4. Cần lưu lý do và liên kết hồ sơ nào?

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

Mọi hồ sơ dưới đây cùng tham chiếu chương trình, lớp, kỳ học, quy chế và kế hoạch đánh giá của mục 4, đồng thời cần dấu vết chốt theo phân quyền. Không suy ra điểm chữ hoặc GPA từ các tổng này.

| Bài / ca | Đủ căn cứ và điểm được chọn | Tổng chính xác → hiển thị | Kết quả, giải thích và hồ sơ liên kết |
|---|---|---|---|
| 1 / B | Đủ; QT 0,00; TH 5,00; CK 7,00 | 0 + 1,50 + 3,50 = 5,00 → 5,0 | Đạt: TH, CK và tổng đều đạt; QT không có sàn riêng. Lưu ba điểm chính thức và kết quả từng phép kiểm tra, không tự thêm quy tắc QT > 0 |
| 2 / A | Đủ; QT 8,00; TH 4,99; CK 8,00 | 1,60 + 1,497 + 4,00 = 7,097 → 7,1 | Không đạt vì TH 4,99 < 5,00; tổng cao không bù được sàn. Thông báo đúng hai giá trị này và lưu lý do cùng nguồn TH chính thức |
| 3 / F | Đủ; QT 0,00; TH 5,00; CK 6,98 | 0 + 1,50 + 3,49 = 4,99 → 5,0 | Không đạt do tổng chính xác < 5,00 dù hai sàn thành phần đều đạt. Lưu cả tổng tính và tổng hiển thị; so 5,0 hiển thị với 5,00 sẽ cho kết quả đạt sai |
| 4 / C | Chưa đủ; QT 9,00 và TH 6,00 có hiệu lực, CK chưa có | Chưa có tổng chính thức; không công bố tổng dự kiến như điểm cuối cùng | Chờ hoàn tất điểm CK; không nhập CK = 0. Liên kết quyết định vắng có phép, lần đăng ký, thành phần CK và lịch/lần đánh giá bù; chờ điểm bù chính thức để tính |
| 5 / D | Đủ; QT 8,00; TH 5,00; chọn CK thi lại 4,00 thay 3,00 | Trước: 4,60 → 4,6; sau: 5,10 → 5,1 | Trước không đạt do CK dưới sàn và tổng dưới 5; sau đạt vì CK bằng sàn và tổng đủ. Giữ hai lần thi CK trong cùng REG, căn cứ đủ điều kiện thi lại, quyết định thay điểm và hai phiên bản kết quả |
| 6 / E | Đủ sau quyết định; QT 9,00; TH chính thức mới 5,00; CK 9,00 | Trước: 7,788 → 7,8; sau: 7,80 → 7,8 | Trước không đạt TH; sau đạt vì TH đúng bằng sàn. Lưu TH cũ/mới, cùng lần đánh giá, quyết định phúc khảo, người duyệt và quan hệ thay thế kết quả; không tăng số lần thi |

Lưu ý đối chiếu:

- Ca A không được làm tròn TH thành 5,00 để vượt điểm sàn.
- Ca C không được tự nhập CK = 0,00. Cần theo dõi hồ sơ vắng có phép và lịch/phiên đánh giá bù.
- Ca D giữ được CK lần đầu trong lịch sử nhưng không dùng nó trong tổng hiện hành.
- Ca E phải liên kết điểm mới với quyết định phúc khảo và giữ cùng chính sách áp dụng. Đủ tiên quyết cho CS301 không bỏ qua trùng lịch, sĩ số, kỳ đăng ký hoặc hàng chờ.
- Ca F minh họa trường hợp mọi điểm sàn thành phần đều đạt nhưng điểm tổng vẫn chưa đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “bắt buộc tham gia” và “có điểm sàn” cần hai thuộc tính nghiệp vụ riêng?
2. Một lớp học phần có sinh viên thuộc hai khóa khác nhau. Có thể lấy cùng ngưỡng cho cả lớp chỉ vì học chung giảng viên không? Cần kiểm tra những căn cứ nào?
3. Khi một điểm chính thức dưới ngưỡng nhưng một điểm khác còn nháp, kết quả cuối cùng theo chính sách ví dụ là gì? Có thể đưa cảnh báo nào?
4. Thi lại, học lại và phúc khảo khác nhau thế nào về lần đăng ký, lần thi và phiên bản điểm?
5. Vì sao miễn TH hoặc công nhận tín chỉ không nên được biểu diễn bằng TH = 10? Quyết định còn cần nói rõ điều gì?
6. Điều gì phải xảy ra nếu điểm nguồn thay đổi sau khi người duyệt kiểm tra nhưng trước khi chốt kết quả? Vì sao cần bảo vệ cả yêu cầu gửi lặp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tham gia là yêu cầu về hoạt động; sàn là yêu cầu về kết quả. Người học có thể đã dự thi nhưng điểm vẫn thấp, hoặc có thành phần buộc tham gia mà không có sàn riêng; gộp chúng sẽ bỏ sót một điều kiện hoặc tự tạo điều kiện không được duyệt.
2. Không được suy từ giảng viên hay lớp chung. Kiểm tra cơ sở đào tạo, chương trình áp dụng cho từng khóa, quy chế, kế hoạch đánh giá và chuyển tiếp; chỉ dùng chung khi các căn cứ này xác nhận cùng quy tắc, vì ngưỡng là điều kiện học vụ chứ không là tùy chọn của người nhập điểm.
3. Vẫn chờ hoàn tất điểm theo ví dụ; có thể cảnh báo đã có thành phần dưới sàn. Điểm nháp chưa đủ hiệu lực để chốt, nên cảnh báo không được biến thành quyết định không đạt cuối cùng.
4. Thi lại có lần thi khác trong cùng lần đăng ký nếu được phép; học lại tạo lần đăng ký mới với chính sách/bảo lưu cần xác định lại; phúc khảo tạo phiên bản điểm điều chỉnh của cùng lần đánh giá, không phải thêm lần thi. Phân biệt như vậy ngăn việc chọn sai nguồn và đếm sai số lần thi.
5. Điểm 10 giả có thể nâng tổng và làm sai GPA dù quyết định không hề cấp điểm đó. Cần rõ phạm vi miễn tham gia hay miễn sàn, xử lý trọng số/thành phần thay thế, cách tích lũy và GPA, chương trình được công nhận cùng thẩm quyền; nội dung chưa đủ thì chờ xử lý chứ không tự phân bổ lại.
6. Phải đọc lại đầu vào, tính lại và xác nhận theo quy trình khi phiên bản không còn nhất quán; không chốt số liệu cũ. Yêu cầu lặp cũng không được tạo thêm kết quả hiện hành hoặc thông báo trùng, vì một quyết định học vụ cần một hiệu lực rõ ràng và dấu vết kiểm tra được.

</details>

## Checklist nghiệm thu

Một thiết kế đã diễn đạt rõ khi có thể trả lời và kiểm chứng được:

- [ ] Tách điều kiện tham gia, điểm sàn thành phần, ngưỡng tổng và kết quả học phần.
- [ ] Gắn quy tắc với đúng cơ sở đào tạo, chương trình theo khóa và phiên bản chính sách.
- [ ] Xác định đúng học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
- [ ] Nêu rõ thang điểm, phép so sánh, thời điểm làm tròn và cách chọn điểm có hiệu lực.
- [ ] Kiểm tra TH 4,96 và TH 5,00 cho hai kết quả khác nhau; tổng 4,99 hiển thị 5,0 vẫn không đạt theo chính sách ví dụ.
- [ ] Không chuyển điểm rỗng thành 0 hoặc miễn đánh giá thành điểm giả.
- [ ] Có kết quả và lý do riêng cho thiếu điểm, không đạt thành phần, không đạt tổng.
- [ ] Đối chiếu hồ sơ thi bù/thi lại với đúng lần đăng ký; học lại có lần đăng ký riêng; phúc khảo chỉ đổi phiên bản điểm; công nhận có quyết định riêng.
- [ ] Tái hiện được kết quả trước/sau điều chỉnh từ lịch sử và căn cứ phê duyệt; thay đổi đầu vào đồng thời buộc tính lại, gửi lặp không sinh thêm kết quả hiện hành.
- [ ] Không tự thay đổi đăng ký học, học phí hay hồ sơ tốt nghiệp ngoài phạm vi quyết định được phép.

**Ý chính:** Điểm tối thiểu của thành phần bắt buộc là một điều kiện công nhận kết quả độc lập. Muốn xét đúng, phải dùng đúng phiên bản chính sách, đúng đầu vào của lần đăng ký và đúng trạng thái điểm; điểm tổng cao không tự xóa được một điều kiện chưa đạt.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu phần đánh giá kết quả học tập, công nhận kết quả và trách nhiệm cụ thể hóa quy chế tại cơ sở đào tạo; khi áp dụng phải kiểm tra văn bản sửa đổi cùng quy chế trường có hiệu lực. Cổng chính thức: [Bộ GDĐT](https://moet.gov.vn/).
2. **ENQA — Standards and Guidelines for Quality Assurance in the European Higher Education Area, ESG 2015, tiêu chuẩn 1.3.** Tra cứu nguyên tắc công khai tiêu chí đánh giá, chấm điểm và quy trình xem xét kết quả để rà soát tính minh bạch của ngưỡng thành phần. Nguồn chính thức: [ENQA](https://www.enqa.eu/).
3. **European Commission — ECTS Users’ Guide 2015.** Tra cứu quan hệ giữa đánh giá, kết quả học tập, cấp tín chỉ và công nhận để phân biệt đạt trong một lần học với công nhận tín chỉ. Cổng giáo dục chính thức: [European Education Area](https://education.ec.europa.eu/).

Các nguồn trên dùng để tra cứu khung đào tạo và bảo đảm chất lượng; không nguồn nào ở đây được viện dẫn để ấn định TH ≥ 5,00, CK ≥ 4,00 hoặc quyền thi lại trong ví dụ. Các điều kiện đó thuộc chính sách giả định MH-ĐG-2026.1, phải được thay bằng quy định đã phê duyệt của cơ sở triển khai.
