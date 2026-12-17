# Thang điểm của từng hoạt động và học phần

> **Trọng tâm bài học:** thiết kế cách đọc, chuẩn hóa và tổng hợp điểm của từng hoạt động thành kết quả học phần có thể giải thích được. **Nguyên tắc cốt lõi:** chỉ tính từ nguồn hợp lệ của đúng lần đăng ký, áp đúng chương trình theo khóa và phiên bản chính sách của cơ sở; điểm tổng kết cao không thay thế điều kiện thành phần bắt buộc.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thang điểm hoạt động, trọng số, điểm tổng kết, điểm chữ và điểm tích lũy.
2. Mô tả một bộ quy tắc tính điểm đủ để hai bên tính độc lập vẫn cho cùng kết quả.
3. Xử lý đúng thiếu điểm, thi lại, học lại, phúc khảo và công nhận tín chỉ.
4. Truy vết kết quả đến đúng chương trình của khóa và chính sách của cơ sở đào tạo.
5. Kiểm chứng ranh giới làm tròn, ngưỡng thành phần và điều kiện công bố bằng các ca có kết quả mong đợi.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một học phần có bài kiểm tra chấm trên 20 điểm, đồ án chấm trên 40 điểm và bài thi chấm trên 100 điểm. Khi sinh viên hỏi “Vì sao điểm học phần của em là 7,13?”, câu trả lời không thể chỉ là “hệ thống đã tính đúng công thức”. Cơ sở đào tạo phải giải thích được:

- Mỗi kết quả thuộc hoạt động nào, lớp học phần nào và lần đăng ký nào?
- Điểm gốc được chuẩn hóa như thế nào, hoạt động đóng góp bao nhiêu vào điểm tổng kết?
- Quy tắc làm tròn, điều kiện điểm tối thiểu và bảng quy đổi nào được áp dụng?
- Điểm thi lại hoặc điểm sau phúc khảo thay thế kết quả nào?
- Nếu chưa có đủ điểm, hệ thống đang chờ xử lý hay đã kết luận không đạt?

Đây là bài học về **ngữ nghĩa của điểm và quy tắc học vụ**, không phải cách chọn kiểu dữ liệu hoặc thiết kế một màn hình nhập điểm. Một trường điểm chỉ có ý nghĩa khi biết thang đo, trạng thái, nguồn và chính sách áp dụng.

> Toàn bộ tên cơ sở, mã và ngưỡng điểm dưới đây là dữ liệu giả định để học phân tích nghiệp vụ. Chúng không đại diện cho quy chế của bất kỳ trường nào. Khi áp dụng thực tế, phải đối chiếu văn bản đã được cơ sở đào tạo phê duyệt, phạm vi áp dụng và phiên bản có hiệu lực.

## 2. Phân biệt các đối tượng trước khi tính

| Đối tượng | Ý nghĩa trong bài toán điểm | Không được nhầm với |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình; có mã, số tín chỉ, yêu cầu học tập | Một lớp cụ thể được mở trong một kỳ |
| Lớp học phần | Đơn vị tổ chức giảng dạy của học phần trong kỳ; có người học, giảng viên và phương án đánh giá | Bản thân học phần hoặc lần đăng ký của sinh viên |
| Kỳ học | Khoảng thời gian học vụ để tổ chức giảng dạy, đăng ký và chốt kết quả | Một lần thi |
| Lần đăng ký | Một lần sinh viên đăng ký học phần qua lớp học phần; có vòng đời và kết quả riêng | Lần thi lại thuộc chính lần đăng ký đó |
| Hoạt động đánh giá | Bài kiểm tra, đồ án, thực hành hoặc thi cuối kỳ trong phương án đánh giá | Một cột điểm không có định nghĩa |
| Lần thi | Một sự kiện dự thi gắn với kỳ thi, hoạt động thi và lần đăng ký; có trạng thái hợp lệ riêng | Một lần học lại toàn bộ học phần |
| Kết quả học phần | Kết quả được tính và công bố cho một lần đăng ký, có phiên bản | Kết quả được chọn để xét tích lũy qua nhiều lần học |

Ví dụ, sinh viên học lại học phần ở kỳ sau có **lần đăng ký mới**. Việc sinh viên dự thi bổ sung trong cùng lần đăng ký không tự tạo ra một lần học lại. Cách lưu giữ và chọn kết quả giữa các lần đăng ký cần một chính sách riêng; không thể suy ra chỉ từ công thức điểm tổng kết.

### Các loại điểm có vai trò khác nhau

- **Điểm gốc:** kết quả trên thang đo của hoạt động, chẳng hạn 31/40 điểm đồ án.
- **Điểm chuẩn hóa:** biểu diễn điểm gốc trên thang chung, chẳng hạn 7,75/10.
- **Điểm đóng góp:** điểm chuẩn hóa nhân với trọng số, chẳng hạn 7,75 × 30% = 2,325.
- **Điểm tổng kết chưa làm tròn:** tổng các điểm đóng góp theo phương án.
- **Điểm tổng kết chính thức:** kết quả sau quy tắc làm tròn và kiểm tra học vụ được quy định.
- **Điểm chữ, điểm hệ 4:** các biểu diễn được quy đổi theo bảng có phiên bản.
- **Điểm trung bình tích lũy:** chỉ tiêu tổng hợp nhiều kết quả học phần theo tín chỉ và quy tắc chọn kết quả. Nó không phải một thang điểm hoạt động.

Trọng số 30% không có nghĩa hoạt động phải được chấm trên 30 điểm. Ngược lại, bài thi chấm trên 100 không mặc nhiên chiếm 100% điểm học phần.

## 3. Tình huống xuyên suốt: một phương án có thể kiểm chứng

Cơ sở đào tạo giả định **Đào tạo Sao Mai** ban hành chính sách `SM-ASMT-2026.1`. Trong tình huống này:

| Dữ kiện | Giá trị |
|---|---|
| Khóa sinh viên | K2026 |
| Chương trình áp dụng | CTDT-CNTT-2026.1 |
| Học phần | CSDL203 – Cơ sở dữ liệu, 3 tín chỉ |
| Kỳ học | HK1-2026-2027 |
| Lớp học phần | CSDL203-01 |
| Phương án đánh giá | CSDL203-DG-01, phiên bản 1 |
| Lần đăng ký của sinh viên An | REG-AN-01 |
| Lần thi cuối kỳ đầu tiên | EX-AN-01 |
| Thang tổng kết | 0 đến 10 |
| Điều kiện đạt | Điểm tổng kết chính thức ≥ 4,00 **và** điểm thi cuối kỳ chuẩn hóa chưa làm tròn ≥ 4,00 |
| Làm tròn tổng kết | Hai chữ số thập phân, quy tắc half-up với điểm không âm |

Phương án đánh giá:

