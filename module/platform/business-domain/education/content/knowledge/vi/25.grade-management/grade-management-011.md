# Nghiệm thu trọng số, làm tròn và ngưỡng đạt ở giá trị biên

> **Trọng tâm:** Nghiệm thu riêng cấu hình trọng số, phép làm tròn và điều kiện đạt tại các giá trị ngay dưới, đúng bằng và ngay trên ngưỡng. **Nguyên tắc cốt lõi:** Chỉ kết luận từ bộ điểm đúng lần đăng ký, đúng lần thi và đúng phiên bản chính sách của cơ sở đào tạo; điểm hiển thị không được thay giá trị dùng để xét ngưỡng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phát hiện cấu hình trọng số đúng tổng nhưng sai phương án đánh giá.
2. Phân biệt độ chính xác đầu vào, độ chính xác tính toán và số chữ số hiển thị.
3. Tạo ca kiểm thử ngay dưới, đúng bằng và ngay trên ngưỡng.
4. Phân biệt không đạt, chưa đủ dữ liệu, chưa công bố và cấu hình không hợp lệ.
5. Kiểm tra lại kết quả sau phúc khảo mà không trộn lần đăng ký, lần thi hay phiên bản chính sách.

## 1. Vì sao phải nghiệm thu riêng các giá trị biên?

Trong quản lý điểm, “tính ra 5,00” chưa đủ để kết luận sinh viên đạt học phần. Kết quả còn phụ thuộc vào điểm nào được dùng để so ngưỡng, điều kiện tối thiểu của từng thành phần, mức chính xác được chấp nhận, trạng thái bảng điểm và phiên bản quy định học vụ.

Chỉ một thay đổi thứ tự xử lý cũng có thể làm thay đổi quyền lợi học tập:

- Tổng chưa làm tròn là 4,999, hiển thị thành 5,00. Nếu quy định so ngưỡng trên tổng chưa làm tròn thì vẫn không đạt.
- Tổng đủ 5,00 nhưng điểm thi kết thúc học phần thấp hơn ngưỡng bắt buộc thì vẫn không đạt.
- Điểm chưa có không đồng nghĩa với điểm 0. Tự thay bằng 0 hoặc tự chia lại trọng số đều có thể tạo kết quả sai.
- Hai lần đăng ký cùng một học phần không phải một bảng điểm chung để tùy ý lấy điểm thành phần cao nhất.

Bài này tập trung vào **nghiệm thu nghiệp vụ tính điểm**: chốt đầu vào, thứ tự tính, bảng kết quả kỳ vọng và tác động đến hồ sơ học tập. Không trình bày lại kỹ thuật BA tổng quát.

## 2. Bộ quy định giả định dùng xuyên suốt bài

Toàn bộ tên, mã và quy tắc dưới đây là **tình huống học tập giả định**, không phải quy chế chung của các trường. Khi làm việc thực tế, phải thay bằng quy định được cơ sở đào tạo phê duyệt, đúng đối tượng và phiên bản.

### 2.1. Phạm vi áp dụng

| Nội dung | Giá trị dùng trong tình huống |
|---|---|
| Cơ sở đào tạo | Cơ sở đào tạo An Minh |
| Chính sách điểm | CS-AM-DIEM-2026.1 |
| Chính sách đăng ký học tập liên quan | CS-AM-DK-2026.1 |
| Chương trình áp dụng | CT-CNTT-K2026.2, áp dụng cho khóa K2026 |
| Kỳ học | HK1-2026 |
| Học phần | HP-CSDL, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | LHP-CSDL-01, mở HP-CSDL trong HK1-2026 |
| Phương án đánh giá | PA-CSDL-01 phiên bản 1, gắn với lớp học phần trên |
| Ví dụ lần đăng ký | DK-9001, lần đăng ký học HP-CSDL của một sinh viên |
| Ví dụ lần thi | THI-DK9001-01, lần thi kết thúc học phần thứ nhất của DK-9001 |

Không lấy chính sách đang mới nhất trong hệ thống để tính lại mọi khóa. Mỗi kết quả phải truy ra bộ quy định thực sự áp dụng cho lần đăng ký đó. Việc chuyển một hồ sơ sang phiên bản khác cần quyết định áp dụng và phạm vi chuyển đổi rõ ràng.

### 2.2. Phân biệt các đối tượng trước khi chọn điểm

| Đối tượng | Ý nghĩa khi nghiệm thu |
|---|---|
| Học phần | Đơn vị kiến thức và số tín chỉ trong chương trình; không phải một lần tổ chức học cụ thể |
| Lớp học phần | Đợt mở học phần có lịch, giảng viên, người học và phương án đánh giá cụ thể |
| Kỳ học | Khoảng thời gian tổ chức đào tạo; cùng học phần có thể được mở ở nhiều kỳ |
| Lần đăng ký | Một lần sinh viên được xác nhận học một lớp học phần; học lại tạo lần đăng ký khác |
| Lần thi | Một lần dự thi thuộc lần đăng ký; thi lại không tự động tạo lần đăng ký học mới |
| Phiên bản kết quả | Bản tính và quyết định điểm của một lần đăng ký, có thể được điều chỉnh qua phúc khảo |

Một bản ghi điểm thi chỉ hợp lệ khi liên kết đúng sinh viên, lần đăng ký, lớp học phần, học phần, kỳ học và lần thi. Không tìm “điểm thi mới nhất của sinh viên” rồi ghép vào bất kỳ bảng điểm nào.

### 2.3. Quy tắc tính điểm của CS-AM-DIEM-2026.1

| Mã | Quy tắc giả định |
|---|---|
| Q1 | Ba thành phần bắt buộc: quá trình QT, giữa kỳ GK, thi kết thúc học phần CK |
| Q2 | PA-CSDL-01 v1 quy định QT 20,00%; GK 30,00%; CK 50,00%. Mỗi thành phần xuất hiện đúng một lần |
| Q3 | Điểm thành phần thuộc [0; 10], nhập tối đa hai chữ số thập phân. Ví dụ 7; 7,5; 7,50 hợp lệ và cùng nghĩa khi chuẩn hóa |
| Q4 | Từ chối đầu vào có độ chính xác vượt quy định. Không tự biến 2,999 thành 3,00 |
| Q5 | Chỉ tính kết luận khi đủ ba điểm hợp lệ và đã được duyệt. Thiếu điểm hoặc chờ quyết định xử lý là CHƯA ĐỦ ĐIỀU KIỆN KẾT LUẬN |
| Q6 | Tổng chưa làm tròn: S = QT × 0,20 + GK × 0,30 + CK × 0,50 |
| Q7 | Điểm hiển thị D được làm tròn S một lần đến hai chữ số thập phân, theo quy tắc nửa lên: chữ số thứ ba từ 5 trở lên thì tăng chữ số thứ hai |
| Q8 | Đạt về điểm khi đồng thời S ≥ 5,000000 và CK ≥ 3,00. So sánh S trước làm tròn; không dùng D thay S |
| Q9 | Không có điểm cộng, tự chia lại trọng số, làm tròn từng tích hay tự nâng điểm trong phạm vi phương án này |
| Q10 | Kết luận tính toán chỉ trở thành kết quả học vụ chính thức sau bước duyệt và công bố của cơ sở đào tạo |
| Q11 | Một điểm bị sửa qua phúc khảo tạo phiên bản kết quả mới, giữ nguồn điểm và kết quả cũ để đối chiếu |

