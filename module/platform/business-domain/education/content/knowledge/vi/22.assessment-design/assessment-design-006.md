# Quy tắc làm tròn tại từng bước tính điểm

> **Trọng tâm bài học:** Xác định điểm đặt, độ chính xác và phương pháp làm tròn trong chuỗi từ điểm gốc đến tổng kết học phần và GPA. **Nguyên tắc cốt lõi:** Mỗi phép làm tròn và mỗi ngưỡng xét đạt phải gắn với đúng giá trị đầu vào, đúng cơ sở đào tạo và phiên bản chính sách áp dụng cho khóa; định dạng hiển thị không được tự thay đổi kết quả học vụ.

## Mục tiêu học tập

- Phân biệt điểm gốc, điểm chuẩn hóa, giá trị trung gian, điểm chính thức và giá trị hiển thị.
- Mô tả chuỗi làm tròn có đủ điểm đặt, số chữ số, phương pháp và giá trị dùng để xét ngưỡng.
- Tính và đối chiếu tổng kết, điểm chữ và GPA trong các ca sát ranh giới, không thêm bước làm tròn ngoài chính sách.
- Thiết kế dấu vết tính điểm để tái lập kết quả theo cơ sở, khóa, chương trình, lần đăng ký và lần thi.
- Kiểm chứng tác động của phúc khảo, thi lại, học lại và công nhận tín chỉ mà không tự thay đổi quyền đăng ký lớp.

## 1. Vì sao thứ tự làm tròn là một quy tắc học vụ?

Trong quản lý đào tạo, cùng dữ liệu chấm bài và cùng trọng số vẫn có thể tạo ra hai kết quả đạt hoặc không đạt khác nhau nếu làm tròn ở những bước khác nhau. Chênh lệch này còn ảnh hưởng đến điều kiện tiên quyết, học lại, điểm trung bình và xét tốt nghiệp.

Ví dụ, điểm quá trình là **4,46**, điểm thi là **5,26**, với trọng số tương ứng **40%** và **60%**:

- Giữ nguyên điểm thành phần: `4,46 × 0,4 + 5,26 × 0,6 = 4,94`; làm tròn một chữ số thập phân được **4,9**.
- Làm tròn từng thành phần trước: `4,5 × 0,4 + 5,3 × 0,6 = 4,98`; làm tròn một chữ số thập phân được **5,0**.

Nếu quy chế quy định xét đạt theo điểm tổng kết chính thức từ 5,0, hai cách tính đưa ra quyết định khác nhau. Không thể giải quyết bằng câu “hệ thống nào cũng làm tròn một chữ số”; cần chỉ rõ **làm tròn giá trị nào, ở bước nào, theo cách nào và trước hay sau khi xét điều kiện**.

Bài này tập trung vào chuỗi tính điểm trong nghiệp vụ giáo dục và đào tạo, không trình bày lại kỹ thuật BA cơ bản. Các cơ sở đào tạo có thể sử dụng quy tắc khác nhau. Toàn bộ tên cơ sở, mã chính sách và ngưỡng điểm dưới đây là **dữ liệu giả định để học**, không phải quy định chung hay quy chế đang có hiệu lực của một trường thực tế.

## 2. Xác định đúng đối tượng mang điểm

Trước khi xác định cách làm tròn, cần biết đang tính kết quả cho đối tượng nào.

| Đối tượng | Ý nghĩa trong chuỗi tính điểm |
|---|---|
| Học phần | Đơn vị kiến thức có mã, số tín chỉ và vị trí trong chương trình; không đồng nhất với một lớp được mở |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có nhóm sinh viên, giảng viên và cấu hình đánh giá được phê duyệt |
| Kỳ học | Khoảng tổ chức đào tạo dùng để tập hợp kết quả, tính trung bình kỳ và áp dụng một số mốc học vụ |
| Lần đăng ký | Quan hệ cụ thể giữa sinh viên và lớp học phần; học lại ở kỳ khác tạo lần đăng ký khác |
| Lần thi | Một sự kiện dự thi gắn với lần đăng ký; lần thi bổ sung hoặc thi lại không tự động là lần đăng ký học lại |
| Phiên bản kết quả | Kết quả được tính tại một thời điểm từ dữ liệu và chính sách xác định; phúc khảo có thể sinh phiên bản mới của cùng lần thi |

Không được lấy điểm thi lần hai làm “điểm học phần thứ hai”, hoặc cộng cả lần đăng ký cũ và lần học lại vào số tín chỉ tích lũy khi quy chế chỉ cho công nhận một kết quả.

Một kết quả có thể truy xuất được tối thiểu phải gắn với:

- Cơ sở đào tạo và đơn vị áp dụng.
- Sinh viên, khóa tuyển sinh và phiên bản chương trình áp dụng cho sinh viên.
- Học phần, lớp học phần, kỳ học và lần đăng ký.
- Lần thi hoặc các lần thi được chọn theo quy tắc xử lý thi lại.
- Phiên bản đề cương đánh giá, phiên bản chính sách tính điểm.
- Phiên bản dữ liệu đầu vào và thời điểm phê duyệt kết quả.

Chỉ có mã học phần và ngày tính là chưa đủ để xác định một thuật toán đúng.

## 3. Phân biệt năm loại giá trị

### 3.1. Điểm gốc

Là giá trị nhận từ hoạt động chấm, chẳng hạn 59 điểm trên tổng 80 điểm, hoặc 5,26 trên thang 10. Cần giữ cả thang điểm và độ chính xác mà nguồn chấm cung cấp.

Điểm gốc không được thay thế bằng giá trị đã rút gọn trên màn hình. Nếu một biểu mẫu chỉ hiển thị một chữ số thập phân thì đó chưa chắc là giới hạn độ chính xác của điểm được chấm.

### 3.2. Điểm chuẩn hóa

Là điểm sau khi đưa về thang chung:

```text
Điểm chuẩn hóa = Điểm đạt được / Điểm tối đa × Thang đích
59 / 80 × 10 = 7,375
```

Việc chuẩn hóa và việc làm tròn là hai quyết định riêng. Cơ sở có thể quy định chuẩn hóa rồi làm tròn ngay, hoặc giữ giá trị để tổng hợp sau. Nếu phép chia tạo số thập phân vô hạn, cần giữ biểu thức phân số chính xác hoặc quy định độ chính xác tính nội bộ đủ rõ; không mặc nhiên coi ba chữ số đầu là toàn bộ giá trị.

### 3.3. Giá trị trung gian

Bao gồm điểm nhóm bài, điểm sau nhân trọng số, tổng có trọng số và tổng điểm quy đổi theo tín chỉ. Đây là những đầu vào của bước sau, không nhất thiết là điểm chính thức được công bố.

### 3.4. Điểm chính thức