| Hoạt động | Mã | Thang điểm gốc | Trọng số | Nguồn kết quả |
|---|---|---:|---:|---|
| Kiểm tra quá trình | QT | 0–20 | 20% | Kết quả kiểm tra được duyệt |
| Đồ án | DA | 0–40 | 30% | Kết quả chấm đồ án được duyệt |
| Thi cuối kỳ | CK | 0–100 | 50% | Kết quả lần thi hợp lệ được chọn |

Giả định bổ sung:

- Mỗi hoạt động có đúng một kết quả được chọn để tính trong mỗi phiên bản tổng kết.
- Không có điểm thưởng, bù trọng số hoặc miễn hoạt động trong phương án này.
- Điểm chưa có không được tự thay bằng 0.
- Điều kiện đạt của học phần phải thỏa cả hai tiêu chí nêu trên.
- Điểm chữ và hệ 4 chỉ được công bố khi kết quả đủ điều kiện chốt.

Phương án này chỉ áp dụng khi cơ sở xác nhận nó phù hợp với chương trình CTDT-CNTT-2026.1 và chính sách SM-ASMT-2026.1. Không được suy rộng rằng mọi lớp mang mã CSDL203 đều sử dụng cùng thang điểm.

## 4. Xác định phạm vi và phiên bản chính sách

### 4.1. Một công thức cần đi cùng một “địa chỉ áp dụng”

Tối thiểu phải xác định:

1. Cơ sở đào tạo và đơn vị quản lý có thẩm quyền.
2. Chương trình và phiên bản áp dụng cho khóa sinh viên.
3. Học phần, lớp học phần, kỳ học.
4. Phương án đánh giá và phiên bản.
5. Chính sách tính điểm, quy đổi, thi lại và học lại.
6. Thời điểm có hiệu lực và điều khoản chuyển tiếp nếu có.

Khóa học giúp xác định chương trình gốc, nhưng không đủ để suy ra tất cả quy tắc. Sinh viên chuyển chương trình, bảo lưu hoặc được áp dụng điều khoản chuyển tiếp có thể có hồ sơ áp dụng khác. Trường hợp đó cần quyết định được ghi nhận, không sửa ngầm mã khóa để ép khớp công thức.

### 4.2. Phân biệt các loại phiên bản

| Loại phiên bản | Nội dung cần giữ |
|---|---|
| Chương trình | Học phần, tín chỉ, nhóm tự chọn, điều kiện tiên quyết, yêu cầu tốt nghiệp |
| Chính sách học vụ | Ngưỡng đạt, quy đổi, xử lý thi lại, học lại, công nhận tín chỉ |
| Phương án đánh giá | Hoạt động, thang điểm, trọng số, điều kiện thành phần của học phần/lớp |
| Kết quả | Các điểm nguồn và kết luận được tính tại một lần công bố hoặc điều chỉnh |

Đổi trọng số không phải sửa điểm nguồn. Phúc khảo làm thay đổi điểm nguồn không nhất thiết làm đổi phiên bản phương án đánh giá. Hai loại thay đổi này phải được phân biệt để giải thích được kết quả lịch sử.

### 4.3. Một lớp có sinh viên từ nhiều chương trình

Nếu lớp CSDL203-01 có sinh viên thuộc K2025 và K2026, phải kiểm tra:

- Hai chương trình có chấp nhận cùng phương án đánh giá không?
- Có được học ghép nhưng áp dụng bảng quy đổi khác nhau không?
- Cần tách nhóm phương án đánh giá hay chỉ tách quy tắc xét tích lũy?
- Quy tắc nào có ưu tiên nếu văn bản ở cấp trường, chương trình và học phần khác nhau?

Không tự chọn văn bản mới nhất chỉ vì ngày ban hành gần hơn. Cần có căn cứ về thẩm quyền, phạm vi và chuyển tiếp. Nếu chưa xác định được căn cứ áp dụng cho một sinh viên, đó là hồ sơ cần xử lý, không phải lý do chọn đại một bộ ngưỡng.

## 5. Mô tả thang điểm hoạt động

### 5.1. Một thang điểm không chỉ có giá trị tối đa

Với mỗi hoạt động, cần mô tả rõ:

| Thuộc tính | Câu hỏi phải trả lời |
|---|---|
| Miền giá trị | Từ bao nhiêu đến bao nhiêu, có lấy hai đầu không? |
| Đơn vị | Điểm số, tỷ lệ phần trăm, đạt/không đạt hay mức rubric? |
| Độ chia | Nhập số nguyên, bội số 0,5 hay tối đa hai chữ số thập phân? |
| Quy tắc chấm | Cộng tiêu chí, lấy trung bình người chấm hay theo rubric nào? |
| Chuẩn hóa | Chuyển sang thang chung bằng công thức hoặc bảng nào? |
| Điều kiện bắt buộc | Có ngưỡng tối thiểu độc lập với trọng số không? |
| Ngoại lệ | Vắng, miễn, hoãn, vi phạm hoặc thiếu kết quả xử lý thế nào? |
| Nguồn và phê duyệt | Ai chấm, ai duyệt và khi nào được dùng để tổng kết? |

Điểm 0 là một giá trị hợp lệ nếu được ghi nhận đúng quy tắc. Nó khác “chưa nhập”, “chưa duyệt” và “không phải dự hoạt động”.

### 5.2. Rubric và thang điểm

Đồ án DA có thể dùng rubric:

| Tiêu chí | Điểm tối đa |
|---|---:|
| Mô hình dữ liệu | 12 |
| Truy vấn và ràng buộc | 16 |
| Kiểm thử và giải thích | 8 |
| Trình bày kết quả | 4 |
| Tổng | 40 |

Nếu điểm từng tiêu chí lần lượt là 9, 13, 6 và 3 thì điểm gốc DA là 31/40. Trọng số của DA trong học phần vẫn là 30%.

Không cộng trọng số học phần vào các điểm rubric. Không chuẩn hóa từng tiêu chí rồi lấy trung bình đều vì cách đó sẽ làm bốn tiêu chí có vai trò ngang nhau, khác với cấu trúc tối đa 12–16–8–4 đã được phê duyệt.

Nếu kết quả được chấm theo mức định tính, chẳng hạn “Chưa đạt/Đạt/Tốt”, phải có quy tắc chuyển mức thành số nếu muốn cộng vào điểm tổng kết. Không tự mã hóa ba mức thành 0, 1, 2 rồi coi đó là thang đo có khoảng cách bằng nhau.

### 5.3. Điểm thưởng và giới hạn trên

Nếu cơ sở cho phép điểm thưởng, phương án phải trả lời:

- Thưởng vào hoạt động nào hay vào tổng kết?
- Thưởng trước hay sau chuẩn hóa?
- Giới hạn điểm gốc và điểm tổng kết là bao nhiêu?
- Điểm thưởng có được dùng để vượt ngưỡng điều kiện thi hoặc điều kiện đạt không?

