# Tỷ lệ vắng hẹn và đổi lịch theo kênh đặt và khung giờ

> **Trọng tâm bài học:** Muốn so sánh theo kênh đặt và khung giờ, phải cố định đơn vị đếm, nhóm phiếu quan sát, cách phân nhóm và điểm chốt. **Nguyên tắc cốt lõi:** Luôn trình bày tử số cùng mẫu số riêng của từng chỉ tiêu; tỷ lệ chênh nhau chưa chứng minh kênh đặt hoặc dải giờ gây ra chênh lệch.

## Mục tiêu học tập

- Phân biệt số phiếu từng đổi lịch với số lần đổi lịch.
- Chọn đúng mẫu số cho vắng hẹn và cho đổi lịch trong một nhóm phiếu cố định.
- Lập bảng hai chiều theo kênh gốc và dải gốc, đối chiếu tổng và làm tròn đúng.
- Giải thích ảnh hưởng của cơ cấu nhóm, dữ liệu chưa chốt và việc thay đổi quy ước báo cáo.
- Kiểm chứng một bản báo cáo minh họa bằng số đếm, điều kiện mẫu số bằng không và chú thích giới hạn diễn giải.

## 1. Phạm vi của báo cáo

Trong báo cáo vận hành của cơ sở y tế, hai con số “vắng hẹn” và “đổi lịch” trả lời hai câu hỏi khác nhau. Vắng hẹn mô tả kết cục hành chính đã được ghi nhận của một phiếu đặt đủ điều kiện quan sát; đổi lịch mô tả lịch sử thay đổi của phiếu. Một phiếu có thể từng đổi lịch rồi cuối cùng được ghi nhận vắng. Vì vậy không thể cộng hai tỷ lệ thành một tỷ lệ “không thực hiện”.

Bài chỉ tính toán mô tả trên **phiếu đặt hành chính hoàn toàn giả lập**. Mã phiếu là nhãn mờ, không liên kết với cá nhân hoặc dữ liệu thật. Phiếu đặt không đồng nghĩa với hồ sơ, lượt thực hiện dịch vụ, chỉ định hay kết quả; không dùng các đối tượng đó thay mẫu số của bài. Không suy luận về tình trạng chuyên môn hoặc chất lượng chuyên môn từ trạng thái phiếu.

“Kênh K-A”, “kênh K-B”, “kỳ A”, “kỳ B” và ba dải tương đối D1, D2, D3 đều do bài tự đặt. Các dải chỉ biểu thị thứ tự trước, giữa, sau trong một trục minh họa; **không ánh xạ ra giờ, ngày, ca làm việc hoặc lịch thật**. Số liệu không phải mức chuẩn của ngành. Bài không đưa ra chính sách bố trí nhân lực, ưu tiên, hạn chế tiếp cận, phí, bảo hiểm hay hướng dẫn triển khai hệ thống.

## 2. Chốt câu hỏi trước khi tính tỷ lệ

### 2.1. Đơn vị và nhóm phiếu cố định

Đơn vị đếm trong bài là **một phiếu đặt hành chính giả lập được theo dõi xuyên suốt các lần đổi lịch**. Đây là quy ước cho bộ thẻ học tập, không phải thiết kế dữ liệu của một phần mềm.

Nhóm G gồm các phiếu đã xác nhận trước mốc T0, với dải dự kiến ban đầu thuộc kỳ A. T0 là mốc khóa thành viên nhóm. T1 là mốc kết thúc quan sát, sau phần kỳ A cần đối chiếu; kỳ B nằm ngoài kỳ A và chưa thuộc quan sát kết cục của bài. T0, T1 chỉ là các nhãn tương đối, không có thời gian thực.

Sau khi khóa G:

- Một phiếu vẫn thuộc G dù được chuyển sang kỳ B hoặc được hủy.
- Phiếu mới được thêm sau T0 không tự gia nhập G.
- Phiếu vốn có dải gốc ngoài kỳ A nhưng chuyển vào A không thuộc G. Bài không phải báo cáo tất cả phiếu có dải cuối cùng nằm trong A.
- Các bản chụp lặp của cùng một thẻ không làm tăng số phiếu.
- Không ghép các phiếu khác nhau để suy ra số cá nhân; bài không có dữ kiện cho phép suy luận đó.

Câu hỏi chính được đặt tên đầy đủ là: **“Trong nhóm phiếu G, tỷ lệ vắng trên phần đã chốt đủ điều kiện và tỷ lệ từng đổi lịch, phân theo kênh gốc × dải gốc, tại T1 là bao nhiêu?”**

### 2.2. Phân nhóm gốc khác với phân nhóm cuối