Là giá trị sau các bước được quy chế cho phép và được phê duyệt để sử dụng vào nghiệp vụ. Có thể tồn tại điểm tổng kết thang 10, điểm chữ và điểm quy đổi thang 4; chúng phải có quan hệ chuyển đổi được xác định.

### 3.5. Giá trị hiển thị

Là cách trình bày một giá trị. Ví dụ, 7,375 được hiển thị là 7,38 để dễ đọc, trong khi phép tính sau vẫn dùng 7,375 nếu chính sách yêu cầu giữ nguyên.

Hai việc cần tách bạch:

- **Định dạng hiển thị:** không làm thay đổi đầu vào tính toán.
- **Làm tròn nghiệp vụ:** tạo giá trị chính thức hoặc trung gian mới được sử dụng tiếp.

Báo cáo và màn hình phải ghi rõ nhãn nếu cùng xuất hiện “điểm chưa làm tròn” và “điểm chính thức”. Không dùng một trường duy nhất rồi ghi đè liên tục qua các bước.

## 4. Một quy tắc làm tròn đầy đủ cần những gì?

Một mô tả có thể thực hiện được cần trả lời các câu hỏi sau.

| Thuộc tính | Câu hỏi cần được trả lời |
|---|---|
| Phạm vi | Áp dụng cho cơ sở, chương trình, khóa, lớp học phần và loại đánh giá nào? |
| Phiên bản | Mã chính sách nào? Hiệu lực và điều khoản chuyển tiếp ra sao? |
| Điểm đặt | Làm tròn điểm bài, điểm nhóm, điểm thi, tổng học phần hay GPA? |
| Đầu vào | Dùng điểm gốc, điểm chính thức của bước trước hay giá trị hiển thị? |
| Thang và đơn vị | Thang 10, thang 100, thang 4; trọng số ở dạng phần trăm hay tỷ lệ? |
| Số chữ số | Giữ mấy chữ số sau dấu thập phân? |
| Phương pháp | Gần nhất với nửa làm tăng, nửa về chẵn, cắt bỏ hay quy tắc khác? |
| Thời điểm | Trước hay sau nhân trọng số, chuyển điểm chữ và xét ngưỡng? |
| Dữ liệu đặc biệt | Vắng thi, miễn, thiếu điểm, điểm hủy hoặc chờ phúc khảo xử lý thế nào? |
| Quyền điều chỉnh | Ai được phê duyệt sửa điểm, sửa cấu hình hoặc tính lại? |

“Làm tròn theo toán học” là một mô tả chưa đủ rõ, nhất là tại trường hợp đúng giữa hai mức.

### 4.1. Các cách xử lý phần lẻ thường bị nhầm

Với điểm không âm, khi giữ một chữ số thập phân:

| Giá trị | Gần nhất, nửa làm tăng — HALF_UP | Gần nhất, nửa về chẵn — HALF_EVEN | Cắt bỏ phần sau chữ số giữ lại |
|---|---:|---:|---:|
| 7,24 | 7,2 | 7,2 | 7,2 |
| 7,25 | 7,3 | 7,2 | 7,2 |
| 7,35 | 7,4 | 7,4 | 7,3 |
| 6,49 | 6,5 | 6,5 | 6,4 |

HALF_EVEN chọn mức có chữ số cuối được giữ là số chẵn khi giá trị nằm đúng giữa hai mức. HALF_UP trong bảng chọn mức cao hơn tại điểm giữa vì toàn bộ ví dụ là số không âm.

Cắt bỏ không phải một tên khác của HALF_UP. Cũng không được tự hiểu “làm tròn lên” là HALF_UP: làm tròn luôn lên theo bước 0,1 có thể biến 7,21 thành 7,3, trong khi HALF_UP cho 7,2.

Các ví dụ này không xác lập cách xử lý điểm âm. Đối với thang điểm 0–10, đầu vào âm cần được báo không hợp lệ trước khi tính, thay vì cố làm tròn.

### 4.2. Làm tròn hai lần có thể đổi kết quả

Với HALF_UP:

```text
Làm tròn trực tiếp:       6,449 → một chữ số → 6,4
Làm tròn qua bước đệm:    6,449 → hai chữ số → 6,45 → một chữ số → 6,5
```

Bước “giữ hai chữ số cho gọn” đã làm thay đổi kết quả. Chỉ dùng bước đệm nếu chính sách thực sự yêu cầu nó; không thêm vì bảng tính, tệp xuất hoặc giao diện đang có sẵn định dạng hai chữ số.

## 5. Chính sách minh họa có phạm vi xác định

Dùng bối cảnh giả định sau để theo dõi toàn bộ chuỗi.

| Thuộc tính | Giá trị minh họa |
|---|---|
| Cơ sở đào tạo | Học viện Minh An, cơ sở MA |
| Khóa và chương trình | K26, CT-CNTT-K26-v1 |
| Kỳ học | HK1-2026 |
| Học phần / lớp học phần | CSDL / CSDL-01 |
| Lần đăng ký / lần thi đang chọn | DK-001 / THI-001 |
| Chính sách tính điểm | MA-DIEM-K26-v1 |
| Đề cương đánh giá | CSDL-DG-v1 |

Chính sách MA-DIEM-K26-v1 trong ví dụ quy định:

1. Điểm quá trình và điểm thi đã được chấm trên thang 10, nhận tối đa hai chữ số thập phân.
2. Quá trình chiếm 40%, thi chiếm 60%; tổng trọng số phải bằng 100%.
3. Không làm tròn lại điểm thành phần, tích có trọng số hoặc tổng trước bước kết luận.
4. Điểm tổng kết chính thức là tổng có trọng số được làm tròn **một chữ số**, phương pháp **HALF_UP**.
5. Đạt học phần khi đồng thời thỏa mãn:
   - Điểm tổng kết chính thức từ 5,0.
   - Điểm thi gốc của lần thi được chọn từ 3,0.
6. Điểm chữ và điểm quy đổi được xác định từ điểm tổng kết chính thức, sau khi kiểm tra điều kiện điểm thi.
7. Điểm trung bình dùng điểm quy đổi chính thức và số tín chỉ được phép tính; chỉ làm tròn trung bình đến **hai chữ số**, HALF_UP, sau phép chia cuối.
8. Đầu vào còn thiếu hoặc chưa được chốt không được tự thay bằng 0 để công bố kết quả.

Bảng chuyển đổi giả định của chính sách:

| Điều kiện | Điểm chữ | Điểm quy đổi |
|---|---|---:|
| Điểm thi gốc dưới 3,0, hoặc tổng kết chính thức dưới 5,0 | F | 0 |
| Điểm thi gốc từ 3,0 và tổng kết từ 5,0 đến dưới 5,5 | D | 1 |
| Điểm thi gốc từ 3,0 và tổng kết từ 5,5 đến dưới 7,0 | C | 2 |
| Điểm thi gốc từ 3,0 và tổng kết từ 7,0 đến dưới 8,5 | B | 3 |
| Điểm thi gốc từ 3,0 và tổng kết từ 8,5 đến 10,0 | A | 4 |

Không suy bảng này từ thông lệ hoặc sao chép sang khóa khác. Trong dữ liệu thực tế, bảng chuyển đổi, điều kiện điểm thi, cách chọn lần học và việc xét GPA đều phải lấy từ hồ sơ chính sách của cơ sở liên quan.

## 6. Chuỗi tính và điểm đặt làm tròn

```mermaid
flowchart TD
    A[Điểm gốc và trạng thái đánh giá] --> B[Kiểm tra hợp lệ và xác định chính sách]
    B --> C[Chọn lần thi và chuẩn hóa nếu cần]
    C --> D[Tính điểm nhóm theo đề cương]
    D --> E[Nhân trọng số và cộng]
    E --> F[Làm tròn tổng kết theo chính sách]
    C --> G[Kiểm tra ngưỡng điểm thi gốc]
    F --> H[Xác định đạt và điểm chữ]
    G --> H
    H --> I[Chuyển sang điểm quy đổi]
    I --> J[Chọn kết quả được tính trung bình]
    J --> K[Cộng theo tín chỉ rồi chia]
    K --> L[Làm tròn điểm trung bình]
```

Đây là cấu trúc nghiệp vụ minh họa. Nếu một cơ sở quy định làm tròn điểm nhóm trước khi tổng hợp, cần biểu diễn bước đó như một nút chính sách rõ ràng, không giấu trong thao tác lưu dữ liệu.

### 6.1. Kiểm tra hợp lệ trước phép tính

Các điều kiện cơ bản:

- Điểm nằm trong thang cho phép; 10,001 trên thang 10 là không hợp lệ, dù làm tròn có thể thành 10,0.
- Điểm đạt được không vượt điểm tối đa; mẫu số chuẩn hóa lớn hơn 0.
- Tổng trọng số đúng 100%; cấu hình 99,99% không được tự sửa thành 100%.
- Đủ thành phần bắt buộc hoặc có quyết định miễn/thay thế hợp lệ.
- Điểm thuộc đúng sinh viên, lần đăng ký và lần thi được chọn.
- Các bản ghi dùng trong một phép tính thuộc các phiên bản dữ liệu được chốt nhất quán.

Một thành phần bị miễn cần quy tắc riêng: có thể thay bằng đánh giá khác hoặc phân bổ lại trọng số theo chính sách. Không tự chia lại cho tổng trọng số của những cột đang có điểm.

### 6.2. Điểm nhóm và điểm thành phần

Nếu điểm quá trình gồm nhiều bài, phải quy định cả cách tổng hợp bên trong nhóm:

```text
Điểm quá trình = tổng của các điểm bài nhân trọng số nội bộ
Tổng kết       = điểm quá trình × 40% + điểm thi × 60%
```

Cần biết trọng số bài là tỷ lệ **trong nhóm quá trình** hay tỷ lệ **trên toàn học phần**. Một bài chiếm 25% của nhóm quá trình có đóng góp 10% vào toàn học phần khi nhóm quá trình chiếm 40%.

Nếu điểm quá trình chính thức bắt buộc được làm tròn trước khi chuyển sang bước tổng kết, giá trị đó là đầu vào hợp lệ. Nếu quy chế không có bước ấy, việc rút gọn chỉ để hiển thị không tạo quyền thay đổi đầu vào. Không có quy tắc “càng ít làm tròn càng luôn đúng”; điều đúng là thực hiện đúng chuỗi đã được phê duyệt.

### 6.3. Nhân trọng số và cộng

Trọng số 40% tương đương tỷ lệ 0,4. Không được nhân với 40 rồi quên chia cho 100, hoặc dùng lại điểm đã nhân trọng số như thể còn là điểm thang 10.

Với chính sách minh họa, các tích giữ nguyên độ chính xác:

| Bước | Phép tính | Giá trị dùng tiếp | Làm tròn nghiệp vụ? |
|---|---|---:|---|
| Quá trình | Nhận điểm chính thức của thành phần | 4,46 | Không làm tròn lại |
| Thi | Nhận điểm của THI-001 | 5,26 | Không làm tròn lại |
| Đóng góp quá trình | 4,46 × 0,4 | 1,784 | Không |
| Đóng góp thi | 5,26 × 0,6 | 3,156 | Không |
| Tổng trước làm tròn | 1,784 + 3,156 | 4,94 | Không |
| Tổng kết chính thức | HALF_UP đến một chữ số | 4,9 | Có |
| Điều kiện thi | 5,26 ≥ 3,0 | Thỏa mãn | Không làm tròn để xét |
| Kết luận | 4,9 < 5,0 | Không đạt, F, quy đổi 0 | Không |

Nếu màn hình đóng góp chỉ hiện 1,78 và 3,16, tổng tính vẫn phải dựa trên 1,784 và 3,156. Trong những bộ số khác, cộng hai giá trị hiển thị có thể lệch với tổng chính thức; nên cho người dùng xem chi tiết phép tính thay vì âm thầm sửa tổng cho khớp giao diện.

### 6.4. Xét ngưỡng và chuyển điểm chữ

Mỗi điều kiện cần chỉ rõ giá trị so sánh:

```text
Đạt tổng kết:       so sánh FinalOfficial với 5,0
Đạt điểm thi tối thiểu: so sánh ExamRaw với 3,0
```

Xét một ca độc lập: điểm quá trình 8,00, điểm thi 2,96.

```text
Tổng trước làm tròn = 8,00 × 0,4 + 2,96 × 0,6
                    = 3,2 + 1,776 = 4,976
Tổng kết chính thức = 5,0
Điểm thi gốc        = 2,96 < 3,0
Kết luận            = không đạt; điểm chữ F; điểm quy đổi 0
```

Điểm thi hiển thị 3,0 trên một màn hình chỉ có một chữ số không làm sinh viên đạt điều kiện thi tối thiểu. Tổng kết chính thức 5,0 vẫn được giữ để giải thích phép tính; không tự giảm xuống 4,9 để “biểu diễn trượt”.

Ở cơ sở khác, điều kiện có thể so sánh với điểm thi chính thức sau làm tròn. Khi đó kết quả có thể khác và phải được chứng minh bằng phiên bản chính sách tương ứng.

Không cộng trung bình các điểm chữ. Không làm tròn GPA rồi suy ngược điểm chữ từng học phần. Thứ tự chuyển đổi là một phần của chính sách.

## 7. Làm tròn điểm trung bình học kỳ và tích lũy