Với dữ liệu không âm trong tình huống này, Q7 tương đương “ROUND_HALF_UP”. Không thay bằng quy tắc “nửa về số chẵn” chỉ vì công cụ bảng tính hoặc thư viện có sẵn tùy chọn đó.

**Phạm vi chưa được quy định:** tình huống không tự đặt quy tắc chọn điểm giữa nhiều lần thi, chọn kết quả tích lũy giữa các lần học lại, hay quy đổi điểm công nhận tín chỉ. Gặp các trường hợp này phải dùng chính sách bổ sung được phê duyệt; không suy ra từ Q8.

## 3. Nghiệm thu trọng số: đúng tổng chưa chắc đúng nghiệp vụ

### 3.1. Kiểm tra theo ba lớp

**Lớp 1: đúng cấu trúc.**

- Đủ ba mã QT, GK, CK; không thiếu hoặc lặp mã.
- Mỗi điểm được gắn đúng thành phần, không đổi chỗ GK và CK.
- Phương án thuộc đúng lớp học phần và đúng phiên bản.
- Không đưa điểm của lần đăng ký học lại vào lần đăng ký ban đầu.

**Lớp 2: đúng số học.**

- Mỗi trọng số nằm trong giới hạn cho phép.
- Tổng đúng 100,00%.
- Không dùng sai đơn vị: giá trị 20 phần trăm không phải hệ số nhân 20.
- Không chấp nhận tổng “gần bằng 100%” bằng một sai số tùy ý.

**Lớp 3: đúng phương án được phê duyệt.**

Cấu hình QT 40%, GK 10%, CK 50% vẫn có tổng 100% nhưng sai PA-CSDL-01 v1. Cấu hình 0%, 50%, 50% cũng có tổng 100% nhưng trái phương án có ba thành phần bắt buộc với trọng số đã xác định.

Nếu cơ sở đào tạo đổi phương án, đó là thay đổi nghiệp vụ có phiên bản, phạm vi và quyết định áp dụng; không phải thao tác “sửa cho tổng bằng 100”.

### 3.2. Dùng đơn vị nguyên để đối chiếu

Trong tình huống, một đơn vị trọng số bằng 0,01 điểm phần trăm:

| Thành phần | Trọng số phần trăm | Đơn vị nguyên |
|---|---:|---:|
| QT | 20,00% | 2.000 |
| GK | 30,00% | 3.000 |
| CK | 50,00% | 5.000 |
| Tổng | 100,00% | 10.000 |

Dấu chấm trong cột cuối là dấu phân nhóm hàng nghìn, không phải dấu thập phân.

Các ca cấu hình cần có:

| Cấu hình thử | Kỳ vọng |
|---|---|
| 2.000 / 3.000 / 5.000 | Hợp lệ, đúng PA-CSDL-01 v1 |
| 2.000 / 3.000 / 4.999 | Từ chối: tổng 9.999, thiếu 0,01 điểm phần trăm |
| 2.000 / 3.000 / 5.001 | Từ chối: tổng 10.001, vượt 0,01 điểm phần trăm |
| 4.000 / 1.000 / 5.000 | Từ chối: đúng tổng nhưng sai phương án |
| 0 / 5.000 / 5.000 | Từ chối: sai phương án, QT bị loại |
| Hai dòng QT, không có dòng GK | Từ chối dù tổng trọng số có thể đúng |
| 20,001% cho một thành phần | Từ chối vì vượt độ chính xác cấu hình của tình huống |
| Một trọng số âm, trọng số khác bù để tổng vẫn 100% | Từ chối, không chỉ kiểm tra tổng |

Không tự chuẩn hóa 20% / 30% / 49,99% thành một bộ trọng số mới có tổng 100%. Cách sửa đó thay đổi phương án mà không có quyết định nghiệp vụ.

## 4. Tách ba loại độ chính xác

### 4.1. Độ chính xác đầu vào

Điểm thành phần có tối đa hai chữ số thập phân. Đây là hợp đồng dữ liệu của tình huống, không phải quy tắc làm tròn tổng.

- 2,99: điểm hợp lệ, dưới ngưỡng CK.
- 3,00: điểm hợp lệ, đúng ngưỡng CK.
- 3,01: điểm hợp lệ, trên ngưỡng CK.
- 2,999: đầu vào không hợp lệ; không được làm tròn thành một điểm đủ ngưỡng.
- 10,01 và −0,01: đầu vào ngoài thang điểm.
- Ô trống, dấu gạch hoặc chữ “vắng”: không phải số 0 nếu chưa có quyết định quy đổi hợp lệ.

Giao diện có thể nhận dấu phẩy theo cách nhập tiếng Việt, nhưng tệp trao đổi cần quy định rõ dấu thập phân và định dạng cột. Một dấu phân cách bị hiểu sai không được biến thành điểm khác mà vẫn báo nhập thành công.

### 4.2. Độ chính xác tính toán

Để có kết quả đối chiếu độc lập, đổi điểm thành phần sang số phần trăm của một điểm:

- QT = 7,50 tương ứng qQT = 750.
- GK = 6,25 tương ứng qGK = 625.
- CK = 5,00 tương ứng qCK = 500.

Đặt:

```text
N = qQT × 2000 + qGK × 3000 + qCK × 5000
S = N / 1000000
```

Ví dụ:

```text
N = 750 × 2000 + 625 × 3000 + 500 × 5000
  = 1500000 + 1875000 + 2500000
  = 5875000

S = 5,875000
D = 5,88
S ≥ 5 và CK ≥ 3 → đạt về điểm
```

Mẫu số 1.000.000 đến từ 100 đơn vị điểm và 10.000 đơn vị trọng số. Đây là cách lập số kỳ vọng chính xác cho nghiệm thu, không bắt buộc thiết kế lưu trữ của mọi hệ thống phải giống nhau.

Với chính bộ trọng số 20/30/50 và điểm đầu vào hai chữ số, S thay đổi theo các bước có thể nhỏ đến 0,001. Vì vậy, có thể kiểm thử S = 4,999 một cách hợp lệ; không cần nhập một điểm thành phần có ba chữ số thập phân.

### 4.3. Độ chính xác hiển thị

D chỉ phục vụ hiển thị theo hai chữ số. Q8 vẫn xét trên S.