| Chiều báo cáo | Quy ước sử dụng trong bài | Điều không được trộn vào |
|---|---|---|
| Kênh gốc | K-A hoặc K-B được ghi trên phiếu tại T0 | Kênh thực hiện một lần sửa phiếu |
| Dải gốc | D1, D2 hoặc D3 tại T0 | Dải cuối sau khi đổi lịch |
| Kết cục | Nhãn hành chính được cung cấp tại T1 | Suy đoán từ việc thiếu một nhãn khác |
| Lịch sử đổi | Có ít nhất một thay đổi dải/kỳ được xác nhận giữa T0 và T1 | Lần xem thẻ, sửa lỗi gõ hoặc yêu cầu đổi chưa xác nhận |

Ví dụ, thẻ M-017 có kênh gốc K-A, dải gốc D1, sau đó chuyển D2 rồi D3. Thẻ vẫn được phân vào ô K-A × D1 cho cả hai tỷ lệ. Nếu kết cục cuối của thẻ thuộc kỳ A là vắng, tử số vắng tăng một; tử số từng đổi cũng tăng một; số lần đổi tăng hai. Đây chỉ là ví dụ giải thích cách đếm, **không cộng thêm vào bộ số liệu ở mục 5**.

Một báo cáo khác có thể phân vắng theo dải cuối. Khi đó phải đổi tên góc nhìn, dựng lại các ô và mẫu số tương ứng. Không lấy tử số phân theo dải cuối chia cho mẫu số phân theo dải gốc.

## 3. Định nghĩa tử số, mẫu số và phần chưa chốt

### 3.1. Các nhãn hành chính của bài

Tại T1, mỗi phiếu của G nằm trong đúng một nhóm kết cục sau:

| Ký hiệu | Nhãn dùng trong bộ thẻ | Ý nghĩa đếm |
|---|---|---|
| H | Hủy trước dải cuối | Phiếu đã có nhãn hủy hợp lệ trước dải cuối của chính phiếu trong mô phỏng |
| X | Chuyển ra ngoài kỳ A | Phiếu còn hiệu lực nhưng dải cuối thuộc kỳ B; chưa dùng để đánh giá vắng trong A |
| U | Chưa chốt | Dải cuối thuộc A nhưng chưa có nhãn kết cục xác nhận tại T1 |
| C | Có mặt theo ghi nhận hành chính | Phiếu có nhãn có mặt đã chốt; không biểu thị hoàn tất dịch vụ |
| V | Vắng theo ghi nhận hành chính | Phiếu có nhãn vắng đã chốt; không suy ra bằng cách thiếu nhãn có mặt |

Các nhãn trên là quy ước của tình huống. Trong tài liệu thuật ngữ, HL7 FHIR R4 cũng tách các trạng thái như **booked**, **cancelled**, **noshow** và **arrived**. Việc tách trạng thái là điểm tham khảo; HL7 không quy định bộ mẫu số hoặc cách chia dải minh họa của bài. [Nguồn: HL7 FHIR R4 AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html).

Nếu một thẻ có hai nhãn kết cục mâu thuẫn tại cùng bản chốt, đó là lỗi cần làm rõ trong bộ thẻ, không phải một trường hợp được tính vào hai nhóm. Không tự chọn nhãn có lợi cho tỷ lệ.

### 3.2. Công thức

Gọi N là số phiếu trong nhóm hoặc ô đang xét. Gọi R là số phiếu có ít nhất một lần đổi dải/kỳ được xác nhận trong cửa sổ quan sát. Khi nhãn kết cục đã phân loại nhất quán:

```text
N = H + X + U + C + V
E = C + V = N - H - X - U

Tỷ lệ vắng trên phiếu đã chốt = V / E × 100%
Tỷ lệ phiếu từng đổi lịch     = R / N × 100%
Độ đầy đủ chốt kết cục        = E / (N - H - X) × 100%
```

E là phần đủ điều kiện và đã chốt, không phải toàn bộ N. H và X không biến mất khỏi nhóm G; chỉ không nằm trong mẫu số đánh giá vắng của bài. U vẫn phải hiện trong bảng để người đọc thấy phần thiếu.

Nếu E bằng 0, tỷ lệ vắng là **không tính được**, không ghi 0%. Nếu N bằng 0, tỷ lệ từng đổi cũng không tính được. Nếu N − H − X bằng 0, độ đầy đủ chốt kết cục không tính được. Khi U lớn hơn 0, tỷ lệ vắng phải mang nhãn tạm tính trên phần đã chốt, vì phần chưa chốt có thể làm kết quả khác đi.

### 3.3. Vì sao đổi lịch không cùng mẫu số với vắng hẹn?

R đo sự kiện đã xảy ra trong lịch sử của nhóm G, nên mẫu số của tỷ lệ đổi là N cố định. E chỉ phục vụ kết cục vắng đã chốt. Lấy R chia E sẽ loại các phiếu chuyển kỳ dù chính các phiếu đó có đổi lịch, làm sai câu hỏi ban đầu.