Trong tình huống Sao Mai, phương án không cho phép điểm thưởng. Điểm CK = 103/100 là dữ liệu không hợp lệ, không phải một kết quả hợp lệ mà hệ thống âm thầm cắt xuống 100.

## 6. Chuẩn hóa và áp dụng trọng số

### 6.1. Công thức trong tình huống

Với hoạt động i có điểm gốc xᵢ, điểm tối đa Mᵢ và trọng số wᵢ:

```text
Điểm chuẩn hóa sᵢ = 10 × xᵢ / Mᵢ
Điểm đóng góp cᵢ = sᵢ × wᵢ
Điểm tổng kết chưa làm tròn T = tổng(cᵢ)

Điều kiện cấu hình: tổng(wᵢ) = 1
Điều kiện dữ liệu: 0 ≤ xᵢ ≤ Mᵢ, Mᵢ > 0
```

Công thức này dùng cho thang tuyến tính bắt đầu từ 0 và được phương án cho phép. Không áp nó máy móc cho thang mức định tính, bài chỉ đạt/không đạt hoặc thang có quy tắc chuyển đổi riêng.

### 6.2. Tính kết quả của An

Điểm đã duyệt của An là QT = 17/20, DA = 31/40, CK = 62/100:

| Hoạt động | Điểm gốc | Điểm chuẩn hóa /10 | Trọng số | Điểm đóng góp |
|---|---:|---:|---:|---:|
| QT | 17/20 | 8,5 | 0,20 | 1,700 |
| DA | 31/40 | 7,75 | 0,30 | 2,325 |
| CK | 62/100 | 6,2 | 0,50 | 3,100 |
| Tổng | Không cộng điểm gốc | Không cộng cột này | 1,00 | 7,125 |

Kết quả:

- Tổng kết chưa làm tròn: 7,125.
- Tổng kết chính thức: 7,13.
- Điểm CK chuẩn hóa: 6,2 ≥ 4,00.
- An đạt học phần theo hai điều kiện của SM-ASMT-2026.1.

Không cộng 17 + 31 + 62 rồi chia cho 160. Cách đó tạo trọng số theo điểm tối đa 20–40–100, không theo trọng số 20%–30%–50%.

### 6.3. Hoạt động có nhiều bài con

Nếu QT gồm ba bài kiểm tra, cần thêm quy tắc chọn và gộp: cộng điểm, trung bình, lấy hai bài cao nhất hay bài sau thay bài trước. Tổng điểm tối đa và cách chuẩn hóa phải khớp với quy tắc đó.

Ví dụ “lấy hai trong ba bài” còn thiếu các quyết định:

- Lấy hai bài cao nhất hay hai bài đủ điều kiện?
- Bài vắng có được bỏ không?
- Nếu các bài có thang khác nhau, so sánh điểm gốc hay điểm chuẩn hóa?
- Điểm bài đã hủy do sai đề có còn là ứng viên được chọn không?

Không biến một câu mô tả chưa đầy đủ thành công thức mặc định.

## 7. Thứ tự tính và làm tròn

Thứ tự của Sao Mai được quy định:

```text
1. Xác định chính sách và phương án áp dụng cho lần đăng ký.
2. Kiểm tra trạng thái và chọn đúng kết quả nguồn đã duyệt.
3. Kiểm tra miền giá trị của điểm nguồn.
4. Chuẩn hóa, giữ nguyên độ chính xác để tính.
5. Kiểm tra ngưỡng thành phần trên giá trị chuẩn hóa chưa làm tròn.
6. Nhân trọng số, cộng thành T.
7. Làm tròn T thành điểm tổng kết chính thức.
8. Kết luận đạt/không đạt theo đủ các điều kiện.
9. Quy đổi điểm chữ và hệ 4 theo bảng tương ứng.
```

Sơ đồ dưới đây phân biệt **chưa được chốt** với **đã đủ dữ kiện nhưng không đạt**. Chỉ nhánh nguồn hợp lệ đi vào phép tính; nhánh không đạt CK vẫn giữ tổng điểm tính được để giải thích, nhưng công bố F/0 theo chính sách của ví dụ.

```mermaid
flowchart TD
    A["Lần đăng ký và phạm vi chương trình"] --> B{"Xác định được chính sách áp dụng?"}
    B -->|Không| C["Chờ xác minh căn cứ, không chốt"]
    B -->|Có| D{"Nguồn đã duyệt, hợp lệ và đầy đủ?"}
    D -->|Không| E["Chờ bổ sung hoặc xử lý dữ liệu"]
    D -->|Có| F["Chuẩn hóa điểm, giữ độ chính xác"]
    F --> G["Ghi nhận điều kiện CK trước làm tròn"]
    G --> H["Nhân trọng số, cộng và làm tròn tổng kết"]
    H --> I{"CK chuẩn hóa đạt 4,00?"}
    I -->|Không| J["Giữ tổng điểm, kết luận không đạt, F/0"]
    I -->|Có| K["Tra bảng điểm chữ và hệ 4"]
    J --> L["Phê duyệt, công bố phiên bản và lưu nguồn"]
    K --> L
```

Làm tròn để hiển thị và làm tròn để ra quyết định là hai việc khác nhau. Nếu màn hình hiển thị 7,8 thay cho 7,75 thì không được lấy 7,8 làm đầu vào bước sau, trừ khi chính sách chủ động quy định như vậy.

### Ví dụ tại ranh giới

Trong ví dụ này, half-up nghĩa là với điểm không âm, chữ số kế tiếp từ 5 trở lên làm tăng chữ số được giữ:

| Giá trị chưa làm tròn | Sau làm tròn hai chữ số |
|---:|---:|
| 7,124 | 7,12 |
| 7,125 | 7,13 |
| 6,995 | 7,00 |

Chính sách Sao Mai dùng **điểm tổng kết chính thức** để tra bảng chữ. Vì vậy 6,995 trở thành 7,00 rồi được tra ở khoảng từ 7,00. Một cơ sở khác có thể tra bảng trước khi làm tròn; đó là quy tắc khác, không được trộn với ví dụ này.

Riêng ngưỡng CK được kiểm tra **trước làm tròn**. Nếu một phép chuẩn hóa cho ra 3,999 thì chưa đạt ngưỡng CK 4,00, dù một ô hiển thị làm tròn có thể hiện 4,00. Màn hình phải làm rõ trạng thái không đạt ngưỡng, tránh để con số hiển thị che mất lý do.

Đặc tả cần có các ca sát ngưỡng, không chỉ một ví dụ đẹp như 8,0. Cũng phải thống nhất cách tính số thập phân; sai lệch kỹ thuật không được làm đổi kết quả tại ranh giới.

## 8. Điểm tổng kết cao chưa chắc đạt học phần

### 8.1. Phân biệt trọng số với điều kiện chặn