| S chính xác | D theo Q7 | Ý nghĩa |
|---:|---:|---|
| 4,994000 | 4,99 | Chưa tới điểm giữa để lên 5,00 |
| 4,995000 | 5,00 | Đúng điểm giữa, làm tròn nửa lên |
| 4,999000 | 5,00 | Hiển thị 5,00 nhưng S vẫn dưới ngưỡng đạt |
| 5,000000 | 5,00 | Đúng ngưỡng tổng |
| 5,004000 | 5,00 | Trên ngưỡng tổng, chưa lên 5,01 |
| 5,005000 | 5,01 | Phân biệt nửa lên với nửa về số chẵn |
| 9,995000 | 10,00 | Làm tròn hợp lệ đến đầu trên của thang điểm |

Từ S = 9,995 ra D = 10,00 không phải lý do để cho phép điểm đầu vào 10,01. Quy tắc làm tròn và giới hạn dữ liệu là hai kiểm tra khác nhau.

## 5. Chốt thứ tự xử lý để không thay đổi kết luận

Thứ tự nghiệm thu theo CS-AM-DIEM-2026.1:

```mermaid
flowchart TD
    A["Xác định lần đăng ký và bộ chính sách"] --> B{"Đúng liên kết và phương án đánh giá?"}
    B -->|Không| C["Chặn tính và công bố; báo lỗi liên kết hoặc cấu hình"]
    B -->|Có| D{"Đủ điểm hợp lệ và đã duyệt?"}
    D -->|Không| E["Chưa đủ điều kiện kết luận; yêu cầu xử lý dữ liệu"]
    D -->|Có| F["Tính S chính xác; không làm tròn từng tích"]
    F --> G{"S từ 5 và CK từ 3 trở lên?"}
    G -->|Có| H["Kết luận đạt về điểm"]
    G -->|Không| I["Kết luận không đạt; lưu từng lý do"]
    H --> J["Làm tròn S một lần thành D"]
    I --> J
    J --> K["Lưu phiên bản kết quả và trạng thái duyệt"]
    K --> L{"Đã duyệt và công bố kết quả?"}
    L -->|Chưa| M["Chưa dùng bản mới cho học vụ chính thức"]
    L -->|Rồi| N["Kết quả có hiệu lực; cập nhật nơi sử dụng"]
```

Sơ đồ tách duyệt **điểm thành phần** trước khi tính với duyệt **phiên bản kết quả** trước khi công bố. Trường hợp thiếu điểm, chưa duyệt hoặc nhập sai độ chính xác đều phải xử lý nguồn dữ liệu trước; không biến thành kết luận sinh viên không đạt. Nhánh lỗi cấu hình cũng không được đi tiếp sang tính S.

Không làm tròn từng tích trước khi cộng. Ví dụ QT = 5,02; GK = 4,95; CK = 5,02:

```text
Tính đúng:
1,004 + 1,485 + 2,510 = 4,999 → D = 5,00 → không đạt tổng

Làm tròn sai từng tích:
1,00 + 1,49 + 2,51 = 5,00
```

Nếu lấy tổng của các tích đã làm tròn để xét đạt, hệ thống sẽ cho qua một kết quả không đủ ngưỡng theo Q8.

Tương tự, không sửa điều kiện thành S ≥ 5 − ε để “né sai số”. Sai số của cách tính phải được giải quyết bằng biểu diễn số chính xác; không giải quyết bằng việc âm thầm hạ ngưỡng học vụ.

## 6. Ma trận nghiệm thu tại biên có đầy đủ dữ liệu đầu vào

Tất cả dòng dưới đây dùng PA-CSDL-01 v1. Ba điểm đều hợp lệ, đủ và đã duyệt. “Đạt/không đạt” là kết luận **về điểm**, chưa thay cho trạng thái công bố chính thức.

| Mã | QT | GK | CK | S chính xác | D | Kết luận kỳ vọng |
|---|---:|---:|---:|---:|---:|---|
| B01 | 5,02 | 4,90 | 5,04 | 4,994000 | 4,99 | Không đạt: S < 5 |
| B02 | 5,00 | 4,90 | 5,05 | 4,995000 | 5,00 | Không đạt: S < 5 |
| B03 | 5,02 | 4,95 | 5,02 | 4,999000 | 5,00 | Không đạt: S < 5 |
| B04 | 5,00 | 5,00 | 5,00 | 5,000000 | 5,00 | Đạt |
| B05 | 4,98 | 5,05 | 4,98 | 5,001000 | 5,00 | Đạt |
| B06 | 5,02 | 5,00 | 5,00 | 5,004000 | 5,00 | Đạt |
| B07 | 5,00 | 5,00 | 5,01 | 5,005000 | 5,01 | Đạt |
| B08 | 9,00 | 9,00 | 2,99 | 5,995000 | 6,00 | Không đạt: CK < 3 |
| B09 | 9,00 | 9,00 | 3,00 | 6,000000 | 6,00 | Đạt |
| B10 | 9,00 | 9,00 | 3,01 | 6,005000 | 6,01 | Đạt |
| B11 | 10,00 | 10,00 | 9,99 | 9,995000 | 10,00 | Đạt |
| B12 | 0,00 | 0,00 | 0,01 | 0,005000 | 0,01 | Không đạt |
| B13 | 0,00 | 0,00 | 0,00 | 0,000000 | 0,00 | Không đạt |
| B14 | 10,00 | 10,00 | 10,00 | 10,000000 | 10,00 | Đạt |

Các cặp phân biệt lỗi đáng giữ lại:

- B03/B04/B05 kiểm tra ngay dưới, đúng bằng, ngay trên ngưỡng tổng.
- B08/B09/B10 kiểm tra điều kiện CK độc lập với điều kiện tổng.
- B02/B07/B12 kiểm tra điểm giữa làm tròn, không chỉ các số xa biên.
- B03 chứng minh hai kết quả cùng hiển thị 5,00 có thể khác trạng thái đạt.
- B11/B13/B14 kiểm tra đầu trên và đầu dưới của thang điểm.

### Ca đầu vào không đủ điều kiện tính

| Mã | Dữ liệu hoặc tình trạng | Kỳ vọng |
|---|---|---|
| V01 | CK = 2,999 | Từ chối độ chính xác; không đổi thành 3,00 |
| V02 | QT = −0,01 hoặc GK = 10,01 | Từ chối thang điểm; không ép về 0 hoặc 10 |
| V03 | CK trống, QT = 9, GK = 9 | Chưa đủ điều kiện kết luận; không gán CK = 0, không chia lại 20/30 thành 40/60 |
| V04 | Đủ ba điểm nhưng CK chưa duyệt | Chưa đủ điều kiện kết luận theo Q5 |
| V05 | Điểm CK thuộc lần đăng ký khác | Từ chối liên kết; không chọn vì điểm cao hơn |
| V06 | Sinh viên đang trong danh sách chờ, chưa có đăng ký xác nhận | Không tạo kết quả chính thức cho một lần đăng ký chưa tồn tại hợp lệ |
| V07 | Có số hợp lệ nhưng tổng trọng số 99,99% | Chặn tính và công bố, báo cấu hình không hợp lệ |
| V08 | Giá trị nhập là chữ “vắng” | Giữ trạng thái xử lý theo hồ sơ; chưa phải một điểm số |