Các điểm cần phân biệt:

- Một phiếu đổi ba lần chỉ góp **một** vào R; ba là số sự kiện đổi, một chỉ tiêu khác.
- Một phiếu chuyển sang kỳ B góp một vào R và nằm trong X. Không ghi phiếu đó là vắng của A.
- Một phiếu đổi trong A rồi bị hủy có thể nằm đồng thời trong R và H, vì một bên là lịch sử, bên kia là kết cục.
- Một phiếu đổi trong A rồi có nhãn vắng có thể nằm đồng thời trong R và V.
- Đổi rồi quay lại dải gốc vẫn là từng đổi, nếu các thay đổi đã được xác nhận. So sánh dải đầu với dải cuối không đủ để đếm R.
- Một yêu cầu đổi bị rút trước xác nhận không được tính vào R của bài.

Do đó không có đẳng thức “N = R + V + C + H + X”. R giao với các nhóm kết cục, không phải một nhánh kết cục thứ sáu.

## 4. Luồng phân tích hành chính

```mermaid
flowchart TD
    A["Nhóm phiếu G cố định tại T0"] --> B["Giữ kênh gốc và dải gốc"]
    B --> C["Phân nhãn kết cục tại T1"]
    C --> D["H: hủy trước dải cuối"]
    C --> E["X: chuyển ra ngoài kỳ A"]
    C --> F["U: chưa chốt"]
    C --> G["C: có mặt và V: vắng đã chốt"]
    G --> H["E đủ điều kiện bằng C cộng V"]
    A --> I["Đếm phiếu từng đổi trong cửa sổ quan sát"]
    H --> J["V chia E khi E lớn hơn 0"]
    I --> K["R chia N khi N lớn hơn 0"]
    J --> L["Trình bày tỷ lệ cùng số đếm và giới hạn"]
    K --> L
```

Sơ đồ là cách đối chiếu bảng thẻ học tập, không phải máy trạng thái phần mềm hoặc quy trình tự động sửa lịch. Hai nhánh tính tỷ lệ dùng chung nhóm G và cách phân ô, nhưng không dùng chung mẫu số.

## 5. Sản phẩm mẫu: báo cáo trên 400 phiếu giả lập

### 5.1. Dữ kiện

Nhóm G có 400 phiếu, khóa tại T0. Mỗi phiếu có kênh gốc và dải gốc. Các nhãn H, X, U, C, V dưới đây đã được cung cấp tại T1. U bằng 0 ở cả sáu ô. Trong tình huống này, toàn bộ X đều là chuyển kỳ đã xác nhận trong cửa sổ T0–T1, nên X là một phần của R.

| Kênh gốc | Dải gốc | N | H | X | U | C | V | R |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| K-A | D1 | 100 | 10 | 10 | 0 | 72 | 8 | 20 |
| K-A | D2 | 60 | 6 | 4 | 0 | 40 | 10 | 18 |
| K-A | D3 | 40 | 4 | 6 | 0 | 21 | 9 | 16 |
| K-B | D1 | 60 | 6 | 4 | 0 | 45 | 5 | 6 |
| K-B | D2 | 100 | 10 | 10 | 0 | 64 | 16 | 15 |
| K-B | D3 | 40 | 4 | 6 | 0 | 21 | 9 | 10 |
| **Tổng** | | **400** | **40** | **40** | **0** | **263** | **57** | **85** |

Trong mỗi dòng, H + X + U + C + V bằng N. Tổng R là 85 phiếu, không phải 85 lần đổi. Vì X bằng 40, có 45 phiếu từng đổi nhưng không kết thúc ở nhãn X; bảng này chưa cho biết 45 phiếu đó chia vào H, C, V thế nào.

### 5.2. Tính từng ô trước khi tổng hợp

| Kênh × dải gốc | E = C + V | V/E | Tỷ lệ vắng | R/N | Tỷ lệ từng đổi |
|---|---:|---:|---:|---:|---:|
| K-A × D1 | 80 | 8/80 | 10,00% | 20/100 | 20,00% |
| K-A × D2 | 50 | 10/50 | 20,00% | 18/60 | 30,00% |
| K-A × D3 | 30 | 9/30 | 30,00% | 16/40 | 40,00% |
| K-B × D1 | 50 | 5/50 | 10,00% | 6/60 | 10,00% |
| K-B × D2 | 80 | 16/80 | 20,00% | 15/100 | 15,00% |
| K-B × D3 | 30 | 9/30 | 30,00% | 10/40 | 25,00% |

Ví dụ ở K-A × D2:

```text
E = 60 - 6 - 4 - 0 = 50
Vắng = 10/50 × 100% = 20,00%
Từng đổi = 18/60 × 100% = 30,00%
```

Hai tỷ lệ 20% và 30% không cộng thành 50% phiếu “có vấn đề”. Bảng không cung cấp phần giao R với V nên cũng chưa tính được số phiếu “từng đổi hoặc vắng”.