Giả sử một sinh viên có:

- QT = 20/20 → 10/10.
- DA = 40/40 → 10/10.
- CK = 39/100 → 3,9/10.

Tổng kết là:

```text
10 × 0,20 + 10 × 0,30 + 3,9 × 0,50 = 6,95
```

Điểm tổng kết chính thức 6,95 vượt ngưỡng 4,00 nhưng CK chưa đạt 4,00. Sinh viên **không đạt** theo SM-ASMT-2026.1.

Nếu chỉ tra 6,95 trong bảng quy đổi thông thường sẽ cho ra một mức đạt sai. Hồ sơ phải giữ được đồng thời:

- Điểm tổng kết tính được: 6,95.
- Kết luận: không đạt.
- Lý do: không đạt ngưỡng CK.
- Điểm chữ/hệ 4 được công bố: F/0 theo quy tắc điều kiện chặn của ví dụ.

Không sửa điểm số 6,95 thành 0 để che điều kiện chặn. Điểm 0 ở hệ 4 trong trường hợp này là kết quả quy đổi theo chính sách, không phải điểm thi gốc.

### 8.2. Bảng quy đổi minh họa

Nếu đã đủ dữ liệu và thỏa ngưỡng CK, Sao Mai tra điểm tổng kết chính thức như sau:

| Khoảng điểm hệ 10 | Điểm chữ | Điểm hệ 4 | Kết luận |
|---|---|---:|---|
| 8,50 ≤ điểm ≤ 10,00 | A | 4 | Đạt |
| 7,00 ≤ điểm < 8,50 | B | 3 | Đạt |
| 5,50 ≤ điểm < 7,00 | C | 2 | Đạt |
| 4,00 ≤ điểm < 5,50 | D | 1 | Đạt |
| 0,00 ≤ điểm < 4,00 | F | 0 | Không đạt |

Bảng cần bao phủ toàn miền, không có khoảng hở và không chồng lấn. Không dùng “7–8,5” và “8,5–10” nếu chưa nói 8,5 thuộc khoảng nào.

Bảng này không có nghĩa điểm hệ 4 bằng điểm hệ 10 nhân 0,4. Với An, 7,13 được quy đổi thành B và 3 điểm hệ 4, không phải 2,852.

Nếu cơ sở có A+, B+, thang 100 hoặc đánh giá đạt/không đạt, phải dùng đúng bảng của cơ sở và đúng phiên bản. Không bổ sung các mức đó vào ví dụ chỉ để giống một trường quen thuộc.

## 9. Trạng thái điểm và kết quả chưa hoàn tất

### 9.1. Không ép mọi trạng thái vào một con số

| Tình huống | Dữ liệu cần giữ | Có được chốt điểm tổng kết ngay không? |
|---|---|---|
| Bài đã chấm và duyệt, được 0 | Điểm 0, nguồn chấm, phê duyệt | Có thể, nếu đủ các thành phần khác |
| Chưa có điểm CK | Chưa có kết quả nguồn hợp lệ | Không |
| Điểm đã nhập nhưng chưa duyệt | Điểm dự kiến và trạng thái chờ duyệt | Không theo phương án này |
| Vắng thi đang chờ xét lý do | Trạng thái vắng, hồ sơ xử lý | Không tự gán 0 |
| Được duyệt hoãn thi | Quyết định hoãn và lần thi dự kiến | Chờ kết quả hợp lệ |
| Vắng không phép đã có quyết định xử lý | Quyết định và cách xử lý theo chính sách | Chỉ chốt theo quyết định có hiệu lực |
| Rút học phần hợp lệ | Trạng thái của lần đăng ký | Không coi là F bằng cách điền 0 |
| Được miễn một hoạt động | Quyết định miễn và phương án áp dụng | Phải có quy tắc tính được phê duyệt |

Nếu một chính sách quy định vắng không phép bị tính 0, điểm 0 phải được sinh từ quyết định hợp lệ và giữ lý do. Nó không giống người dự thi thực sự làm bài đạt 0 điểm.

### 9.2. Vì sao không tự phân bổ lại trọng số?

Giả sử CK chưa có, QT và DA của An đã có. Tổng đóng góp hiện có là 4,025.

- Hiển thị 4,025 như điểm cuối cùng là sai vì thiếu 50% trọng số.
- Chia 4,025 cho 0,50 để thành 8,05 cũng sai nếu chưa có quy tắc phân bổ lại.
- Hiển thị kết quả “chưa hoàn tất”, kèm QT và DA đã xác nhận, mới phản ánh đúng dữ kiện.

Nếu sinh viên được miễn một hoạt động, cơ sở có thể cho dùng phương án thay thế hoặc phân bổ lại theo quyết định. Tuy nhiên, đó là một biến thể được phê duyệt, có phạm vi và phiên bản, không phải cách “sửa thiếu dữ liệu” tự động.

Một chỉ số tạm tính phục vụ theo dõi học tập phải ghi rõ “tạm tính” và không được đi vào bảng điểm chính thức, điều kiện tiên quyết hoặc xét tốt nghiệp như kết quả đã chốt.

## 10. Thi lại, học lại và phúc khảo

### 10.1. Thi lại trong cùng lần đăng ký

Giả sử Sao Mai cho phép một lần thi lại CK trong REG-AN-01. Chính sách giả định quy định:

- Giữ QT và DA đã được duyệt của chính lần đăng ký đó.
- Dùng kết quả CK của lần thi lại hợp lệ, không tự lấy điểm cao nhất.
- Lần thi bị hủy hoặc chưa duyệt không được thay kết quả đang có.
- Không có trần điểm riêng cho thi lại trong tình huống này.
- Công bố phiên bản tổng kết mới; giữ phiên bản trước để truy vết.

Nếu EX-AN-02 có CK = 80/100 thì:

```text
T mới = 8,5 × 0,20 + 7,75 × 0,30 + 8,0 × 0,50
      = 1,700 + 2,325 + 4,000
      = 8,025
Điểm chính thức = 8,03
Quy đổi = B / 3
```

Không cộng điểm EX-AN-01 và EX-AN-02 như hai thành phần CK khác nhau. Cũng không lấy trung bình hai lần thi nếu văn bản không quy định.

“Lấy lần hợp lệ sau” trong ví dụ là một lựa chọn chính sách, không phải mặc định chung của giáo dục. Nếu cơ sở quy định lấy điểm cao nhất hoặc áp trần điểm thi lại, phải mô tả chính xác đối tượng bị áp trần, thứ tự áp dụng và cách bảo lưu.

### 10.2. Học lại là lần đăng ký mới

Khi An đăng ký lại ở kỳ sau, cần tạo REG-AN-02 với lớp, phương án đánh giá và kết quả riêng.