Các trạng thái “vắng có phép”, “vắng không phép” hoặc “miễn đánh giá” phải có quy tắc và quyết định xử lý tương ứng của An Minh. Chưa có quy tắc đó trong bộ dữ kiện thì không tự quyết định quy về 0, giữ điểm cũ hay miễn trọng số.

## 7. Viết tiêu chí chấp nhận có thể kiểm chứng

### AC1: Tổng dưới ngưỡng nhưng hiển thị bằng ngưỡng

**Cho trước:** DK-9001 áp dụng CS-AM-DIEM-2026.1, PA-CSDL-01 v1; QT = 5,02, GK = 4,95, CK = 5,02 đều đã duyệt.

**Khi:** tính phiên bản kết quả thứ nhất.

**Thì:**

- S = 4,999000.
- D = 5,00.
- Kết luận về điểm là KHÔNG ĐẠT, lý do “Tổng chưa làm tròn nhỏ hơn 5”.
- Nếu được công bố, kết quả vẫn không sinh xác nhận đạt HP-CSDL.
- Màn hình không chỉ hiện một con số 5,00 mà thiếu trạng thái và lý do.

### AC2: Điểm thi đúng ngưỡng

**Cho trước:** QT = 9,00; GK = 9,00; CK = 3,00 và đủ điều kiện theo Q5.

**Khi:** tính kết quả.

**Thì:** S = 6,000000; D = 6,00; CK đáp ứng điều kiện “lớn hơn hoặc bằng 3,00”, không bị đánh trượt bởi phép so sánh “lớn hơn 3,00”.

### AC3: Chỉ thay đổi cách hiển thị không được thay đổi kết luận

**Cho trước:** cùng dữ liệu B03 và cùng chính sách.

**Khi:** xem trên trang bảng điểm, bản xuất và màn hình hồ sơ.

**Thì:** tất cả nơi có công bố điểm đều thể hiện D = 5,00, trạng thái không đạt và cùng phiên bản kết quả. Không có màn hình tự suy “điểm hiển thị từ 5 là đạt”.

### AC4: Sai cấu hình không được biến thành kết quả không đạt

**Cho trước:** trọng số QT/GK/CK là 20/30/49,99.

**Khi:** đề nghị tính hoặc công bố bảng điểm.

**Thì:** hệ thống báo phương án không hợp lệ, không công bố; không ghi sinh viên “không đạt” để thay cho lỗi cấu hình của đơn vị đào tạo.

### AC5: Phúc khảo phải tính lại đầy đủ

**Cho trước:** kết quả đã công bố của DK-9001 có QT = 9,00, GK = 9,00, CK = 2,99, S = 5,995000, D = 6,00, không đạt vì CK.

**Khi:** quyết định phúc khảo hợp lệ sửa CK của THI-DK9001-01 thành 3,00.

**Thì:**

- Đây là sửa điểm của cùng lần thi, không tự tạo lần thi thứ hai.
- Tạo phiên bản kết quả mới: S = 6,000000, D = 6,00, đạt về điểm.
- Giữ phiên bản cũ và quyết định sửa điểm.
- Trước khi phiên bản mới được duyệt và công bố, không âm thầm thay kết quả học vụ đang có hiệu lực.
- Sau công bố điều chỉnh, chỉ một kết quả hiện hành được dùng để xét điều kiện học tập; không cộng thêm 3 tín chỉ lần nữa.
- Các nơi đang dùng kết quả cũ được cập nhật hoặc đánh dấu cần xét lại theo quy trình của cơ sở đào tạo.

AC5 cho thấy hai phiên bản có thể cùng hiển thị 6,00 nhưng trạng thái đạt khác nhau. Chỉ so cột điểm hiển thị sẽ bỏ sót lỗi nghiêm trọng.

## 8. Kiểm chứng trong chuỗi nghiệp vụ đào tạo

Nghiệm thu phép tính đúng nhưng gắn sai chương trình hoặc dùng sai kết quả chính thức vẫn gây quyết định học vụ sai.

### 8.1. Điều kiện tiên quyết theo chương trình của khóa

Trong tình huống, CT-CNTT-K2026.2 quy định HP-CSDL là tiên quyết của HP-CSDLNC ở kỳ tiếp theo. Điều kiện được thỏa khi có kết quả chính thức đạt HP-CSDL hoặc quyết định công nhận tương đương được chương trình chấp nhận.

- Kết quả B03 đã công bố không thỏa tiên quyết, dù D = 5,00.
- B04 mới là kết quả tính thử thì chưa đủ; phải kiểm tra trạng thái chính thức.
- Sau phúc khảo ở AC5, cần dùng phiên bản có hiệu lực, không dựa vào bản sao cũ.
- Không lấy quy tắc tiên quyết của một khóa khác chỉ vì mã học phần giống nhau.

Đây là kiểm thử tác động sau tính điểm, không phải thay ngưỡng điểm theo nhu cầu đăng ký học phần tiếp theo.

### 8.2. Trùng lịch, tranh suất cuối và danh sách chờ

CS-AM-DK-2026.1 của tình huống quy định chỉ đăng ký đã xác nhận mới tạo quyền tham gia lớp; đăng ký xung đột lịch bị từ chối; danh sách chờ không được tính là người đã có chỗ.

Để kiểm tra đầu vào quản lý điểm:

| Tình huống liên thông | Điều cần kiểm chứng |
|---|---|
| Hai sinh viên cùng tranh một suất cuối của lớp học phần | Chỉ một đăng ký được xác nhận; không tạo hai hồ sơ điểm chính thức chỉ vì cả hai cùng gửi yêu cầu |
| Sinh viên còn trong danh sách chờ | Không gán điểm thi vào hồ sơ học tập như một đăng ký đã xác nhận |
| Sinh viên được nhận từ danh sách chờ sau khi có chỗ | Điểm chỉ gắn vào đăng ký xác nhận đúng lớp và kỳ; không dùng mã yêu cầu chờ làm mã đăng ký |
| Yêu cầu đăng ký bị từ chối vì trùng lịch | Không tạo lần đăng ký hợp lệ hoặc lần thi để nhận điểm cho yêu cầu bị từ chối |

Các ca này không thay công thức S. Chúng kiểm tra rằng bộ điểm được tính thực sự thuộc một lần học hợp lệ. Ngoại lệ về lịch hoặc tham gia lớp cần quyết định riêng nếu cơ sở đào tạo cho phép; bài này không tự bổ sung ngoại lệ.

### 8.3. Học lại và thi lại

**Học lại:** tạo một lần đăng ký khác, thường gắn với lớp học phần và kỳ học khác. Lần đăng ký mới phải xác định lại chương trình và chính sách áp dụng theo quy tắc của cơ sở đào tạo. Không mặc định dùng chính sách cũ hoặc mới nhất.