### 5.3. Tổng theo kênh

| Kênh gốc | N | E | V | R | Tỷ lệ vắng | Tỷ lệ từng đổi |
|---|---:|---:|---:|---:|---:|---:|
| K-A | 200 | 160 | 27 | 54 | 16,88% | 27,00% |
| K-B | 200 | 160 | 30 | 31 | 18,75% | 15,50% |
| **Tổng** | **400** | **320** | **57** | **85** | **17,81%** | **21,25%** |

Tổng vắng tính bằng 57/320; tổng từng đổi tính bằng 85/400. Không lấy trung bình cộng sáu tỷ lệ. Riêng K-A, trung bình cộng 10%, 20%, 30% là 20%, khác tỷ lệ đúng 27/160 = 16,875% do E của ba ô không bằng nhau.

Chênh lệch vắng giữa K-B và K-A bằng 18,75% − 16,875% = **1,875 điểm phần trăm**, hiển thị 1,88 điểm phần trăm. Giữ số chưa làm tròn khi trừ; không trừ các ô đã hiển thị để lấy kết quả cuối. “Điểm phần trăm” không đồng nghĩa với “phần trăm thay đổi tương đối”.

### 5.4. Tổng theo dải gốc

| Dải gốc | N | E | V | R | Tỷ lệ vắng | Tỷ lệ từng đổi |
|---|---:|---:|---:|---:|---:|---:|
| D1 | 160 | 130 | 13 | 26 | 10,00% | 16,25% |
| D2 | 160 | 130 | 26 | 33 | 20,00% | 20,63% |
| D3 | 80 | 60 | 18 | 26 | 30,00% | 32,50% |
| **Tổng** | **400** | **320** | **57** | **85** | **17,81%** | **21,25%** |

Bảng dải gốc không nói các kết cục vắng xảy ra ở dải cuối nào. Một phiếu thuộc D1 gốc có thể đã chuyển sang D3 trước kết cục. Muốn trả lời câu hỏi theo dải cuối phải lập góc nhìn riêng.

### 5.5. Bộ đầu ra và lý do chọn cách trình bày

Bộ báo cáo học tập hoàn chỉnh gồm bảng đầu vào ở mục 5.1, sáu ô tính ở mục 5.2, hai bảng tổng ở mục 5.3–5.4 và chú thích sau:

> **Bản minh họa G-T1:** Nhóm G khóa tại T0; đơn vị là phiếu đặt giả lập, phân theo kênh gốc × dải gốc. Tại T1: N = 400; H = 40; X = 40; U = 0; C = 263; V = 57; R = 85. Vắng trên phần đã chốt: 57/320 = 17,81%; từng đổi: 85/400 = 21,25%; đầy đủ chốt kết cục: 320/320 = 100,00%. Dải và mốc chỉ là nhãn tương đối; tỷ lệ không phải mức chuẩn và không giải thích nguyên nhân.

Bốn điểm phân tích thiết kế báo cáo:

1. **Khóa nhóm trước khi chia ô:** Giữ cả H và X trong N để tử số R không bị mất các phiếu từng đổi. Chọn một tập gốc duy nhất giúp kiểm tra tổng 400 mà không thay tập quan sát giữa hai chỉ tiêu.
2. **Tách kết cục khỏi lịch sử:** H, X, U, C, V phân chia toàn bộ N thành các nhóm không giao nhau; R có thể giao với các kết cục. Giữ R ở cột riêng để không tạo một “kết cục thứ sáu” hoặc cộng hai tỷ lệ.
3. **Dùng số đếm trước phần trăm:** Bảng sáu ô cho phép truy lại các tổng 57/320 và 85/400. Cộng tử và mẫu trước khi chia tránh việc các ô mẫu nhỏ được tính ngang với ô mẫu lớn.
4. **Giữ góc nhìn gốc và chú thích cơ cấu:** Đặt tên chiều gốc trong cả bảng chi tiết lẫn bảng tổng giúp không lấy tử số ở dải cuối chia mẫu số ở dải gốc. Chú thích cơ cấu nhóm giải thích giới hạn so sánh mà không quy nguyên nhân cho kênh.

### 5.6. Tiêu chí đối chiếu và nhánh ngoại lệ

Đây là tiêu chí nghiệm thu **bài làm và bảng minh họa**, không phải điều kiện tiếp nhận, phục vụ hay điều chỉnh hoạt động thật.