Một công thức phổ biến về cấu trúc là:

```text
Điểm trung bình trước làm tròn
  = Tổng(số tín chỉ được tính × điểm quy đổi chính thức)
    / Tổng(số tín chỉ được tính)
```

Công thức này chỉ có ý nghĩa sau khi xác định đúng tập kết quả được tính.

### 7.1. Chọn tập kết quả trước khi chia

Cần có quy tắc cho:

- Kết quả không đạt có tính vào GPA học kỳ hay không.
- Học lại: lấy lần đầu, lần gần nhất, điểm cao nhất hay quy tắc thay thế khác.
- Thi lại trong cùng lần đăng ký: chọn kết quả nào, có giới hạn điểm được công nhận hay không.
- Học phần tương đương trong phiên bản chương trình của khóa.
- Tín chỉ được công nhận từ nơi khác có điểm quy đổi hay chỉ ghi nhận hoàn thành.
- Học phần đánh giá đạt/không đạt, miễn học hoặc không tính trung bình.
- Sự khác nhau giữa tập tính GPA kỳ, GPA tích lũy và số tín chỉ tích lũy.

Việc giữ điểm lịch sử không đồng nghĩa với việc đưa tất cả bản ghi lịch sử vào mẫu số. Cũng không được làm tròn một giá trị trống của tín chỉ công nhận thành 0 rồi tính như học phần bị điểm F.

### 7.2. Ví dụ GPA độc lập

Bộ số sau độc lập với DK-001 ở trên; không cộng dồn chúng thành một bảng điểm duy nhất.

| Học phần được chọn | Tín chỉ | Điểm chữ | Điểm quy đổi | Tín chỉ × điểm quy đổi |
|---|---:|---|---:|---:|
| HP-A | 3 | B | 3 | 9 |
| HP-B | 2 | A | 4 | 8 |
| HP-C | 3 | C | 2 | 6 |
| Tổng | 8 | | | 23 |

```text
GPA trước làm tròn = 23 / 8 = 2,875
GPA chính thức    = HALF_UP(2,875; hai chữ số) = 2,88
```

Không tính trung bình cộng đơn giản `(3 + 4 + 2) / 3 = 3,0`, vì bỏ qua tín chỉ. Không làm tròn đóng góp của từng học phần thành số nguyên hoặc làm tròn các trung bình bộ phận rồi lấy trung bình tiếp.

GPA tích lũy phải được tổng hợp từ tử số và mẫu số của tập kết quả được chính sách chọn. Lấy trung bình cộng các GPA kỳ đã làm tròn sẽ sai khi số tín chỉ các kỳ khác nhau, và vẫn có thể sai do mất phần lẻ ngay cả khi số tín chỉ bằng nhau.

### 7.3. Ngưỡng GPA dùng để xét học vụ

Điểm trung bình dùng để hiển thị và điểm trung bình dùng để xét cảnh báo, học bổng hoặc tốt nghiệp có thể có quy định khác nhau.

Ví dụ độc lập: một giá trị trước làm tròn bằng 2,995 sẽ thành 3,00 theo HALF_UP hai chữ số. Với ngưỡng 3,00:

- So sánh giá trị trước làm tròn: chưa đạt.
- So sánh GPA chính thức sau làm tròn: đạt.

Không tự chọn phương án thuận lợi hơn. Hồ sơ tiêu chí xét phải ghi rõ giá trị nào được so sánh, phiên bản nào và phạm vi khóa nào. Nếu tổng tín chỉ được tính bằng 0, kết quả trung bình là chưa xác định theo công thức này, không tự trả về 0,00.

## 8. Phúc khảo, thi lại, học lại và công nhận tín chỉ

### 8.1. Phúc khảo là thay đổi nguồn tính, không phải sửa số hiển thị

Trong DK-001, giả sử phúc khảo THI-001 được phê duyệt, điểm thi đổi từ 5,26 thành 5,28. Các dữ kiện khác giữ nguyên:

```text
Trước phúc khảo: 4,46 × 0,4 + 5,26 × 0,6 = 4,940 → 4,9 → F
Sau phúc khảo:   4,46 × 0,4 + 5,28 × 0,6 = 4,952 → 5,0 → D
```

Chỉ tăng 0,02 ở điểm thi nhưng kết luận đạt học phần thay đổi do vượt ranh giới làm tròn. Đây là kết quả của chính sách, không phải lý do tự bỏ bớt phần lẻ.

Cần tạo phiên bản kết quả mới và tính lại những kết quả phụ thuộc thuộc phạm vi được phép: tổng kết, điểm chữ, điểm quy đổi, GPA, điều kiện hoàn thành học phần. Bản đã công bố trước đó phải còn truy vết được cùng lý do sửa, người phê duyệt và thời điểm hiệu lực.

Không tạo một lần thi mới chỉ vì cùng bài thi được chấm lại. Không sửa trực tiếp GPA để “bù” cho phúc khảo mà giữ nguyên điểm học phần cũ.

### 8.2. Thi lại và học lại có chuỗi khác nhau

- **Thi lại:** có thể tạo lần thi khác trong cùng lần đăng ký. Chính sách quyết định chọn điểm thi nào và có giữ điểm quá trình cũ hay không.
- **Học lại:** thường tạo lần đăng ký mới với lớp, kỳ học và dữ liệu đánh giá mới. Kết quả cũ vẫn tồn tại để truy vết; quy tắc thay thế xác định kết quả nào được công nhận hoặc tính trung bình.

Nếu quy chế có mức trần cho thi lại, phải ghi rõ trần áp dụng cho điểm thi, tổng kết hay điểm quy đổi; áp dụng trước hay sau làm tròn. Không gộp chung các quy tắc bằng cách đặt một giá trị tối đa vào màn hình nhập điểm.

### 8.3. Công nhận tín chỉ

Kết quả từ cơ sở khác có thể khác thang điểm và độ chính xác. Quy trình phải xác định:

1. Học phần hoặc nhóm học phần tương đương theo chương trình của khóa.
2. Có chuyển điểm hay chỉ công nhận tín chỉ.
3. Nếu chuyển điểm: bảng chuyển đổi nào, bước chuẩn hóa nào và điểm đặt làm tròn nào.
4. Có đưa kết quả vào GPA không, với số tín chỉ nào.
5. Quyết định công nhận và phiên bản chính sách được sử dụng.

Không thể suy ra quy tắc làm tròn của bên nhận từ cách bên cấp bảng điểm đang hiển thị số thập phân.

### 8.4. Tác động đến đăng ký học phần

Sau phúc khảo, DK-001 có thể chuyển từ chưa hoàn thành sang hoàn thành CSDL. Điều đó có thể làm thay đổi điều kiện tiên quyết của học phần tiếp theo trong **CT-CNTT-K26-v1**, nhưng không tự bảo đảm được đăng ký lớp.