Ví dụ, nếu lần đăng ký đầu có QT = 9, GK = 9, CK = 2,99 và lần học lại có bộ điểm khác, không lấy QT/GK của lần đầu ghép CK của lần sau. Quy tắc chọn kết quả để tính tích lũy là một quy tắc khác với công thức tính điểm của từng lần đăng ký.

**Thi lại:** có thể có nhiều lần thi trong cùng một lần đăng ký. Trước khi tính kết quả phải biết chính sách chọn điểm CK: dùng lần được chỉ định, dùng điểm cao nhất, có giới hạn điểm hay giữ điểm thành phần nào. Không có chính sách được duyệt thì chặn kết luận cho trường hợp nhiều lần thi; không tự chọn lần thi mới nhất.

**Phúc khảo:** điều chỉnh một kết quả đánh giá theo quyết định, không mặc nhiên là thi lại hoặc học lại.

### 8.4. Công nhận tín chỉ

Hồ sơ công nhận tín chỉ có nguồn, học phần được công nhận, số tín chỉ, quyết định và phiên bản quy tắc đối sánh chương trình. Nó không nhất thiết có ba điểm QT/GK/CK.

- Không tạo bộ điểm giả 10/10/10 hoặc 5/5/5 để “đủ dữ liệu”.
- Không tự gán trạng thái đạt có điểm số nếu quyết định chỉ công nhận tín chỉ không quy đổi điểm.
- Kiểm tra học phần được công nhận có đáp ứng HP-CSDL trong CT-CNTT-K2026.2 hay không.
- Quy tắc đưa vào điểm trung bình, điều kiện tiên quyết và xét tốt nghiệp phải có căn cứ riêng.
- Ngăn cộng trùng tín chỉ khi cùng một yêu cầu chương trình đã được đáp ứng bởi cả kết quả học và hồ sơ công nhận.

## 9. Hồ sơ đối chiếu và công bố cần giữ những gì?

Một kết quả nghiệm thu không nên chỉ gồm ảnh chụp “5,00” trên màn hình.

| Nhóm thông tin | Nội dung tối thiểu cho tình huống |
|---|---|
| Định danh học tập | Sinh viên, chương trình của khóa, học phần, lớp học phần, kỳ học, lần đăng ký |
| Đánh giá | Thành phần điểm, nguồn điểm, lần thi được sử dụng, trạng thái duyệt |
| Căn cứ tính | Cơ sở đào tạo, mã và phiên bản chính sách, phương án đánh giá |
| Số liệu đối chiếu | Điểm gốc, trọng số, N hoặc S chính xác, D, quy tắc làm tròn |
| Kết luận | Đạt/không đạt/chưa đủ điều kiện, từng lý do không thỏa |
| Hiệu lực | Phiên bản kết quả, người duyệt theo thẩm quyền, thời điểm công bố, bản đang hiệu lực |
| Điều chỉnh | Quyết định phúc khảo hoặc sửa điểm, giá trị trước/sau và phạm vi cần cập nhật |

Nếu đồng thời S dưới 5 và CK dưới 3, nên giữ cả hai lý do theo thiết kế được thống nhất; không để một lý do bị che khiến người xử lý tưởng chỉ cần sửa một điều kiện.

Trên giao diện sinh viên, trường hợp B03 có thể thể hiện:

> Điểm tổng kết: 5,00. Kết quả: Không đạt. Lý do: tổng chưa làm tròn 4,999 thấp hơn ngưỡng 5,000 theo CS-AM-DIEM-2026.1.

S không nhất thiết phải xuất hiện ở mọi giao diện, nhưng phải có cách giải thích và tra cứu theo quyền phù hợp. Không cần công khai bảng điểm của người khác để chứng minh phép tính.

## 10. Cách tổ chức một lần nghiệm thu có ích

### 10.1. Chốt căn cứ trước khi chạy

Đơn vị phụ trách học vụ, người chịu trách nhiệm phương án đánh giá và nhóm triển khai cần xác nhận:

- Đúng cơ sở đào tạo, khóa, chương trình, lớp học phần và phiên bản.
- Ngưỡng tổng xét trước hay sau làm tròn.
- Ngưỡng thành phần có áp dụng và có bao gồm dấu bằng không.
- Số chữ số được nhập, số chữ số tính và cách làm tròn.
- Cách xử lý thiếu điểm, chưa duyệt, vắng thi, miễn đánh giá.
- Phạm vi học lại, thi lại, phúc khảo, công nhận tín chỉ được kiểm thử ở đợt này.

Nếu văn bản chỉ nói “đạt từ 5,0” mà không nói giá trị nào được so sánh, đây là điểm cần chủ sở hữu chính sách quyết định. Không để lập trình viên hoặc người kiểm thử tự chọn rồi gọi đó là quy định.

### 10.2. Tạo bộ kết quả chuẩn độc lập

1. Tính N bằng các số nguyên đã nêu.
2. Từ N xác định S, không lấy số đã định dạng trên giao diện.
3. Xét S và CK theo Q8.
4. Tính D theo Q7.
5. Ghi riêng trạng thái hoàn thiện dữ liệu, trạng thái duyệt và trạng thái công bố.
6. Đối chiếu giao diện, bản xuất, kết quả lưu và nơi tiêu thụ kết quả chính thức.

Không dùng chính hàm tính điểm đang được nghiệm thu để sinh toàn bộ số kỳ vọng. Một bảng tính đối chiếu chỉ có ích khi đã kiểm tra quy tắc làm tròn và thứ tự tính của nó.

### 10.3. Điều kiện hoàn tất nghiệm thu

Có thể xác nhận phần tính điểm của tình huống khi:

- Các ca cấu hình và B01–B14, V01–V08 đạt kết quả kỳ vọng.
- Không có chỗ dùng D để thay S khi xét Q8.
- Không có kết quả chính thức từ dữ liệu thiếu, chưa duyệt hoặc đăng ký không hợp lệ.
- Điều chỉnh phúc khảo giữ lịch sử, tạo đúng phiên bản hiệu lực và không cộng trùng tín chỉ.
- Các hồ sơ khác khóa hoặc khác chính sách không bị đổi theo bộ quy tắc này.
- Các ca thi lại hoặc công nhận tín chỉ thiếu chính sách bổ sung được nhận diện rõ là chưa đủ căn cứ nghiệm thu, không bị đánh dấu đạt cho xong.
- Đơn vị có thẩm quyền xác nhận kết quả đối chiếu và các ngoại lệ còn lại.

Nghiệm thu phép tính không đồng nghĩa với cho phép sửa hàng loạt điểm lịch sử. Chạy lại trên hồ sơ cũ cần phạm vi, quyền và quy trình điều chỉnh riêng.

## Sản phẩm mẫu: hồ sơ nghiệm thu một điều chỉnh phúc khảo

### Dữ kiện và phạm vi