Không chuyển QT = 17 và DA = 31 của REG-AN-01 sang lần mới chỉ vì cùng mã học phần. Việc bảo lưu điểm thành phần chỉ được thực hiện nếu chính sách và quyết định cụ thể cho phép, kèm phạm vi và thời hạn.

Có ba câu hỏi độc lập:

1. REG-AN-01 có kết quả gì?
2. REG-AN-02 có kết quả gì?
3. Kết quả nào được dùng cho tích lũy, học bổng, xét tiên quyết hoặc tốt nghiệp?

Câu thứ ba cần quy tắc chọn kết quả của chương trình và cơ sở. Không xóa kết quả lần cũ sau khi chọn lần mới, và không mặc định mọi mục đích đều chọn cùng một lần.

### 10.3. Phúc khảo thay đổi nguồn, không thay lịch sử

Xét **nhánh độc lập**, không cộng dồn với ví dụ thi lại: sau phúc khảo EX-AN-01, điểm CK của An được duyệt từ 62 lên 68/100.

```text
T sau phúc khảo = 1,700 + 2,325 + 6,8 × 0,50
               = 7,425
Điểm chính thức mới = 7,43
Chênh lệch so với 7,13 = +0,30
Điểm chữ/hệ 4 vẫn là B / 3
```

Hồ sơ cần giữ điểm trước, điểm sau, lần thi được phúc khảo, quyết định, người phê duyệt và thời điểm hiệu lực. Không tạo một lần thi mới chỉ để ghi điểm sau phúc khảo.

Nếu bảng điểm đã khóa, việc điều chỉnh phải đi qua quy trình có thẩm quyền. Sau khi duyệt, cần xác định những kết quả phụ thuộc phải tính lại: điểm trung bình, điều kiện học tiếp, xét học vụ hoặc hồ sơ tốt nghiệp đang xử lý. Không tự hủy quyết định học vụ đã ban hành chỉ vì điểm thay đổi; cần đúng quy trình xử lý tác động.

## 11. Công nhận tín chỉ không đồng nghĩa có điểm số quy đổi

Khi công nhận tín chỉ từ cơ sở khác hoặc từ học tập trước đó, phải tách:

- Học phần nguồn và thang điểm nguồn.
- Học phần đích trong chương trình áp dụng cho sinh viên.
- Số tín chỉ được công nhận.
- Quyết định tương đương và phạm vi công nhận.
- Cách thể hiện trên bảng điểm.
- Có đưa vào điểm trung bình hay chỉ tính hoàn thành tín chỉ không.

Ví dụ, Sao Mai công nhận CSDL203 cho một sinh viên K2026 bằng ký hiệu CR, không có điểm hệ 4 và không đưa vào điểm trung bình theo quyết định minh họa. Không điền CR = 10 hoặc CR = 4 để tiện tính.

Nếu sinh viên có học phần khác 3 tín chỉ được 3 điểm hệ 4, còn CSDL203 được CR và bị loại khỏi cả tử lẫn mẫu của điểm trung bình trong ví dụ, thì:

```text
Điểm trung bình phần có tính điểm = (3 tín chỉ × 3) / 3 tín chỉ = 3,00
```

Không chia cho 6 tín chỉ vì sẽ làm giảm điểm trung bình dù CR không mang điểm 0.

Ngược lại, khi chính sách cho phép quy đổi điểm nguồn, cần lưu bảng quy đổi và phiên bản được phê duyệt. Không dùng công thức tuyến tính để chuyển mọi thang điểm quốc tế sang hệ 10 nếu chưa có căn cứ tương đương.

Công nhận đủ tín chỉ cho học phần cũng chưa tự trả lời tất cả câu hỏi về tiên quyết: chương trình có thể yêu cầu kết quả tối thiểu hoặc điều kiện bổ sung. Phải kiểm tra yêu cầu đúng phiên bản, không suy ra chỉ từ con số tín chỉ.

## 12. Dữ liệu và kiểm soát nghiệp vụ cần đặc tả

### 12.1. Hồ sơ tối thiểu để giải thích một điểm

| Nhóm | Thông tin cần có |
|---|---|
| Phạm vi học tập | Sinh viên, chương trình áp dụng, khóa, học phần, kỳ, lớp, lần đăng ký |
| Căn cứ | Mã cơ sở, chính sách và phiên bản, phương án đánh giá và phiên bản |
| Thành phần | Hoạt động, thang đo, điểm gốc, trạng thái, nguồn kết quả, người duyệt |
| Thi | Lần thi, kết quả được chọn, căn cứ chọn/thay thế |
| Tính toán | Điểm chuẩn hóa, trọng số, tổng chưa làm tròn, quy tắc làm tròn |
| Kết luận | Điểm chính thức, điều kiện chặn, đạt/không đạt, điểm chữ/hệ 4 |
| Lịch sử | Phiên bản kết quả, công bố, sửa đổi, quyết định phúc khảo hoặc điều chỉnh |

Không nhất thiết phải hiện mọi dữ liệu này trên một màn hình. Tuy nhiên, hệ thống và quy trình phải giải thích được chúng khi sinh viên, giảng viên hoặc phòng đào tạo yêu cầu.

### 12.2. Kiểm tra cấu hình trước khi công bố phương án

- Tổng trọng số bằng đúng 100% theo độ chính xác đã quy định.
- Mỗi thang số có giới hạn hợp lệ; điểm tối đa lớn hơn 0.
- Mọi hoạt động có trọng số đều có quy tắc lấy điểm nguồn.
- Đã chỉ rõ điều kiện thành phần không được bù bằng điểm khác.
- Bảng quy đổi không có khoảng hở hoặc chồng lấn.
- Quy tắc thiếu điểm, miễn, hoãn, vi phạm và rút học phần đã có căn cứ.
- Đã chỉ rõ thứ tự chuẩn hóa, làm tròn, kiểm tra ngưỡng và quy đổi.
- Phạm vi chương trình, khóa, lớp và kỳ không mâu thuẫn.
- Mọi thay đổi sau khi sinh viên đã đăng ký hoặc được thông báo phải theo quy trình và điều khoản chuyển tiếp của cơ sở.

Nếu trọng số 20% + 30% + 60% = 110%, không tự chia mỗi số cho 110 để “sửa”. Đó là lỗi cấu hình cần người có thẩm quyền xử lý.

### 12.3. Kiểm tra trước khi chốt kết quả

- Sinh viên có lần đăng ký hợp lệ cho kết quả đang xét.
- Điểm không bị gắn nhầm lớp hoặc nhầm lần học.
- Kết quả đầu vào đã được duyệt, chưa bị hủy.
- Không lấy hai kết quả thay thế nhau làm hai thành phần cộng dồn.
- Các ngưỡng đã được đánh giá trên đúng giá trị và đúng thứ tự.
- Chưa hoàn tất không bị chuyển thành không đạt chỉ vì thiếu dữ liệu.
- Kết quả sau chốt giữ được dấu vết nguồn và căn cứ chính sách.