| Mã | Cho trước (Given) | Khi đối chiếu (When) | Kết quả mong đợi (Then) |
|---|---|---|---|
| AC-1 | Sáu dòng ở mục 5.1 | Cộng nhóm kết cục và các dòng | Mỗi dòng có H + X + U + C + V = N; tổng N = 400, E = 320, V = 57, R = 85 |
| AC-2 | Cùng nhóm G-T1 | Lập hai tỷ lệ toàn nhóm | Ghi riêng 57/320 = 17,81% và 85/400 = 21,25%; không dùng 85/320 |
| AC-3 | Hai bảng kênh và dải gốc | So tổng với sáu ô | Tổng N, E, V, R khớp; chênh vắng hai kênh là 1,88 điểm phần trăm sau khi tính trên số chưa làm tròn |
| AC-4 | Một bản chụp lặp của thẻ đã có trong G, không phải phiếu mới | Đối chiếu thành viên bộ thẻ | Vẫn đếm một phiếu; không cộng bản chụp vào N hoặc đếm lại R |
| AC-5 | Một biến thể đề có U lớn hơn 0 hoặc E bằng 0 | Viết nhãn của chỉ tiêu vắng | Với E lớn hơn 0 ghi tạm tính trên phần đã chốt; với E bằng 0 ghi không tính được, không ghi 0% |

Nhánh ngoại lệ khác: nếu đề biến thể cho hai nhãn kết cục mâu thuẫn trên cùng thẻ tại T1, bài làm phải ghi rõ chưa đủ dữ kiện để phân loại thẻ đó và đề nghị làm rõ dữ kiện giả lập. Không tự chọn một nhãn, không đếm thẻ hai lần và không gán phần chưa rõ thành có mặt hay vắng. Bảng gốc 400 phiếu ở mục 5.1 đã nhất quán; các ngoại lệ chỉ kiểm tra quy tắc đọc bộ thẻ, không làm thay đổi các số gốc.

## 6. Đọc kết quả mà không suy diễn nguyên nhân

### 6.1. Chênh lệch tổng có thể đến từ cơ cấu nhóm

Tỷ lệ vắng tổng của K-B cao hơn K-A, nhưng **trong từng dải gốc, tỷ lệ vắng của hai kênh giống nhau**: D1 đều 10%, D2 đều 20%, D3 đều 30%.

Khác biệt nằm ở cơ cấu mẫu số E:

- K-A có 80 phiếu đã chốt ở D1 và 50 ở D2.
- K-B có 50 phiếu đã chốt ở D1 và 80 ở D2.
- Hai kênh cùng có 30 ở D3.

K-B có tỷ trọng lớn hơn ở dải gốc có tỷ lệ vắng cao hơn trong bộ số liệu. Do đó, mô tả đúng là “tỷ lệ tổng khác nhau cùng với cơ cấu dải gốc khác nhau”, không phải “kênh K-B gây vắng nhiều hơn”. Kênh và dải chỉ là chiều phân nhóm; bài không có thiết kế để kết luận quan hệ nhân quả.

Một phép kiểm tra số học phụ là dùng cùng trọng số 1/3 cho ba dải ở cả hai kênh: (10% + 20% + 30%)/3 = 20% cho mỗi kênh. Đây là **tỷ lệ minh họa đã áp trọng số bằng nhau**, không thay thế tỷ lệ quan sát 16,88% và 18,75%, không phải mức đích hoặc khuyến nghị vận hành.

### 6.2. Tỷ lệ thấp trên mẫu nhỏ không tự nó ổn định

Một ô độc lập có 1 phiếu vắng trên 5 phiếu đã chốt cho kết quả 20%; một ô khác có 20/100 cũng là 20%. Hai tỷ lệ có cùng giá trị nhưng không cùng quy mô số đếm. Với ô 1/5, chỉ một thay đổi nhãn đã làm tỷ lệ thay đổi đáng kể. Luôn giữ phân số cạnh tỷ lệ, tránh xếp hạng chỉ từ phần trăm.

### 6.3. Chưa chốt không phải là không vắng

Xét bộ thẻ **độc lập**: N = 12, H = 1, X = 1, U = 2, C = 6, V = 2. Không cộng bộ này vào 400 phiếu.

- E = 6 + 2 = 8; tỷ lệ vắng trên phần đã chốt là 2/8 = 25%.
- Tổng có thể chốt trong A là 12 − 1 − 1 = 10; độ đầy đủ là 8/10 = 80%.
- Nếu hai phiếu U đều thành có mặt, tỷ lệ cuối là 2/10 = 20%.
- Nếu hai phiếu U đều thành vắng, tỷ lệ cuối là 4/10 = 40%.