Đây là một kịch bản độc lập, dùng dữ kiện AC5 chứ không cộng dồn với AC1. Sinh viên giả định SV-001 thuộc khóa K2026, chương trình CT-CNTT-K2026.2, đã có đăng ký xác nhận DK-9001 tại LHP-CSDL-01 trong HK1-2026. Hồ sơ thuộc An Minh, áp dụng CS-AM-DIEM-2026.1 và PA-CSDL-01 v1. Điểm QT/GK/CK ban đầu là 9,00/9,00/2,99, đã duyệt; kết quả v1 đã công bố. Quyết định phúc khảo giả định QD-PK-001 sửa CK của THI-DK9001-01 thành 3,00; không thay QT, GK, lớp hoặc lần thi.

### Bộ đầu ra hoàn chỉnh để đối chiếu

| Trường hồ sơ | Kết quả v1 đã công bố | Kết quả v2 sau phúc khảo |
|---|---|---|
| Định danh học tập | SV-001; HP-CSDL; DK-9001; THI-DK9001-01 | Giữ nguyên toàn bộ định danh |
| Phạm vi áp dụng | An Minh; CT-CNTT-K2026.2; HK1-2026; LHP-CSDL-01 | Giữ nguyên phạm vi |
| Căn cứ tính | CS-AM-DIEM-2026.1; PA-CSDL-01 v1; QT/GK/CK = 20/30/50% | Giữ nguyên, không lấy chính sách mới nhất |
| Điểm gốc QT/GK/CK | 9,00 / 9,00 / 2,99 | 9,00 / 9,00 / 3,00 theo QD-PK-001 |
| N đối chiếu | 900 × 2000 + 900 × 3000 + 299 × 5000 = 5.995.000 | 900 × 2000 + 900 × 3000 + 300 × 5000 = 6.000.000 |
| S; D | 5,995000; 6,00 | 6,000000; 6,00 |
| Kết luận về điểm | Không đạt; lý do CK < 3,00 | Đạt; S ≥ 5 và CK ≥ 3 |
| Trạng thái khi v2 mới tính | v1 vẫn là kết quả có hiệu lực | Chờ duyệt/công bố, chưa dùng cho học vụ |
| Sau duyệt và công bố điều chỉnh | Lưu lịch sử, không còn là bản hiện hành | v2 trở thành bản hiện hành duy nhất |
| Tác động sau công bố | Không còn dùng v1 để xét tiên quyết mới | Thỏa phần tiên quyết HP-CSDL của CT-CNTT-K2026.2; kiểm tra các điều kiện đăng ký khác riêng |
| Tín chỉ | Không tạo hai lần đáp ứng cùng một học phần | Ghi nhận 3 tín chỉ theo một kết quả hiện hành, không cộng v1 + v2 |

Các tiêu chí nghiệm thu cho bộ hồ sơ này:

1. **Cho trước** v1 đang có hiệu lực và QD-PK-001 hợp lệ; **khi** xử lý điều chỉnh; **thì** tạo v2 của DK-9001 với cùng THI-DK9001-01, giữ điểm cũ và liên kết quyết định, không tạo lần học/lần thi mới.
2. **Cho trước** v2 đã tính nhưng chưa công bố; **khi** xét đăng ký HP-CSDLNC; **thì** không dùng kết luận đạt của v2 để vượt tiên quyết. Điểm thành phần được duyệt chưa thay thế bước công bố kết quả điều chỉnh.
3. **Cho trước** v2 đã được duyệt và công bố; **khi** tra bảng điểm, xuất hồ sơ và xét tiên quyết; **thì** các nơi cùng dùng v2, hiển thị 6,00 và trạng thái đạt, đồng thời vẫn truy được v1.
4. **Cho trước** yêu cầu QD-PK-001 đã xử lý; **khi** nhận lại chính yêu cầu đó; **thì** trả hồ sơ điều chỉnh đã có, không tạo thêm bản hiện hành hoặc cộng thêm tín chỉ. Việc nhận diện yêu cầu trùng phải dựa vào mã quyết định, lần thi và nội dung điều chỉnh, không chỉ dựa vào điểm D.

### Vì sao chọn thiết kế này và xử lý biên

- **Giữ S và D riêng:** cả v1 lẫn v2 hiển thị 6,00 nhưng kết luận khác nhau. Lưu S và lý do giúp chứng minh thay đổi học vụ không phải lỗi giao diện.
- **Gắn quyết định với cùng lần thi:** phúc khảo sửa kết quả đánh giá cũ, không tạo thi lại. Cách này ngăn ghép điểm CK từ lần đăng ký học lại vào DK-9001.
- **Chuyển hiệu lực sau duyệt/công bố:** học vụ không dùng một bản mới tính chưa được phê duyệt. Các nơi tiêu thụ kết quả phải nhận diện phiên bản hiện hành thay vì tự tính từ D.
- **Kiểm soát tín chỉ theo yêu cầu chương trình:** thay v1 bằng v2 không tạo thêm học phần trong chương trình. Nếu có công nhận tín chỉ cho cùng HP-CSDL, phải đối chiếu quyết định và chống đếm hai lần thay vì tự tạo QT/GK/CK cho hồ sơ công nhận.

**Nhánh ngoại lệ:** nếu QD-PK-001 ghi CK = 3,001, dữ liệu vi phạm Q4; giữ v1 có hiệu lực, ghi nhận hồ sơ điều chỉnh cần xử lý và chưa sinh kết luận mới. Nếu quyết định chỉ nhầm mã lần thi hoặc thuộc lần đăng ký khác, chặn liên kết trước khi tính. Nếu chỉ thiếu bước công bố hợp lệ, v2 có thể đã tính nhưng chưa thay v1 trong xét tiên quyết; đây không phải tình trạng “không đạt vì phúc khảo”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra tổng trọng số bằng 100% rồi chấp nhận 40/10/50 | Nhầm đúng số học với đúng phương án, làm thay đổi mức đóng góp QT/GK | Đối chiếu từng mã và trọng số với PA-CSDL-01 v1; 40/10/50 → từ chối, chỉ 20/30/50 mới khớp phương án này |
| Làm tròn từng tích trước khi cộng | Làm mất phần lẻ; dữ liệu B03 từ 4,999 có thể bị biến thành 5,00 để xét đạt | Giữ tích chính xác, cộng thành S = 4,999 rồi xét Q8; chỉ làm tròn một lần để hiển thị D |
| Cho đạt khi màn hình hiện 5,00 hoặc dùng S ≥ 5 − ε | D che giá trị dưới ngưỡng hoặc dung sai tự đặt hạ ngưỡng học vụ | So S chính xác với 5,000000 và CK gốc với 3,00; B03 → không đạt dù D = 5,00 |
| Nhập 2,999 rồi làm tròn thành CK = 3,00 | Nhầm quy tắc nhập với quy tắc hiển thị; điểm sai độ chính xác được nâng qua ngưỡng CK | Từ chối đầu vào, yêu cầu xử lý nguồn; không đổi thành 3,00 hay cắt thành 2,99 |
| Ô CK trống được điền 0 hoặc chia lại QT/GK thành 40/60 | Cố hoàn thiện công thức bằng giả định ngoài chính sách; có thể đánh trượt hoặc cho đạt sai | Giữ trạng thái chưa đủ điều kiện, giữ trọng số gốc; chỉ chuyển “vắng” thành số theo quyết định và quy tắc được duyệt |
| Lấy CK cao nhất của sinh viên, bất kể lần đăng ký hay lần thi | Trộn học lại với thi lại, bỏ qua quy tắc chọn điểm; kết quả không thuộc một lần học hợp lệ | Khóa định danh DK/lần thi và bộ chính sách; thiếu quy tắc nhiều lần thi → chặn kết luận thay vì tự chọn |
| Phúc khảo ghi đè v1 hoặc lấy chính sách mới tính lại mọi khóa | Mất lịch sử và phạm vi áp dụng; tiên quyết hoặc tín chỉ có thể thay đổi khi chưa được phép | Giữ v1, tạo v2 liên kết quyết định, duyệt/công bố rồi chuyển hiệu lực; giữ chính sách đúng phạm vi, không cộng trùng tín chỉ |