Thay đổi lịch học, tranh suất cuối hoặc danh sách chờ không được tạo ra điểm cho người chưa có lần đăng ký có hiệu lực. Sau khi đăng ký được xác nhận, kết quả thuộc đúng lần đăng ký đó; việc học ghép hoặc chuyển lớp cần giữ liên kết và quyết định chuyển, không sao chép điểm tùy ý giữa các danh sách.

## 13. Ca kiểm chứng nghiệp vụ

Bộ ca sau kiểm tra ngữ nghĩa, không thay cho quy trình kiểm thử phần mềm đầy đủ.

| Ca | Dữ kiện | Kết quả mong đợi theo chính sách ví dụ |
|---|---|---|
| Bình thường | QT 17/20, DA 31/40, CK 62/100 | 7,13; đạt; B/3 |
| Đạt đúng ngưỡng | QT 8/20, DA 16/40, CK 40/100 | 4,00; đạt; D/1 |
| Không đạt ngưỡng thi | QT 20/20, DA 40/40, CK 39/100 | 6,95; không đạt do CK; F/0 |
| Thiếu điểm | QT 17/20, DA 31/40, CK chưa có | Chưa hoàn tất; không chốt điểm chữ/hệ 4 |
| Vượt thang | CK 101/100 | Báo dữ liệu không hợp lệ; không âm thầm cắt điểm |
| Thi lại | Cùng REG-AN-01, CK lần hợp lệ sau là 80/100 | 8,03; B/3; giữ lịch sử lần trước |
| Phúc khảo độc lập | CK EX-AN-01 đổi từ 62 thành 68/100 | Phiên bản mới 7,43; B/3; giữ 7,13 trong lịch sử |
| Công nhận không có điểm | Quyết định CR, không tính trung bình | Tính hoàn thành theo quyết định; không bịa điểm số |

Bổ sung các ca ranh giới cho từng bảng chính thức: ngay dưới ngưỡng, đúng ngưỡng, ngay trên ngưỡng và giá trị làm tròn có thể vượt ngưỡng. Nếu cơ sở đổi phiên bản, chạy cùng dữ liệu qua từng phiên bản phù hợp để chứng minh sự khác biệt là do chính sách, không do sai nguồn điểm.

## Sản phẩm mẫu: hồ sơ chốt kết quả có thể giải thích

**Đầu vào:** An có lần đăng ký REG-AN-01 đang có hiệu lực tại CSDL203-01, HK1-2026-2027; thuộc K2026, CTDT-CNTT-2026.1 của Sao Mai. Phương án CSDL203-DG-01 phiên bản 1 và chính sách SM-ASMT-2026.1 đã được xác nhận áp dụng. QT 17/20, DA 31/40 và CK 62/100 của EX-AN-01 đều đã duyệt, không bị hủy. Không có thưởng, miễn hay bảo lưu thành phần.

**Luồng đầu-cuối:** xác nhận phạm vi → kiểm tra nguồn → chuẩn hóa → kiểm tra CK → tính và làm tròn tổng → quy đổi → người có thẩm quyền duyệt công bố → lưu phiên bản. Hồ sơ nghiệp vụ hoàn chỉnh để chuyển cho bộ phận quản lý điểm gồm:

| Thành phần hồ sơ | Giá trị hoặc kết luận cần lưu |
|---|---|
| Phạm vi | Sao Mai; K2026; CTDT-CNTT-2026.1; CSDL203; HK1-2026-2027; CSDL203-01; REG-AN-01 |
| Căn cứ | SM-ASMT-2026.1; CSDL203-DG-01 phiên bản 1 |
| Nguồn được chọn | QT 17/20 đã duyệt; DA 31/40 đã duyệt; CK EX-AN-01 62/100 đã duyệt |
| Chuẩn hóa và đóng góp | QT 8,5 × 0,20 = 1,700; DA 7,75 × 0,30 = 2,325; CK 6,2 × 0,50 = 3,100 |
| Điều kiện CK | 6,2 ≥ 4,00 trước làm tròn: đạt ngưỡng |
| Tổng và quy đổi | T = 7,125; half-up hai chữ số thành 7,13; B; hệ 4 là 3 |
| Kết luận | Đạt vì tổng chính thức ≥ 4,00 và đạt ngưỡng CK |
| Công bố | KQ-REG-AN-01-v1; người duyệt và thời điểm công bố lấy từ hồ sơ phê duyệt thực tế, không tự điền khi chưa duyệt |
| Dấu vết | Giữ nguồn điểm, căn cứ áp dụng và trạng thái phê duyệt; gắn thông tin công bố sau khi thực sự được phê duyệt |

Quy tắc quyết định kèm hồ sơ, xét từ trên xuống và dừng ở dòng đầu tiên thỏa điều kiện:

| Ưu tiên | Điều kiện | Xử lý |
|---:|---|---|
| 1 | Chưa xác nhận lần đăng ký hoặc chính sách áp dụng | Dừng chốt, xác minh phạm vi; không chọn đại chính sách mới nhất |
| 2 | Thiếu nguồn, chưa duyệt, bị hủy hoặc vượt thang | Chờ xử lý nguồn; không gán điểm 0 hay phân bổ lại trọng số |
| 3 | Nguồn hợp lệ nhưng CK chuẩn hóa < 4,00 | Tính và giữ tổng chính thức; kết luận không đạt, F/0 do điều kiện chặn |
| 4 | CK ≥ 4,00 nhưng tổng chính thức < 4,00 | Không đạt, F/0 theo bảng quy đổi |
| 5 | CK ≥ 4,00 và tổng chính thức ≥ 4,00 | Đạt; tra đúng khoảng D/C/B/A theo bảng, rồi duyệt công bố |

**Ba lựa chọn thiết kế cần bảo vệ:**

1. Giữ riêng thang gốc, chuẩn hóa và đóng góp để giải thích đúng vì sao DA 31/40 chỉ đóng góp 2,325, không phải 31 điểm vào tổng kết.
2. Ghi điều kiện CK riêng với điểm tổng để không sửa tổng thành 0 khi không đạt ngưỡng thi; đây là hai sự thật nghiệp vụ khác nhau.
3. Đóng gói nguồn và căn cứ trong mỗi phiên bản để tính lại lịch sử không phụ thuộc một cấu hình hiện tại đã bị sửa. Phiên bản công bố mới không được làm mất hồ sơ cũ.

**Ngoại lệ cùng đầu vào học tập:** nếu CK 62/100 mới nhập nhưng chưa duyệt, áp dụng dòng 2. Hồ sơ chuyển sang “chưa hoàn tất”, giữ QT/DA đã duyệt và CK dự kiến có nhãn riêng, không công bố 7,13/B/3. Khi CK được duyệt, kiểm tra lại nguồn và phạm vi trước khi chốt; không coi việc từng hiển thị điểm dự kiến là phê duyệt.