Khi xử lý yêu cầu đăng ký hoặc danh sách chờ, vẫn phải kiểm tra phiên bản chương trình áp dụng, lịch học, giới hạn đăng ký và số chỗ tại thời điểm thực hiện. Hai sinh viên cùng được xác nhận đạt tiên quyết sau khi sửa điểm vẫn có thể tranh một suất cuối. Thao tác tính lại điểm không được tự chiếm chỗ, bỏ qua trùng lịch hoặc thay đổi thứ tự danh sách chờ.

Đây là ranh giới giữa kết quả học tập và nghiệp vụ đăng ký: điểm cung cấp bằng chứng hoàn thành, còn việc cấp suất phải tuân theo quy tắc đăng ký riêng của cơ sở.

## 9. Quản lý phiên bản để tái lập kết quả

Một chính sách mới không mặc nhiên thay thế chính sách đã dùng cho mọi sinh viên. Cần xác định điều khoản áp dụng theo khóa, chương trình, kỳ học, lần đăng ký hoặc quyết định chuyển tiếp.

Ví dụ:

- K26 theo CT-CNTT-K26-v1 sử dụng MA-DIEM-K26-v1.
- K25 theo CT-CNTT-K25-v2 có thể dùng chính sách khác.
- Cùng học trong một lớp học phần chưa chắc đã có cùng quy tắc công nhận vào chương trình hoặc tính GPA.
- Một quyết định điều chỉnh có thể cho phép tính lại một tập kết quả xác định, thay vì toàn bộ lịch sử.

Hồ sơ tính cần đủ để trả lời:

> Tại thời điểm công bố, hệ thống đã dùng những điểm nào, chọn lần thi nào, thực hiện những bước làm tròn nào và dựa vào chính sách nào?

Một dấu vết tối thiểu có thể gồm:

```yaml
institution: MA
cohort: K26
curriculumVersion: CT-CNTT-K26-v1
assessmentPlanVersion: CSDL-DG-v1
gradingPolicyVersion: MA-DIEM-K26-v1
term: HK1-2026
course: CSDL
section: CSDL-01
registration: DK-001
selectedExamAttempt: THI-001
calculationRevision: 2
inputs:
  continuousAssessment: "4.46"
  examination: "5.28"
weights:
  continuousAssessment: "0.40"
  examination: "0.60"
results:
  totalBeforeRounding: "4.952"
  totalOfficial: "5.0"
  examinationGatePassed: true
  coursePassed: true
  letterGrade: D
  gradePoint: "1"
rounding:
  total:
    scale: 1
    mode: HALF_UP
reason: APPROVED_REMARK
```

Đây là ví dụ dấu vết nghiệp vụ, không phải cấu trúc dữ liệu bắt buộc. Hệ thống thực tế còn cần tham chiếu bản chấm được phê duyệt, người phê duyệt và mốc thời gian. Các số trong ví dụ dữ liệu dùng dấu chấm thập phân; phần diễn giải tiếng Việt dùng dấu phẩy.

Khi sửa cấu hình trọng số hay cách làm tròn, không cập nhật đè lên phiên bản đã được dùng để công bố. Cần phiên bản mới và quyết định phạm vi tính lại. Màn hình chỉ hiện “áp dụng quy chế hiện hành” không đủ để giải quyết tranh chấp về kết quả lịch sử.

## 10. Yêu cầu về độ chính xác khi triển khai

Dù đây là quy tắc nghiệp vụ, BA cần mô tả đủ để nhóm triển khai không vô tình chọn một thuật toán khác.

- Dùng phép tính thập phân chính xác hoặc phân số phù hợp; tránh để sai số nhị phân quyết định một giá trị nằm gần ngưỡng.
- Ghi rõ chế độ làm tròn tại từng điểm đặt; không phụ thuộc chế độ mặc định của ngôn ngữ hay thư viện.
- Không dùng thao tác định dạng chuỗi như một phép tính nghiệp vụ.
- Không coi “nhân 100 rồi làm tròn” bằng kiểu số thiếu chính xác là bảo đảm tính đúng.
- Không cộng thêm một số rất nhỏ để ép kết quả vượt ngưỡng. Dung sai tính toán không được biến thành ưu đãi học vụ không có trong chính sách.
- Nếu nguồn chỉ cho phép hai chữ số nhưng nhận 5,267, cần báo lỗi hoặc áp dụng quy tắc tiếp nhận đã được phê duyệt. Không âm thầm làm tròn lúc nhập rồi gọi đó là điểm gốc.
- Cùng đầu vào và cùng phiên bản phải cho cùng kết quả trên màn hình, xuất bảng điểm, dịch vụ tính điểm và tiến trình chạy lại.
- Phải giữ riêng trạng thái điểm. Chưa nhập, vắng có phép, vắng không phép, hủy và điểm 0 không có cùng ý nghĩa.

Mã giả cho phần tổng kết của chính sách minh họa:

```text
require approvedInputs
require gradingPolicyVersion == MA-DIEM-K26-v1
require allScoresWithinRange
require validPrecision
require sum(weights) == 1

rawTotal = exactDecimal("4.46") * exactDecimal("0.40")
         + exactDecimal("5.26") * exactDecimal("0.60")

officialTotal = round(rawTotal, scale = 1, mode = HALF_UP)
examGatePassed = exactDecimal("5.26") >= exactDecimal("3.0")
coursePassed = examGatePassed and officialTotal >= exactDecimal("5.0")

if not coursePassed:
    letterGrade = F
    gradePoint = 0
else:
    letterGrade, gradePoint = lookupApprovedScale(officialTotal)
```

Mã giả chỉ mô tả nhánh đơn giản có đủ điểm, một lần thi được chọn và không có miễn giảm. Nó không thay thế quy tắc chọn lần thi, xử lý thi lại hoặc công nhận tín chỉ.

## 11. Các tình huống ranh giới cần kiểm chứng

Giả sử dùng MA-DIEM-K26-v1. Trong sáu dòng đầu, điều kiện điểm thi gốc đã thỏa mãn.