## Bài thực hành

Các bài độc lập, không nối điểm hoặc quyết định của bài trước sang bài sau. Trừ khi nêu khác, dùng An Minh, CT-CNTT-K2026.2, CS-AM-DIEM-2026.1, PA-CSDL-01 v1; lần đăng ký hợp lệ, điểm hợp lệ đã duyệt. Kết luận tính toán chưa tự đồng nghĩa đã công bố.

**Bài 1 — Tính tại điểm giữa.** QT = 5,00; GK = 4,90; CK = 5,05. Hãy lập một dòng kết quả gồm S, D, trạng thái về điểm và lý do theo CS-AM-DIEM-2026.1. Giải thích vì sao không chỉ kiểm tra D.

**Bài 2 — Đầu vào vượt độ chính xác.** Một bản nhập có QT = 9,00; GK = 9,00; CK = 2,999. Người vận hành đề xuất làm tròn CK thành 3,00 rồi tính vì “chênh lệch rất nhỏ”. Hãy viết quyết định chấp nhận/từ chối, loại trạng thái trả về và cách xử lý nguồn dữ liệu; phân biệt với trường hợp CK hợp lệ nhưng dưới 3,00.

**Bài 3 — Điều chỉnh sau công bố.** Bản cũ v1 của DK-9001 có QT = 9,00; GK = 9,00; CK = 2,99, đã công bố. Quyết định phúc khảo hợp lệ sửa CK của THI-DK9001-01 thành 3,00. Hãy lập bảng v1/v2 gồm S, D, kết luận và quan hệ với lần thi; nêu bản được dùng xét tiên quyết ở hai thời điểm: v2 mới tính và v2 đã duyệt/công bố. Viết một kiểm tra ngăn cộng trùng tín chỉ.

**Bài 4 — Đối chiếu hai chính sách.** Một cơ sở đào tạo khác có chính sách giả định P2: cùng trọng số 20/30/50 và cách làm tròn Q7, xét ngưỡng tổng D ≥ 5,00 thay vì S ≥ 5,000000, vẫn yêu cầu CK ≥ 3,00. Dữ liệu B03 là QT = 5,02; GK = 4,95; CK = 5,02. Hãy thiết kế bảng đối chiếu P2/CS-AM-DIEM-2026.1, một tiêu chí chấp nhận bảo vệ phạm vi An Minh và quyết định có được sửa toàn bộ hồ sơ An Minh theo P2 không.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** S = 1,000 + 1,470 + 2,525 = 4,995; D = 5,00; không đạt vì S < 5. D đã mất thông tin cần cho phép so ngưỡng của chính sách này.

**Bài 2:** Không chấp nhận. CK vi phạm độ chính xác đầu vào, nên từ chối bản điểm để xử lý nguồn dữ liệu; chưa thể kết luận đạt hay không đạt từ bộ điểm đó. Không gọi đây là ca CK = 2,99, vì tự cắt bớt chữ số cũng là thay dữ liệu.

**Bài 3:**

| Nội dung | v1 | v2 |
|---|---|---|
| S | 5,995000 | 6,000000 |
| D | 6,00 | 6,00 |
| Kết luận về điểm | Không đạt vì CK < 3 | Đạt, đủ cả S và CK |
| Lần thi | THI-DK9001-01 | Vẫn THI-DK9001-01, sửa theo quyết định |

Cùng lần thi được điều chỉnh, có phiên bản kết quả mới và quyết định phúc khảo. Khi v2 mới tính, dùng v1 đang hiệu lực nên chưa thỏa tiên quyết; sau duyệt/công bố điều chỉnh, dùng v2 đạt để xét phần tiên quyết HP-CSDL theo chương trình. Kiểm tra chỉ có một bản hiện hành cho DK-9001 và tổng tín chỉ đáp ứng HP-CSDL không trở thành 6 thay vì 3, vì phúc khảo không tạo một lần hoàn thành học phần khác.

**Bài 4:** P2 cho đạt vì D = 5,00 và CK = 5,02. CS-AM-DIEM-2026.1 không cho đạt vì S = 4,999. Hai kết luận khác nhau có thể đều đúng trong hai phạm vi chính sách khác nhau. Không áp P2 cho hồ sơ An Minh nếu không có căn cứ thay đổi chính sách và phạm vi áp dụng hợp lệ.

| Chính sách | Giá trị so ngưỡng tổng | D | Kết luận |
|---|---:|---:|---|
| CS-AM-DIEM-2026.1 | S = 4,999000 < 5 | 5,00 | Không đạt |
| P2 của cơ sở khác | D = 5,00 ≥ 5 | 5,00 | Đạt, CK cũng đủ 3 |