**Điều chỉnh độc lập sau công bố:** nếu quyết định phúc khảo hợp lệ đổi EX-AN-01 thành 68/100, lập KQ-REG-AN-01-v2: T = 7,425 → 7,43; vẫn B/3, đạt. Giữ v1 = 7,13 và liên kết quyết định với v2; không tạo lần thi mới. Nhánh này không ghép với EX-AN-02 của ví dụ thi lại.

## Bài thực hành

Vẫn dùng chính sách và phương án Sao Mai ở trên. Bốn bài dưới đây độc lập, tăng từ tính điểm đến xử lý nguồn và thiết kế quyết định:

1. Bình có QT = 16/20, DA = 28/40, CK = 45/100. Tính điểm chính thức, kiểm tra điều kiện và quy đổi.
2. Chi có QT = 20/20, DA = 36/40; CK được nhập 70/100 nhưng đang chờ duyệt. Đã được chốt điểm học phần chưa? Có thể kết luận Chi đạt chỉ vì điểm dự kiến cao không?
3. Dũng học lại ở kỳ sau. Nhân viên đề nghị lấy QT và DA cũ, ghép với CK mới vì “vẫn cùng mã học phần”. Cần kiểm tra gì trước khi chấp nhận?

4. Thiết kế bảng quyết định chốt điểm cho hai hồ sơ độc lập ở CSDL203-01, đều được xác nhận thuộc phạm vi SM-ASMT-2026.1. Hà có REG-HA-01 hiệu lực, QT = 20/20, DA = 40/40, CK = 39,99/100 đã duyệt; phương án cho phép CK nhập đến hai chữ số thập phân. Giang còn trong danh sách chờ, chưa có lần đăng ký hiệu lực, nhưng bảng nháp đã có QT = 17/20, DA = 31/40, CK = 62/100. Đầu ra: mỗi hồ sơ có kết luận, điểm được/không được công bố và lý do; viết hai tiêu chí nghiệm thu cho ranh giới CK và quyền chốt khi chưa đăng ký.

Đừng dùng quy chế của một trường bạn từng học để lấp chỗ trống của tình huống.

<details>
<summary>Đáp án gợi ý 4 bài thực hành</summary>

**Bài 1 — Hồ sơ Bình:**

```text
QT chuẩn hóa = 8,0; đóng góp = 1,60
DA chuẩn hóa = 7,0; đóng góp = 2,10
CK chuẩn hóa = 4,5; đóng góp = 2,25
T = 5,95 → điểm chính thức 5,95
CK ≥ 4,00 và tổng kết ≥ 4,00 → đạt
Quy đổi = C / 2
```

**Bài 2 — Hồ sơ Chi:** chưa đủ điều kiện chốt vì CK chưa được duyệt. Có thể hiển thị điểm dự kiến với nhãn rõ ràng theo quyền truy cập, nhưng không biến nó thành kết quả chính thức để xét đạt, tiên quyết hoặc tốt nghiệp. Điểm dự kiến 2,00 + 2,70 + 3,50 = 8,20 không thay thế phê duyệt nguồn.

**Bài 3 — Hồ sơ Dũng:** kiểm tra lần đăng ký mới, phương án đánh giá mới, chính sách bảo lưu, thời hạn, hoạt động được bảo lưu và quyết định có thẩm quyền. Nếu chưa có căn cứ, không ghép điểm. Nếu được phép, mỗi thành phần bảo lưu vẫn phải truy vết về nguồn và quyết định, không giả thành bài chấm mới. Cùng mã học phần không chứng minh hai lần đăng ký dùng chung kết quả.

**Bài 4 — Bảng quyết định và nghiệm thu:**

| Hồ sơ | Phân tích | Kết quả được công bố sau phê duyệt |
|---|---|---|
| Hà | CK = 3,999 < 4,00; T = 2 + 3 + 1,9995 = 6,9995; làm tròn tổng thành 7,00 | Điểm tổng 7,00; không đạt do CK; F/0. Không công bố B/3 chỉ vì tổng tròn thành 7,00 |
| Giang | Chưa có lần đăng ký hiệu lực; bảng nháp không tạo tư cách nhận kết quả học phần | Không chốt điểm học phần, không công bố 7,13/B/3; chuyển xác minh hồ sơ đăng ký và nguồn nháp |

- **Given** CK hợp lệ 39,99/100 và QT/DA tối đa như hồ sơ Hà, **When** chốt theo SM-ASMT-2026.1, **Then** CK được xét trên 3,999 và kết quả là không đạt dù tổng chính thức bằng 7,00. Lý do: chỉ tổng được làm tròn trước quy đổi.
- **Given** người học còn ở danh sách chờ như Giang, **When** yêu cầu chốt điểm, **Then** từ chối chốt do chưa có lần đăng ký hiệu lực và lưu lý do xử lý, không tạo điểm chính thức. Lý do: số điểm trong bảng nháp không chứng minh quyền ghi nhận kết quả.

</details>

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa mô tả nghiệp vụ |
|---|---|---|
| Dùng một trường “điểm” cho mọi thang | 8/10 bị hiểu như 8/100 | Ghi hoạt động và thang gốc: DA 31/40, không chỉ “31 điểm” |
| Cộng điểm gốc khác thang | Trọng số bị biến đổi ngoài ý muốn | Chuẩn hóa theo phương án rồi mới nhân trọng số; QT 17/20 thành 8,5 × 0,20 |
| Coi điểm hệ 4 là phép nhân tuyến tính | Điểm tích lũy sai | Tra bảng đúng phiên bản: 7,13 → B/3, không phải 2,852 |
| Làm tròn ở mọi bước hiển thị | Sai kết quả tại ranh giới | Giữ giá trị tính toán chưa làm tròn; không lấy số hiển thị 7,8 thay DA 7,75 để tính tiếp |
| Điểm trống thành 0 | Chưa chấm bị hiểu là không đạt | Giữ trạng thái “chưa có CK”; dừng chốt, không sinh CK = 0 khi chưa có căn cứ |
| Chỉ xét tổng kết, bỏ ngưỡng thành phần | Đạt sai dù không đạt CK | Ghi điều kiện CK trước làm tròn: tổng 6,95 nhưng CK 3,9 thì không đạt, F/0 |
| “Thi lại lấy điểm cao nhất” mặc định | Áp sai chính sách | Với SM-ASMT-2026.1, chọn CK lần hợp lệ sau trong cùng lần đăng ký; giữ định danh lần được chọn |
| Học lại ghi đè lần học trước | Mất lịch sử và sai xét tích lũy | Giữ REG-AN-01 và REG-AN-02 riêng; chỉ bảo lưu thành phần có quyết định, rồi xét quy tắc chọn kết quả |
| Phúc khảo sửa trực tiếp không lưu phiên bản | Không giải thích được điểm đã công bố | Giữ EX-AN-01, quyết định 62 → 68 và các phiên bản tổng kết 7,13 → 7,43 |
| CR được nhập thành 0 hoặc 10 | Sai điểm trung bình và kết luận học vụ | Ghi CR không có điểm số; theo ví dụ, loại cả điểm và tín chỉ CR khỏi phép tính trung bình |
| Dùng chính sách mới nhất cho mọi khóa | Thay đổi kết quả lịch sử sai căn cứ | Xác nhận khóa, chương trình và chuyển tiếp; chỉ dùng SM-ASMT-2026.1 khi hồ sơ được xác nhận thuộc phạm vi |