| Tình huống | Kết quả mong đợi | Điều cần bảo vệ |
|---|---|---|
| Tổng trước làm tròn 4,949 | Tổng kết 4,9; không đạt | Không làm tròn qua hai chữ số trước |
| Tổng trước làm tròn 4,950 | Tổng kết 5,0; đạt | Chính xác tại điểm giữa |
| Tổng trước làm tròn 5,049 | Tổng kết 5,0 | Không luôn làm tròn lên |
| Tổng trước làm tròn 5,050 | Tổng kết 5,1 | Phân biệt dưới và tại ranh giới |
| Tổng trước làm tròn 6,449 | Tổng kết 6,4 | Tránh làm tròn hai lần |
| Tổng trước làm tròn 9,950 | Tổng kết 10,0 | Ranh giới trên vẫn trong thang |
| Điểm thi gốc 2,96, tổng kết chính thức 5,0 | Không đạt, F, quy đổi 0 | Ngưỡng thi dùng điểm gốc |
| Điểm nhập 10,001 | Báo dữ liệu không hợp lệ | Không che lỗi bằng làm tròn về 10,0 |
| Một thành phần bắt buộc còn thiếu | Chưa đủ điều kiện công bố | Không thay thiếu bằng 0 |
| Tổng trọng số 99,99% | Cấu hình không hợp lệ | Không tự chuẩn hóa trọng số |
| GPA trước làm tròn 2,875 | GPA chính thức 2,88 | Quy tắc riêng của trung bình |
| Cùng dữ liệu, đổi cấu hình từ HALF_UP sang HALF_EVEN | Chỉ khác tại những ca bị chế độ làm tròn tác động | Phiên bản phải lưu chế độ cụ thể |
| Không có tín chỉ nào được phép tính GPA | Trung bình chưa xác định | Không chia cho 0 hoặc tự trả 0,00 |
| Chạy lại với cùng dữ liệu và phiên bản | Kết quả số và kết luận không đổi | Tính tái lập |
| Phúc khảo DK-001 từ 5,26 thành 5,28 | Phiên bản mới: tổng kết 5,0; D; quy đổi 1 | Tính lại chuỗi phụ thuộc |

Ngoài kiểm tra từng số, cần kiểm chứng hai sinh viên khác khóa dùng đúng chính sách của mình, một sinh viên học lại không bị cộng trùng tín chỉ, và kết quả công nhận tín chỉ không bị tự đưa vào GPA khi quyết định chỉ cho công nhận hoàn thành.

## Sản phẩm mẫu: hồ sơ quyết định tính điểm DK-001

### Bối cảnh và kết quả đầu-cuối

Phòng đào tạo của cơ sở **MA** cần chốt kết quả CSDL cho lần đăng ký **DK-001**, lớp **CSDL-01**, kỳ **HK1-2026**, khóa **K26** theo **CT-CNTT-K26-v1**. Đề cương **CSDL-DG-v1** và chính sách **MA-DIEM-K26-v1** ở mục 5 đã được phê duyệt; hai điểm đầu vào 4,46 và 5,26 của lần thi **THI-001** đều hợp lệ, đã chốt. Không có miễn thành phần, thi lại hoặc trần điểm trong nhánh này.

Sản phẩm bàn giao là **hồ sơ quyết định tính điểm** gồm bảng tính có thể đối chiếu dưới đây, tiêu chí nghiệm thu và dấu vết phiên bản như mục 9. Người duyệt phải kiểm tra đủ hồ sơ rồi mới công bố, không chỉ duyệt một ô tổng kết trên màn hình.

| Thành phần hồ sơ | Phiên bản kết quả 1, trước phúc khảo | Phiên bản kết quả 2, sau phúc khảo được duyệt |
|---|---|---|
| Nguồn điểm được chọn | Quá trình 4,46; THI-001 có điểm 5,26 | Quá trình 4,46; bản chấm sửa của chính THI-001 có điểm 5,28 |
| Phép tính chưa làm tròn | 4,46 × 0,40 + 5,26 × 0,60 = 4,940 | 4,46 × 0,40 + 5,28 × 0,60 = 4,952 |
| Làm tròn tổng kết | HALF_UP một chữ số: 4,9 | HALF_UP một chữ số: 5,0 |
| Điều kiện điểm thi gốc | 5,26 ≥ 3,0: thỏa mãn | 5,28 ≥ 3,0: thỏa mãn |
| Quyết định học phần | Không đạt vì 4,9 < 5,0; F; quy đổi 0 | Đạt vì 5,0 ≥ 5,0; D; quy đổi 1 |
| Lưu và công bố | Lưu đầu vào, chuỗi tính, phiên bản chính sách và phê duyệt của kết quả 1 | Tạo kết quả 2 liên kết quyết định phúc khảo, bản chấm sửa và kết quả 1; không xóa lịch sử |
| Đầu ra phụ thuộc | Cung cấp bằng chứng chưa hoàn thành học phần | Yêu cầu đánh giá lại GPA và tiên quyết theo phạm vi được duyệt; không tự cấp chỗ học |

Không thể đưa ra con số GPA mới từ riêng DK-001 vì chưa có số tín chỉ và tập học phần được phép tính. Hồ sơ phải ghi yêu cầu tính lại cùng căn cứ chọn tập kết quả, thay vì tự điền một GPA minh họa vào bảng điểm sinh viên.

### Tiêu chí nghiệm thu của hồ sơ

| Mã | Given — điều kiện ban đầu | When — thao tác | Then — đầu ra bắt buộc |
|---|---|---|---|
| AC-01 | Đúng hồ sơ MA/K26, đủ điểm 4,46 và 5,26 đã chốt, đúng chính sách v1 | Tính và trình duyệt DK-001 | Tổng 4,940; tổng kết 4,9; F; quy đổi 0; lưu được các bước tính |
| AC-02 | Cùng đầu vào AC-01 nhưng tệp xuất chỉ hiển thị 4,5 và 5,3 | Lập bảng điểm hoặc chạy lại | Không lấy số hiển thị làm nguồn; kết quả vẫn là 4,9, F, quy đổi 0 |
| AC-03 | Quyết định phúc khảo phê duyệt điểm 5,28 của THI-001 | Tính lại theo phạm vi được phép | Sinh kết quả 2 với 5,0, D, quy đổi 1; truy vết được kết quả 1 và quyết định sửa, không tạo lần thi khác |
| AC-04 | Một điểm bắt buộc còn chưa chốt, dù điểm hiển thị đã có | Yêu cầu công bố | Chặn công bố với lý do chưa đủ dữ liệu được phê duyệt; không thay bằng 0 hoặc dùng bản nháp |
| AC-05 | Kết quả 2 giúp thỏa tiên quyết theo CT-CNTT-K26-v1 | Yêu cầu đăng ký học phần kế tiếp | Chuyển sang quy trình đăng ký kiểm tra trùng lịch, hạn mức, chỗ còn lại và danh sách chờ; không coi việc sửa điểm là giữ chỗ |

### Vì sao chọn thiết kế này?