Khoảng 20%–40% chỉ là biên số học theo hai giả định cực trị cho đúng hai nhãn còn thiếu, không phải khoảng tin cậy thống kê. Không tự gán hai phiếu U là có mặt để báo cáo 20% như kết quả đã chốt.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hậu quả trên báo cáo | Cách đối chiếu trong bài tập |
|---|---|---|
| Lấy số phiếu tạo mới trong A làm N trong khi G khóa trước T0 | Nhóm quan sát bị thay giữa tử và mẫu | Chỉ đếm thành viên G đã khóa; phiếu thêm sau T0 không đưa vào N hay tử số của G |
| Đếm mọi bản chụp thẻ hoặc mọi lần đổi như một phiếu | N và R bị phóng đại | Đếm mã thẻ học tập duy nhất, tách số sự kiện |
| Coi nhãn chưa chốt là vắng | Tăng V không có căn cứ | Giữ U riêng, chỉ nhận V được cung cấp |
| Coi nhãn có mặt là hoàn tất dịch vụ | Đánh đồng kế hoạch hành chính với kết quả thực hiện | Đổi câu “C phiếu hoàn tất dịch vụ” thành “C phiếu có nhãn có mặt hành chính” |
| Loại phiếu X khỏi cả mẫu số N của đổi lịch | Bỏ chính phần có đổi kỳ | Giữ N cố định, chỉ loại X khi tính E |
| Dùng dải cuối cho tử và dải gốc cho mẫu | Ô không còn cùng một tập phiếu | Phân lại cả tử và mẫu theo dải gốc; ghi rõ góc nhìn gốc ở tiêu đề cột |
| Cộng tỷ lệ vắng với tỷ lệ đổi | Vừa trộn hai mẫu số vừa đếm lặp phiếu thuộc cả R và V | Trình bày V/E và R/N riêng; không tính hợp nếu thiếu số giao |
| Lấy trung bình các tỷ lệ ô | Mỗi ô được cân nặng như nhau dù mẫu số khác | Cộng tử, cộng mẫu rồi chia |
| Bỏ ô thiếu kênh/dải để bảng đẹp hơn | Tổng chi tiết không khớp tổng nhóm | Giữ nhóm “chưa phân loại” riêng nếu đề có |
| So hai bản báo cáo khác điểm chốt mà không ghi phiên bản | Kết quả thay đổi không giải thích được | Ghi nhãn điểm chốt, nhãn bản báo cáo và số đếm thay đổi; không ghi đè bản trước |