## Câu hỏi tự kiểm tra

1. Vì sao hoạt động chấm trên 100 điểm không mặc nhiên chiếm tỷ trọng lớn hơn hoạt động chấm trên 20 điểm?
2. Điểm 0 đã duyệt và CK chưa có điểm khác nhau thế nào khi chốt kết quả?
3. Vì sao hồ sơ không đạt ngưỡng CK vẫn cần giữ điểm tổng số học đã tính được?
4. Phúc khảo và thi lại có tạo cùng một loại thay đổi về lần thi không?
5. Vì sao điểm hệ 4 không thể luôn tính bằng điểm hệ 10 nhân 0,4?
6. Một học phần được công nhận CR có mặc nhiên thỏa mọi điều kiện tiên quyết không?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Thang gốc mô tả cách chấm, trọng số mô tả mức đóng góp. Phải chuẩn hóa về thang chung rồi nhân trọng số đã duyệt; nếu cộng điểm gốc, ta tự thay trọng số bằng tỷ lệ điểm tối đa.
2. Điểm 0 đã duyệt là nguồn hợp lệ có giá trị số 0, còn thiếu CK là chưa có nguồn đủ điều kiện. Hồ sơ thứ hai không được chốt theo ví dụ, vì gán 0 sẽ biến tình trạng chưa hoàn tất thành kết luận không đạt.
3. Tổng và điều kiện chặn trả lời hai câu hỏi khác nhau. Giữ tổng giúp giải thích kết quả và kiểm tra lại; ghi F/0 do ngưỡng CK không có nghĩa xóa tổng hoặc sửa điểm thi nguồn.
4. Không. Phúc khảo điều chỉnh kết quả của chính lần thi được xem xét và tạo phiên bản kết quả học phần mới sau duyệt; thi lại có lần thi khác trong cùng lần đăng ký theo chính sách. Không được tạo lần thi giả để lưu điểm phúc khảo.
5. Bảng quy đổi có các khoảng rời rạc và có thể có điều kiện chặn. Ví dụ 7,13 thành B/3, không phải 2,852; phải tra đúng bảng và phiên bản, không nội suy tuyến tính.
6. Không. Quyết định CR có thể chỉ công nhận hoàn thành tín chỉ, còn chương trình theo khóa có thể đòi mức kết quả tối thiểu hay điều kiện bổ sung. Cần đối chiếu phạm vi quyết định và đúng phiên bản điều kiện tiên quyết.

</details>

## Checklist nghiệm thu

- [ ] Gắn mỗi hồ sơ điểm với đúng học phần, lớp học phần, kỳ học và lần đăng ký có hiệu lực; không chốt cho người còn danh sách chờ.
- [ ] Xác nhận cơ sở, chương trình theo khóa, chính sách và phiên bản phương án áp dụng, kể cả trường hợp học ghép hoặc chuyển chương trình.
- [ ] Ghi miền điểm hợp lệ, thang gốc và quy tắc chuẩn hóa của từng hoạt động; phát hiện vượt thang thay vì âm thầm cắt điểm.
- [ ] Kiểm tra tổng trọng số đúng 100%; không tự cân lại một cấu hình sai như 110%.
- [ ] Chỉ lấy kết quả nguồn đã duyệt, chưa bị hủy; tách điểm 0 khỏi thiếu điểm, vắng, hoãn và rút học phần.
- [ ] Xác định bước làm tròn và giá trị dùng xét từng ngưỡng; có ca CK ngay dưới, đúng và trên 4,00.
- [ ] Kiểm tra bảng quy đổi phủ toàn miền và không chồng lấn; xác định rõ giá trị đúng ranh giới thuộc khoảng nào.
- [ ] Ghi cả tổng điểm và lý do không đạt khi ngưỡng thành phần không thỏa; không sửa tổng thành 0 để che điều kiện chặn.
- [ ] Giữ liên kết đúng lần thi được chọn khi thi lại; học lại có lần đăng ký riêng và chỉ bảo lưu theo căn cứ được duyệt.
- [ ] Giữ điểm trước/sau phúc khảo, quyết định và phiên bản công bố; xác định kết quả học vụ phụ thuộc cần rà soát lại.
- [ ] Tách CR khỏi điểm số; xác nhận cả tử và mẫu khi tính trung bình, cùng điều kiện tiên quyết theo chương trình.
- [ ] Chỉ công bố sau phê duyệt và lưu người duyệt, thời điểm, nguồn điểm, phiên bản; không lấy con số tạm tính làm kết quả chính thức.

## 16. Tổng kết

Thang điểm của học phần là một chuỗi quyết định có căn cứ: **chọn đúng nguồn → đọc đúng thang → chuẩn hóa → nhân trọng số → kiểm tra điều kiện → làm tròn đúng bước → quy đổi → công bố có phiên bản**.

Một mô tả đạt yêu cầu phải giúp người đọc trả lời được cả “ra bao nhiêu điểm” lẫn “vì sao có kết luận này”. Đặc biệt, kết quả phải gắn với đúng lần đăng ký, lần thi, chương trình của khóa và phiên bản chính sách của cơ sở đào tạo. Không một công thức cộng điểm nào tự giải quyết được những ranh giới đó.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu quy định về đánh giá kết quả học tập, tính điểm, học lại và công nhận kết quả; khi áp dụng phải kiểm tra văn bản sửa đổi và quy chế cụ thể của cơ sở, không coi SM-ASMT-2026.1 là quy định trong Thông tư. Nguồn chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **European Commission — ECTS Users’ Guide 2015.** Tra cứu phân biệt tín chỉ, kết quả học tập, đánh giá, bảng phân bố điểm và công nhận tín chỉ; không suy ra một công thức tuyến tính quy đổi mọi thang điểm quốc tế. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech Consortium — OneRoster, phần Gradebook Service.** Tra cứu cách biểu diễn danh mục cột điểm, kết quả và thang điểm trong trao đổi dữ liệu giáo dục; dùng để kiểm tra ý nghĩa của dữ liệu điểm, không dùng chuẩn trao đổi này thay quy chế học vụ của trường. Nguồn chính thức: [1EdTech Standards](https://www.1edtech.org/standards).