1. **Tách nguồn điểm khỏi hiển thị:** giữ 4,46 và 5,26 làm nguồn nên tệp xuất một chữ số không thể làm lệch kết luận. Bảng đối chiếu tổng trước và sau làm tròn giúp giải thích được vì sao 4,940 không đạt.
2. **Tách hai ngưỡng xét đạt:** tổng kết dùng số chính thức sau làm tròn, còn ngưỡng thi dùng điểm gốc. Cách này bảo vệ đúng điều kiện của MA-DIEM-K26-v1, thay vì suy kết luận từ một con số 5,0 duy nhất.
3. **Sửa bằng phiên bản có căn cứ:** phúc khảo giữ nguyên lần đăng ký và lần thi, chỉ thay nguồn chấm được duyệt và sinh kết quả mới. Nhờ đó có thể tái lập cả kết luận cũ lẫn mới và khoanh vùng các kết quả phụ thuộc cần xử lý.
4. **Không trộn quyết định điểm với cấp suất:** hai sinh viên cùng đạt tiên quyết sau sửa điểm vẫn có thể tranh suất cuối. Quy trình đăng ký phải giải quyết quyền cấp chỗ nhất quán và giữ thứ tự danh sách chờ theo chính sách riêng, không cho tiến trình tính điểm tự thêm người vào lớp.

Nhánh ngoại lệ phúc khảo trong bảng không thay đổi chính sách v1; nếu cơ sở đồng thời sửa chính sách làm tròn, cần quyết định phiên bản và phạm vi tính lại riêng. Không áp chính sách mới cho toàn bộ lịch sử chỉ vì vừa triển khai cấu hình mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy 4,5 và 5,3 từ tệp hiển thị để tính DK-001 | Mất độ chính xác của nguồn; tổng kết thành 5,0 thay vì 4,9, đổi từ không đạt sang đạt | Sai: tính trên số hiển thị → Đúng: dùng 4,46 và 5,26, giữ tích chính xác và chỉ làm tròn tổng ở điểm đặt được duyệt |
| Làm tròn 6,449 thành 6,45 rồi thành 6,5 | Tự thêm bước đệm gây làm tròn hai lần | Sai: luôn qua hai chữ số cho gọn → Đúng: theo v1 làm tròn trực tiếp một chữ số thành 6,4; chỉ dùng bước đệm khi chính sách yêu cầu |
| Cho điểm thi gốc 2,96 đạt ngưỡng 3,0 vì màn hình hiện 3,0 | Nhầm giá trị hiển thị với giá trị xét điều kiện; sinh viên có thể được công nhận sai | Ghi rõ ngưỡng dùng ExamRaw; đối chiếu 2,96 < 3,0 và giữ F, quy đổi 0 dù tổng kết chính thức là 5,0 |
| Chỉ ghi “làm tròn một chữ số” rồi dùng mặc định công cụ | HALF_UP và HALF_EVEN có thể xử lý khác tại điểm giữa, gây lệch giữa các hệ thống | Ghi cả scale và mode ở từng bước; thêm ca 7,25 → 7,3 với HALF_UP và 7,25 → 7,2 với HALF_EVEN để kiểm chứng |
| Lấy trung bình cộng các GPA kỳ đã làm tròn | Bỏ qua chênh lệch tín chỉ và mất phần lẻ; GPA tích lũy không tái lập từ kết quả gốc | Chọn tập kết quả được chính sách cho tính, cộng tín chỉ × điểm quy đổi rồi chia tổng tín chỉ, cuối cùng mới làm tròn GPA |
| Ghi đè điểm thi sau phúc khảo hoặc tự bù trực tiếp GPA | Mất nguồn của kết luận cũ; điểm học phần và GPA có thể không còn khớp nhau | Giữ bản chấm cũ, lưu quyết định phúc khảo và bản chấm sửa; tạo phiên bản tính mới rồi xử lý phụ thuộc theo phạm vi phê duyệt |

## Bài thực hành

### Đề bài

Tất cả trường hợp dùng chính sách giả định MA-DIEM-K26-v1 ở mục 5, trừ khi câu hỏi yêu cầu phát hiện thiếu dữ kiện. Các ca là độc lập.