Tiêu chí chấp nhận: **Cho trước** DK-9001 thuộc An Minh và CS-AM-DIEM-2026.1, **khi** thêm P2 vào danh mục của cơ sở khác, **thì** DK-9001 vẫn dùng S để xét tổng, không bị chuyển thành đạt. Phạm vi cơ sở và phiên bản phải được giữ vì mã học phần hoặc số hiển thị trùng nhau không tạo quyền đổi chính sách.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng trọng số đúng 100% vẫn chưa đủ để nghiệm thu PA-CSDL-01 v1?
2. Hai hồ sơ cùng D = 6,00 có chắc cùng trạng thái đạt không? Cần đối chiếu thêm gì?
3. Duyệt điểm thành phần và công bố phiên bản kết quả có vai trò khác nhau thế nào?
4. Vì sao “chọn điểm thi mới nhất của sinh viên” không phải một quy tắc chọn CK an toàn khi có thi lại và học lại?
5. Nếu người đang trong danh sách chờ đã có một dòng điểm thi, dòng đó có tự tạo quyền học chính thức không? Tương tự, yêu cầu bị từ chối vì trùng lịch có được nhận kết quả chính thức không?
6. Vì sao một quyết định công nhận tín chỉ không có QT/GK/CK không nên bị coi là bộ điểm thiếu cần điền số 0?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tổng 100% chỉ chứng minh đúng tổng số học. Còn phải kiểm đủ đúng mã thành phần, không trùng/thiếu, đúng từng trọng số 20/30/50 và đúng phiên bản được duyệt; 40/10/50 vẫn sai phương án.
2. Không. B08 và B09 cùng D = 6,00 nhưng CK lần lượt 2,99 và 3,00 nên khác trạng thái. Cần S chính xác, CK gốc, chính sách và trạng thái hiệu lực; D không chứa đủ thông tin để tự suy kết luận.
3. Duyệt điểm thành phần xác nhận nguồn đầu vào đủ điều kiện tính theo Q5. Duyệt/công bố phiên bản kết quả quyết định khi nào bản tính được sử dụng chính thức theo Q10; đã duyệt CK không có nghĩa mọi kết quả mới tính đều có hiệu lực.
4. Vì lần thi phải thuộc đúng lần đăng ký; học lại tạo lần đăng ký khác, còn thi lại có thể thuộc cùng lần đăng ký. Chính sách phải nêu cách chọn điểm giữa các lần thi; không có quy tắc đó thì chặn kết luận thay vì ghép điểm tùy ý.
5. Không trong CS-AM-DK-2026.1. Danh sách chờ không phải đăng ký xác nhận, yêu cầu bị từ chối vì trùng lịch cũng không tạo lần học hợp lệ. Khi tranh suất cuối chỉ một đăng ký được xác nhận; phải xử lý liên kết/quyền học trước, không dùng điểm để hợp thức hóa đăng ký.
6. Công nhận tín chỉ là một loại căn cứ hoàn thành có quyết định và đối sánh chương trình, không nhất thiết là đánh giá ba thành phần. Điền 0 hay điểm giả sẽ tạo kết quả sai; cần kiểm phạm vi công nhận, quy tắc tiên quyết/GPA riêng và chống đếm trùng tín chỉ.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu cơ sở, khóa, chương trình, kỳ học và mã/phiên bản chính sách của từng ca; không tự chọn bản mới nhất.
- [ ] Xác nhận học phần, lớp học phần, lần đăng ký và lần thi liên kết đúng; ca học lại không nhận CK của lần đăng ký khác.
- [ ] Kiểm đủ QT/GK/CK, từng mã xuất hiện một lần, đúng 20/30/50 theo PA-CSDL-01 v1 và tổng chính xác 100,00%.
- [ ] Từ chối điểm ngoài [0; 10] hoặc vượt hai chữ số thập phân; chứng minh CK = 2,999 không bị nâng thành 3,00.
- [ ] Thiếu điểm, chữ “vắng” hoặc điểm chưa duyệt trả trạng thái xử lý phù hợp, không tự gán 0 hoặc chia lại trọng số.
- [ ] Bộ ca bao phủ B01–B14, gồm dưới/bằng/trên ngưỡng S, ngưỡng CK, điểm giữa làm tròn và hai đầu thang điểm.
- [ ] Đối chiếu S bằng phép tính độc lập, không làm tròn từng tích, không thêm ε; chỉ D được làm tròn nửa lên một lần.
- [ ] B03 hiển thị 5,00 nhưng không đạt, B08 hiển thị 6,00 nhưng không đạt vì CK; giao diện và bản xuất giữ đúng lý do.
- [ ] Hồ sơ danh sách chờ, tranh suất cuối và yêu cầu bị từ chối vì trùng lịch không tạo kết quả chính thức khi chưa có đăng ký hợp lệ.
- [ ] Ca phúc khảo giữ lịch sử/cùng lần thi, tạo phiên bản mới và chỉ chuyển hiệu lực sau duyệt/công bố; thử nhận lại cùng quyết định không làm tăng tín chỉ.
- [ ] Nơi xét tiên quyết của CT-CNTT-K2026.2 dùng kết quả hiện hành hoặc quyết định công nhận phù hợp; không trộn điểm công nhận với QT/GK/CK và không đếm tín chỉ hai lần.
- [ ] Các trường hợp nhiều lần thi, học lại hoặc quy đổi công nhận chưa có chính sách bổ sung được ghi rõ chưa đủ căn cứ; người có thẩm quyền xác nhận phạm vi nghiệm thu và quyền truy cập bảng điểm.

## Ghi nhớ

Một ca nghiệm thu điểm phải trả lời được năm câu hỏi:

1. Bộ điểm này thuộc lần đăng ký và lần thi nào?
2. Cơ sở đào tạo, chương trình của khóa và phiên bản chính sách nào chi phối?
3. Giá trị nào được tính chính xác, giá trị nào chỉ dùng để hiển thị?
4. Ngưỡng đạt được so ở bước nào, có điều kiện thành phần độc lập không?
5. Kết quả đã đủ dữ liệu, được duyệt và có hiệu lực để dùng cho học vụ chưa?

**Đúng công thức, đúng biên, đúng hồ sơ và đúng phiên bản chính sách** mới tạo được một kết quả điểm đáng tin cậy.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu căn cứ và cách mô tả dữ liệu, không phải căn cứ cho các ngưỡng giả định 5,00/3,00 của An Minh. Khi áp dụng thực tế cần kiểm tra hiệu lực văn bản, quy chế của cơ sở đào tạo và phiên bản áp dụng cho đúng khóa; không suy quy tắc làm tròn của tình huống thành quy định chung.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học**, tra tại [cổng thông tin Bộ GDĐT](https://moet.gov.vn/).
   Tra nội dung đánh giá và tính điểm học phần, tính điểm trung bình, công nhận kết quả học tập/chuyển đổi tín chỉ và trách nhiệm ban hành quy định chi tiết của cơ sở đào tạo; đối chiếu văn bản sửa đổi và phạm vi áp dụng trước khi chốt tiêu chí nghiệm thu.
2. **European Commission — ECTS Users’ Guide (2015)**, tra tại [cổng European Education Area](https://education.ec.europa.eu/).
   Tra hướng dẫn đánh giá, phân bố điểm, tích lũy/chuyển đổi tín chỉ và công nhận kết quả để phân biệt điểm đánh giá với tín chỉ được công nhận; không dùng bảng quy đổi ECTS để tự thay ngưỡng đạt của An Minh.
3. **1EdTech — OneRoster 1.2, Gradebook Service**, tra tại [trang chính thức 1EdTech](https://www.1edtech.org/).
   Tra mô hình trao đổi lớp, người học, mục đánh giá và kết quả để rà soát liên kết dữ liệu điểm với lớp và hồ sơ người học; tiêu chuẩn trao đổi dữ liệu không tự quyết định trọng số, cách làm tròn hay quy chế đạt của cơ sở đào tạo.