HL7 FHIR R4 phân biệt bản đặt hẹn với đối tượng theo dõi lượt thực hiện. Đây là căn cứ thuật ngữ cho việc không thay số phiếu bằng số lượt hoặc ngược lại; bài không mô tả triển khai các tài nguyên đó. [Nguồn: HL7 FHIR R4 Appointment, Boundaries and Relationships](https://www.hl7.org/fhir/R4/appointment.html#bnr).

## 7. Trình bày một kết luận có thể kiểm chứng

Một đoạn kết luận phù hợp với dữ kiện ở mục 5:

> Trong nhóm G gồm 400 phiếu đặt giả lập, tại T1 có 320 phiếu đủ điều kiện và đã chốt kết cục của A. Có 57 phiếu vắng, tương ứng 17,81%; 85/400 phiếu từng đổi lịch, tương ứng 21,25%. Phân theo kênh gốc, tỷ lệ vắng của K-A là 27/160 = 16,88% và K-B là 30/160 = 18,75%. Chênh lệch tổng là 1,88 điểm phần trăm, trong khi tỷ lệ trong từng dải gốc của hai kênh bằng nhau. Kết quả mô tả bộ thẻ minh họa, không chứng minh nguyên nhân và không dùng để suy ra biện pháp áp dụng cho thực tế.

Để người đọc tự kiểm chứng, phần chú thích của bảng cần có:

- Nhóm G và đơn vị một phiếu; không phải số cá nhân, số lượt hoặc số dịch vụ.
- Kênh gốc, dải gốc và nghĩa của D1–D3 hoàn toàn giả lập.
- T0, T1 và cửa sổ ghi nhận đổi lịch.
- Công thức V/E và R/N; số H, X, U bị loại khỏi E nhưng vẫn thuộc N.
- Quy tắc đếm một lần cho R; chưa biết phần giao giữa R và V.
- Hai chữ số thập phân khi hiển thị; tính trên số gốc trước làm tròn.
- Nhãn tạm tính nếu còn U; không có ngưỡng đánh giá chất lượng hoặc khuyến nghị thay đổi lịch.

Nếu bản chốt được sửa vì một nhãn giả lập bị nhập sai, giữ bản trước và mô tả số đếm thay đổi trong bản đối chiếu mới. Đây là lưu vết của kết quả báo cáo, không phải hướng dẫn sửa kết quả chuyên môn hoặc dữ liệu thật.

## Bài thực hành

Các bài độc lập, không cộng dữ kiện giữa các bài hoặc cộng vào bộ gốc 400 phiếu. Tất cả mã, nhãn và số đếm vẫn thuộc bộ thẻ học tập mờ, không đại diện cho cá nhân hay lịch thật.

### Bài 1 — Chọn mẫu số

Một ô thẻ độc lập có N = 50, H = 5, X = 5, U = 0, C = 32, V = 8, R = 15. Hãy tính E, tỷ lệ vắng và tỷ lệ từng đổi. Giải thích vì sao 8/50 không phải tỷ lệ vắng đã định nghĩa trong bài.

### Bài 2 — Khóa chiều phân nhóm

Thẻ giả lập M-309 có kênh gốc K-B, dải gốc D2. Trong cửa sổ quan sát, thẻ chuyển D3 rồi D1, cuối cùng có nhãn vắng trong A. Theo góc nhìn của bài, thẻ thuộc ô nào, góp bao nhiêu vào R, V và số lần đổi? Câu trả lời có cho biết kết quả thực hiện dịch vụ hay không?

### Bài 3 — Không đủ dữ kiện cho phép hợp

Trong một nhóm độc lập có N = 80, R = 20 và V = 8. Chưa biết số thẻ vừa từng đổi vừa vắng. Có được kết luận 28 phiếu thuộc ít nhất một trong hai nhóm không? Nếu không, nêu thông tin còn thiếu và biên số đếm có thể có.

### Bài 4 — Thiết kế bản đọc khi chưa có kết cục chốt

Một biến thể độc lập trên 400 thẻ giả lập có N = 400, H = 40, X = 40, U = 320, C = 0, V = 0 và R = 85. Các chiều gốc và thành viên nhóm đều đã xác định; mốc quan sát vẫn chỉ là nhãn tương đối. Không lấy số liệu này thay cho mục 5.

Hãy lập một dòng gồm E, tỷ lệ vắng, tỷ lệ từng đổi và độ đầy đủ chốt kết cục. Viết chú thích ngắn phân biệt “không tính được” với “0%”. Sau đó đề xuất hai tiêu chí nghiệm thu bản báo cáo học tập: một tiêu chí về mẫu số bằng không và một tiêu chí về việc giữ nguyên nhóm G, không đưa ra quyết định vận hành thật.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** E = 32 + 8 = 40. Tỷ lệ vắng = 8/40 = 20%; tỷ lệ từng đổi = 15/50 = 30%. 8/50 = 16% là tỷ trọng phiếu vắng trong toàn nhóm ban đầu, một chỉ tiêu khác vì có cả H và X trong mẫu số. Không đổi nhãn hai chỉ tiêu cho nhau.

**Bài 2:** Thuộc K-B × D2 theo chiều gốc. Góp một vào R, một vào V và hai vào số lần đổi. Kết cục chỉ là nhãn hành chính của phiếu; không cho biết kết quả thực hiện dịch vụ.

**Bài 3:** Không. Số phiếu thuộc R hoặc V bằng R + V − phần giao. Phần giao có thể từ 0 đến 8, nên số thuộc hợp có thể từ 20 đến 28. Chỉ được nêu 28 nếu biết phần giao bằng 0. Không đủ dữ kiện để xác định một giá trị duy nhất.

**Bài 4:** Dòng đầu ra là E = 0; vắng = không tính được; từng đổi = 85/400 = 21,25%; đầy đủ chốt kết cục = 0/320 = 0%. V/E là 0/0 nên không cho giá trị tỷ lệ; 0/320 có mẫu dương nên thực sự bằng 0%. Chú thích: “Chưa có phiếu đã chốt đủ điều kiện để tính vắng; không thể kết luận không có vắng. Từng đổi vẫn tính trên 400 thành viên gốc.” Hai tiêu chí phù hợp: (1) Cho E = 0, khi trình bày V/E thì phải ghi không tính được kèm số đếm, không hiển thị 0%; (2) Cho 40 phiếu X vẫn thuộc nhóm G, khi tính từng đổi thì giữ mẫu N = 400, không giảm còn 360. Hai tiêu chí chỉ kiểm tra bảng bài tập, không quy định quyền tiếp cận hay hoạt động thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn C không đủ để suy ra một dịch vụ đã hoàn tất?
2. Một phiếu mới tạo sau T0 nhưng có dải cuối trong A có tự gia nhập nhóm G của bài không? Vì sao?
3. Vì sao X được loại khỏi E nhưng vẫn được giữ trong mẫu số của tỷ lệ từng đổi?
4. Nếu hai kênh có tỷ lệ vắng giống nhau ở từng dải gốc, tại sao tỷ lệ tổng vẫn có thể khác nhau?
5. Có thể dùng chênh lệch tỷ lệ vắng tổng để khẳng định một kênh gây vắng nhiều hơn không? Cần ghi giới hạn nào?
6. Vì sao phải giữ nhãn phiên bản khi một số đếm giả lập được sửa, dù công thức tỷ lệ không đổi?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. C chỉ mô tả có mặt theo ghi nhận hành chính của phiếu. Lượt thực hiện và kết quả dịch vụ là đối tượng khác, nên đổi tên C thành “hoàn tất” sẽ bổ sung thông tin không có trong bộ thẻ.
2. Không. G khóa thành viên trước T0 theo dải gốc thuộc A; dùng dải cuối của phiếu thêm sau T0 sẽ chuyển sang một câu hỏi báo cáo khác.
3. Phiếu X chưa dùng để đánh giá kết cục vắng trong A nên không thuộc E. Tuy vậy, phiếu vẫn là thành viên G và có lịch sử đổi đã xác nhận trong cửa sổ, nên bỏ khỏi N sẽ thay nhóm gốc và làm sai R/N.
4. Các dải có thể chiếm tỷ trọng mẫu số E khác nhau giữa hai kênh. Tỷ lệ tổng là tỷ lệ có trọng số theo E, không phải trung bình cộng các phần trăm dải.
5. Không. Đây là mô tả bộ thẻ, không có thiết kế chứng minh nhân quả. Cần ghi khác biệt cơ cấu dải, quy ước nhóm và giới hạn dữ liệu; không từ chênh lệch suy ra biện pháp áp dụng thật.
6. Sửa số đếm có thể làm thay tử, mẫu hoặc cả hai. Nhãn phiên bản cùng phần mô tả thay đổi cho phép phân biệt hiệu chỉnh dữ kiện với thay đổi hiện tượng; không được để hai kết quả khác nhau cùng mang một nhãn mà không giải thích.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đây là phiếu hành chính giả lập có mã mờ; không có dữ liệu cá nhân, giờ, ngày hay lịch thật.
- [ ] Nêu thành viên G khóa tại T0, điểm chốt T1 và cửa sổ tính lịch sử đổi bằng nhãn tương đối.
- [ ] Dùng cùng kênh gốc × dải gốc cho tử và mẫu; không trộn góc nhìn dải cuối.
- [ ] Kiểm tra từng dòng có H + X + U + C + V = N và E = C + V.
- [ ] Đối chiếu tổng sáu ô gốc: N = 400, E = 320, V = 57, R = 85; bảng kênh và bảng dải đều khớp.
- [ ] Đặt V/E và R/N cạnh số đếm; một thẻ từng đổi nhiều lần chỉ góp một vào R.
- [ ] Thử nhánh U lớn hơn 0 và mẫu số bằng 0; phân biệt nhãn tạm tính, không tính được và 0%.
- [ ] Tính tổng từ số đếm và chênh lệch từ số chưa làm tròn; ghi đúng đơn vị điểm phần trăm.
- [ ] Không cộng hai tỷ lệ hoặc xác định hợp R với V khi chưa biết phần giao; không đổi nhãn C thành hoàn tất dịch vụ.
- [ ] Nêu cơ cấu nhóm và giới hạn nhân quả; không đưa ra mức đích, chính sách tiếp cận, bố trí nhân lực, phí hoặc khuyến nghị chuyên môn.
- [ ] Nếu thay dữ kiện giả lập, giữ bản trước cùng nhãn điểm chốt, phiên bản và mô tả số đếm thay đổi.
- [ ] Các nguồn tham khảo có tên và liên kết chính thức; tách rõ quy ước của bài khỏi nội dung nguồn ban hành.

## 8. Ghi nhớ

Tỷ lệ vắng cần một mẫu số phản ánh đúng phần phiếu đã chốt đủ điều kiện; tỷ lệ từng đổi cần một nhóm phiếu và cửa sổ lịch sử cố định. Kênh gốc và dải gốc phải giữ nhất quán từ tử số đến mẫu số. Báo cáo đáng tin là báo cáo cho người đọc thấy số đếm, phần chưa chốt và giới hạn của phép so sánh, không chỉ một phần trăm đứng riêng.

## Tài liệu tham khảo

- [HL7 FHIR R4 — AppointmentStatus, v4.0.1](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html): đối chiếu việc tách các nhãn trạng thái hẹn; không phải nguồn cho công thức tỷ lệ tự quy ước của bài.
- [HL7 FHIR R4 — Appointment, v4.0.1](https://www.hl7.org/fhir/R4/appointment.html): đối chiếu ranh giới khái niệm bản đặt hẹn với lượt thực hiện. Không sử dụng tài liệu làm hướng dẫn triển khai hệ thống trong bài này.
- [WHO — Toolkit for analysis and use of routine health facility data: general principles, 2023](https://www.who.int/publications/i/item/9789240063938): tra cứu các chủ đề mẫu số, chất lượng dữ liệu, trình bày và giới hạn diễn giải trong phân tích dữ liệu cơ sở y tế. Không phải nguồn ban hành công thức vắng/đổi hoặc mức chuẩn cho bộ thẻ của bài.

Toàn bộ nhóm phiếu, số đếm, dải tương đối, công thức báo cáo và tình huống luyện tập là dữ liệu và quy ước minh họa của bài, không phải quy định hoặc mức chuẩn được HL7 ban hành.