1. Điểm quá trình 4,46 và điểm thi 5,26. Một tệp xuất làm tròn hai thành phần thành 4,5 và 5,3 trước khi tính tổng. Hãy tính kết quả đúng và kết quả từ tệp xuất; giải thích vì sao khác nhau.
2. Ba học phần được tính GPA có số tín chỉ và điểm quy đổi lần lượt là (3; 3), (2; 4), (3; 2). Tính GPA chính thức và giải thích cách dùng tín chỉ.
3. Tổng trước làm tròn là 6,449. So sánh làm tròn trực tiếp một chữ số với làm tròn hai chữ số rồi một chữ số.
4. Điểm quá trình 8,00, điểm thi 2,96. Màn hình hiện điểm thi 3,0. Tính tổng kết chính thức, kết luận đạt hay không, điểm chữ và điểm quy đổi; giải thích giá trị dùng xét ngưỡng thi.
5. Cùng một học phần có lần đăng ký cũ được điểm chữ F và lần học lại được điểm chữ C. Chỉ dựa vào cách làm tròn đã biết, có xác định được GPA tích lũy không? Cần bổ sung gì?
6. Phúc khảo điểm thi của DK-001 lên 5,28 đã được phê duyệt. Nêu những kết quả phải xem xét tính lại và giải thích vì sao không tự thêm sinh viên vào lớp học phần đang có danh sách chờ.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Giữ nguyên thành phần được 4,94, tổng kết 4,9, không đạt. Tính từ thành phần đã làm tròn được 4,98, tổng kết 5,0, đạt nếu xét theo dữ liệu sai đó. Tệp đã thêm bước làm tròn không có trong chính sách.
2. Tử số là 3 × 3 + 2 × 4 + 3 × 2 = 23, mẫu số là 3 + 2 + 3 = 8; giá trị 2,875, GPA chính thức 2,88. Mỗi điểm quy đổi phải có trọng số là số tín chỉ của học phần, không lấy trung bình cộng ba điểm.
3. Trực tiếp được 6,4. Qua hai chữ số được 6,45 rồi 6,5. Hai chuỗi không tương đương vì bước đệm đưa giá trị đang dưới ranh giới 6,45 lên đúng ranh giới đó, làm bước sau tăng kết quả.
4. Không đạt. Tổng là 4,976, làm tròn thành 5,0 nhưng điểm thi gốc 2,96 chưa đạt ngưỡng 3,0. Điểm chữ F, quy đổi 0; số 3,0 trên màn hình không phải đầu vào xét ngưỡng theo MA-DIEM-K26-v1.
5. Chưa đủ. Cần quy tắc chọn kết quả học lại, phạm vi GPA, phiên bản chương trình, số tín chỉ được tính và cách xử lý kết quả cũ. Không lấy trung bình F và C hoặc cộng cả hai lần vào tín chỉ tích lũy một cách tự động.
6. Tổng mới 4,952, tổng kết 5,0, điểm chữ D, quy đổi 1. Cần xem xét lại GPA và các điều kiện phụ thuộc trong phạm vi được phép, giữ lịch sử phiên bản trước. Đăng ký lớp tiếp theo vẫn phải xét tiên quyết theo chương trình của khóa, trùng lịch, sức chứa và danh sách chờ tại thời điểm xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Điểm chính thức 5,0 được trình bày thành 5,00 có tự tạo một bước làm tròn nghiệp vụ mới không? Vì sao?
2. Vì sao đặc tả “làm tròn điểm theo toán học đến một chữ số” vẫn chưa đủ để nghiệm thu?
3. Với số không âm, HALF_UP và HALF_EVEN khác nhau trong điều kiện nào? Vì sao 7,35 không phân biệt được hai chế độ ở một chữ số?
4. Hai kỳ có số tín chỉ bằng nhau thì có luôn được lấy trung bình GPA kỳ đã làm tròn để ra GPA tích lũy không?
5. Hai sinh viên cùng lớp học phần có bắt buộc dùng chung chính sách công nhận kết quả vào chương trình không?
6. Tín chỉ được công nhận chỉ có trạng thái hoàn thành, không chuyển điểm, có nên gán điểm quy đổi 0 để dễ tính GPA không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Hai cách viết biểu diễn cùng giá trị; chỉ thay định dạng không được thay nguồn của bước tính sau. Cần phân biệt nhãn hiển thị với trường điểm chính thức.
2. Còn thiếu điểm đặt, phương pháp xử lý điểm giữa, nguồn đầu vào, thứ tự xét ngưỡng và phạm vi phiên bản. Cùng một chữ số nhưng tính từ thành phần đã rút gọn có thể khác tính từ nguồn nguyên vẹn.
3. Khác khi giá trị ở đúng giữa hai mức và chữ số cuối của mức thấp hơn là chẵn: 7,25 cho 7,3 với HALF_UP, 7,2 với HALF_EVEN. Với 7,35, cả hai cho 7,4 vì mức cao hơn có chữ số cuối chẵn, nên riêng ca đó không phát hiện được việc chọn sai chế độ.
4. Không luôn được. GPA kỳ đã mất phần lẻ; với HALF_UP hai chữ số, hai giá trị trước làm tròn 2,344 và 2,345 cho GPA kỳ 2,34 và 2,35, nhưng trung bình các giá trị gốc là 2,3445 → 2,34, còn trung bình hai GPA hiển thị là 2,345 → 2,35. Phải tổng hợp từ các đóng góp được chọn trước khi làm tròn cuối.
5. Không bắt buộc. Lớp xác định việc tổ chức giảng dạy, còn việc công nhận vào chương trình phải xét khóa, phiên bản chương trình, quy chế và điều khoản chuyển tiếp của từng sinh viên. Không suy chính sách chỉ từ mã lớp.
6. Không. Điểm 0 biểu thị một kết quả số, không phải “không có điểm”. Phải giữ trạng thái công nhận và áp dụng quyết định về việc có tính GPA hay không, tránh làm giảm GPA bằng điểm tự tạo.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ nêu rõ cơ sở, khóa, phiên bản chương trình và chính sách tính điểm áp dụng; không chỉ ghi “quy chế hiện hành”.
- [ ] Điểm gắn đúng học phần, lớp học phần, kỳ học, lần đăng ký và lần thi được chính sách chọn.
- [ ] Mỗi điểm đặt làm tròn có đầu vào, thang điểm, số chữ số, phương pháp và thứ tự xử lý xác định.
- [ ] Điểm gốc và trạng thái được giữ nguyên; tệp xuất hoặc giao diện không thay đầu vào bằng số hiển thị.
- [ ] Bộ đối chiếu có ca dưới, tại và trên ranh giới; có ca phân biệt HALF_UP với HALF_EVEN và ca phát hiện làm tròn hai lần.
- [ ] Các ngưỡng đạt dùng đúng trường trước hoặc sau làm tròn; ca điểm thi 2,96 không bị cho đạt chỉ vì hiện 3,0.
- [ ] Điểm ngoài thang, sai độ chính xác, thiếu điểm và trọng số khác 100% bị xử lý rõ trước công bố, không âm thầm sửa.
- [ ] GPA chọn đúng tập kết quả, tín chỉ và điểm quy đổi; không tính từ trung bình GPA kỳ đã làm tròn hoặc chia khi mẫu số bằng 0.
- [ ] Thi lại, học lại và công nhận tín chỉ có quy tắc chọn riêng; không cộng trùng tín chỉ hay tự thay thiếu điểm bằng 0.
- [ ] Phúc khảo tạo phiên bản có liên kết nguồn chấm, quyết định duyệt và lịch sử cũ; phạm vi tính lại phụ thuộc được xác định.
- [ ] Cập nhật bằng chứng tiên quyết không tự cấp suất; đăng ký vẫn kiểm tra trùng lịch, suất cuối và danh sách chờ theo chính sách riêng.
- [ ] Cùng dữ liệu và phiên bản cho cùng kết quả khi hiển thị, xuất bảng điểm và chạy lại; có hồ sơ phê duyệt trước công bố.

## Kết luận

Một quy tắc làm tròn đúng phải xác định được **đối tượng, nguồn điểm, thứ tự tính, số chữ số, phương pháp, giá trị dùng xét ngưỡng và phiên bản chính sách**.

Giữ dấu vết từ điểm gốc đến quyết định học vụ giúp cơ sở giải thích được chênh lệch, xử lý phúc khảo và tái lập kết quả. Khi chưa biết quy chế của cơ sở và chương trình áp dụng cho khóa, điều cần làm là xác định chính sách còn thiếu, không tự chọn một cách làm tròn rồi áp dụng cho tất cả sinh viên.

## Tài liệu tham khảo

1. [Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
   Tra cứu quy định đánh giá kết quả học tập, cách tính điểm và phạm vi áp dụng; trang chính thức có bản gốc và văn bản đính chính. Khi dùng thực tế phải đối chiếu hiệu lực, văn bản liên quan và quy chế cơ sở, không lấy bảng giả định MA làm quy định pháp luật.
2. [Oracle — Java SE 21, RoundingMode](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/RoundingMode.html).
   Tra cứu định nghĩa và bảng ví dụ các chế độ HALF_UP, HALF_EVEN, UP, DOWN để viết tiêu chí phân biệt cách xử lý phần lẻ; tài liệu thuật toán không quyết định chế độ mà cơ sở đào tạo phải chọn.
3. [Oracle — Java SE 21, BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).
   Tra cứu phép tính thập phân, sự khác nhau giữa scale và precision, và kiểm soát làm tròn để đối chiếu yêu cầu giữ giá trị trung gian; không mặc định mọi phép chia đều cho số thập phân hữu hạn.

