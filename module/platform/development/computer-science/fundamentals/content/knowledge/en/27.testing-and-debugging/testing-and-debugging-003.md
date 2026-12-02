# Chọn ca kiểm thử theo lớp tương đương và giá trị biên

Một chương trình có thể nhận hàng triệu, hàng tỷ hoặc gần như vô hạn đầu vào. Việc thử tất cả thường không khả thi; chọn ngẫu nhiên vài đầu vào lại dễ bỏ sót lỗi. Hai kỹ thuật **phân hoạch lớp tương đương** (*equivalence partitioning*, EP) và **phân tích giá trị biên** (*boundary value analysis*, BVA) giúp lựa chọn ca kiểm thử từ yêu cầu một cách có hệ thống: chia không gian dữ liệu thành các nhóm có ý nghĩa và tập trung vào nơi quy tắc thay đổi.

Bài thuộc chương **Kiểm thử và gỡ lỗi** của **COMPUTER_SCIENCE_FUNDAMENTALS**, nằm trong chương trình xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp. Kỹ thuật sẽ được liên hệ với dữ liệu nhận qua giao diện, API mạng, cơ sở dữ liệu và các quy tắc xử lý thực tế.

Sau bài học, người học có thể:

- Phân biệt lớp tương đương hợp lệ, không hợp lệ và các lớp theo hành vi nghiệp vụ.
- Xác định điểm ngay dưới, đúng tại và ngay trên từng ngưỡng quan trọng.
- Chọn ca kiểm thử kết hợp EP và BVA, ghi đầu vào, kết quả mong đợi và mục đích kiểm tra.
- Xử lý kiểu số, chuỗi, ngày giờ, tập hợp, giá trị thiếu và nhiều tham số.
- Tự động hóa bộ ca kiểm thử, đánh giá độ bao phủ và nhận diện giới hạn của phương pháp.

## 1. Vì sao phải chọn ca kiểm thử có phương pháp?

Giả sử một API có ba trường: tuổi nguyên 18–65 (48 giá trị), phương thức thanh toán gồm 4 lựa chọn và một ngày trong năm thông thường (365 giá trị). Chỉ xét ba yếu tố đã có:

~~~text
48 * 4 * 365 = 70.080 tổ hợp
~~~

Chưa tính chuỗi sai định dạng, giá trị thiếu, ngày không hợp lệ, các trạng thái của tài khoản và lỗi mạng. Với chuỗi dài hoặc số thực, không gian đầu vào còn lớn hơn.

Câu hỏi quan trọng là **những giá trị nào chịu cùng một quy tắc và những điểm nào khiến quy tắc đổi khác?**

- **EP:** nhóm các giá trị được dự kiến xử lý theo cùng một loại quy tắc, chọn đại diện cho từng nhóm.
- **BVA:** kiểm tra ngay tại và sát các biên, nơi lỗi so sánh và lệch một đơn vị dễ xảy ra.
- **Kiểm thử tương tác:** bổ sung các tổ hợp quan trọng khi hai hoặc nhiều điều kiện cùng quyết định kết quả.

Hai kỹ thuật giúp chọn mẫu có lập luận, nhưng **không chứng minh** chương trình hoàn toàn không có lỗi.

## 2. Lớp tương đương là gì?

Một **lớp tương đương** là nhóm giá trị mà chương trình được kỳ vọng xử lý giống nhau **đối với quy tắc đang kiểm tra**.

Xét yêu cầu: “Người dùng đủ điều kiện nếu tuổi là số nguyên từ 18 đến 65, bao gồm cả hai đầu.”

| Mã lớp | Miền tuổi nguyên | Hợp lệ? | Đại diện | Kết quả kỳ vọng |
| --- | --- | --- | ---: | --- |
| E1 | tuổi < 18 | Không | 12 | Từ chối do chưa đủ tuổi |
| E2 | 18 ≤ tuổi ≤ 65 | Có | 35 | Đạt điều kiện về tuổi |
| E3 | tuổi > 65 | Không | 72 | Từ chối do vượt giới hạn |

Nếu API nhận JSON, còn phải cân nhắc các lớp như chuỗi "18", số thực 18.5, null, thiếu trường và boolean. Chúng không thuộc lớp *số nguyên hợp lệ* trừ khi hợp đồng cho phép ép kiểu.

### 2.1. Ý nghĩa của “tương đương”

Đây là **giả thuyết lựa chọn test**, không phải định lý rằng mọi giá trị trong lớp chắc chắn chạy đúng. Chọn tuổi 35 không chứng minh tuổi 18, 65 được nhận. Vì thế ta bổ sung BVA.

Một phân hoạch đầy đủ trên miền D có các lớp E1, E2, …, Ek thỏa mãn:

~~~text
E1 ∪ E2 ∪ ... ∪ Ek = D

Ei ∩ Ej = ∅ nếu i khác j
~~~

Tức là mọi giá trị trong miền xét đến nằm trong một lớp và các lớp của **cùng phép phân hoạch** không chồng lấp. Các điều kiện “tuổi hợp lệ” và “đã đăng nhập” có thể đồng thời đúng vì thuộc hai chiều khác nhau; hãy phân lớp từng chiều rồi xét các tổ hợp có ý nghĩa.

**Cùng lớp không có nghĩa đầu ra giống hệt nhau.** Hàm bình phương cho 2 và 3 các kết quả khác nhau, dù hai giá trị có thể cùng lớp “số nguyên dương, sử dụng quy tắc bình phương”. Ta nhóm theo **cách xử lý hoặc tính chất cần kiểm thử**, không bắt buộc cùng kết quả số học.

## 3. Quy trình phân lớp từ yêu cầu

1. **Liệt kê đầu vào:** tên, kiểu, đơn vị, tính bắt buộc, miền hợp lệ, định dạng và ngữ cảnh.
2. **Đọc các mệnh đề:** điều kiện chấp nhận, điều kiện từ chối, cách tính và các quy tắc phân nhánh.
3. **Chia các lớp hợp lệ:** tách thêm nếu hai vùng hợp lệ có cách xử lý khác nhau.
4. **Chia các lớp không hợp lệ:** ngoài khoảng, sai kiểu, sai định dạng, thiếu, không tồn tại, hết hạn, sai quyền hoặc trạng thái không cho phép.
5. **Chọn đại diện:** một hoặc nhiều giá trị dễ hiểu, rõ expected.
6. **Xác định mọi biên:** bao gồm ngưỡng đổi nghiệp vụ nằm **bên trong** miền hợp lệ.
7. **Rà soát tổ hợp:** một thuộc tính có làm đổi cách xử lý của thuộc tính khác không?

Ví dụ:

| Yêu cầu | Các lớp quan trọng |
| --- | --- |
| x từ 10 đến 20, gồm hai đầu | x < 10; 10–20; x > 20 |
| x phải dương | x ≤ 0; x > 0 |
| x thuộc {1,2,3} | x = 1; x = 2; x = 3; x khác tập; sai kiểu |
| x trong 0–100, x ≥ 80 được ưu đãi | x < 0; 0–79; 80–100; x > 100 |
| Mã giảm giá có thể bỏ trống | không có mã; mã hợp lệ; sai định dạng; hết hạn; không tồn tại |

Nếu chỉ chia miền 0–100 thành “hợp lệ” và “không hợp lệ”, sẽ bỏ sót ngưỡng ưu đãi 80.

## 4. Phân tích giá trị biên

**Giá trị biên** là các giá trị ở hoặc gần ranh giới của miền, của nhánh nghiệp vụ hoặc của khả năng biểu diễn dữ liệu. Lỗi điển hình:

- Nhầm toán tử **<** với **≤**, hoặc **>** với **≥**.
- Nhầm bao gồm và không bao gồm đầu mút.
- Lỗi lệch một đơn vị (*off-by-one*) khi duyệt mảng hoặc tính kích thước.
- Ép kiểu, làm tròn và sai đơn vị đo tại ngưỡng.
- Quên biên chuyển từ mức phí này sang mức phí khác.

Ví dụ đặc tả “18 ≤ tuổi ≤ 65”, nhưng mã viết sai:

~~~python
def valid_age(age):
    return age > 18 and age < 65  # Sai ở 18 và 65.
~~~

Thử 25, 35, 45 có thể đều thành công mà không thấy lỗi. Thử chính xác **18** và **65** sẽ phát hiện.

### 4.1. Ba điểm quanh một ngưỡng

Với dữ liệu nguyên theo bước 1:

~~~text
b - 1       b       b + 1
dưới biên   tại biên   trên biên
~~~

Bộ giá trị quanh khoảng tuổi 18–65:

| Vị trí | Tuổi | Kỳ vọng |
| --- | ---: | --- |
| Ngoài biên dưới | 17 | Không hợp lệ |
| Đúng biên dưới | 18 | Hợp lệ |
| Trong biên dưới | 19 | Hợp lệ |
| Trong biên trên | 64 | Hợp lệ |
| Đúng biên trên | 65 | Hợp lệ |
| Ngoài biên trên | 66 | Không hợp lệ |

Nên thử thêm giá trị giữa như 35. **Bước một đơn vị** chỉ áp dụng khi phù hợp với miền: số nguyên dùng 1, tiền nguyên VND dùng 1 đồng, thời gian đo theo mili giây có thể dùng 1 ms. Với số thực, không mặc định trừ 1 là “ngay dưới”.

### 4.2. Biên mở và biên đóng

| Quy tắc | Ngay dưới b | Tại b | Ngay trên b |
| --- | --- | --- | --- |
| x ≥ b | Sai | Đúng | Đúng |
| x > b | Sai | Sai | Đúng |
| x ≤ b | Đúng | Đúng | Sai |
| x < b | Đúng | Sai | Sai |

Khoảng **[a,b]** gồm a và b; **(a,b)** không gồm hai đầu; **[a,b)** có a nhưng không có b. Cần kiểm tra cách diễn đạt “ít nhất”, “trên”, “không quá”, “trước”, “đến hết” trong đặc tả.

### 4.3. Phương pháp hai điểm và ba điểm

Một số quy trình BVA chọn hai điểm ở hai phía của ranh giới; quy trình khác thêm điểm **đúng tại biên**. Tài liệu có thể dùng cách gọi khác nhau. Bài học này dùng bộ ba **dưới–tại–trên** khi các giá trị thực sự tồn tại, vì giúp đánh giá rõ dấu so sánh.

Với miền chỉ có 0 và 1, không có điểm “ở giữa”. Không nên sinh các ca trùng lặp hoặc những giá trị không có nghĩa với kiểu danh mục.

## 5. Kết hợp EP và BVA trên ví dụ tuổi

Chỉ kiểm tra 12, 35, 72 (đại diện các lớp) có thể bỏ sót lỗi tại 18 và 65. Chỉ kiểm tra 17, 18, 19, 64, 65, 66 có thể bỏ qua những hành vi khác trong phần giữa.

Một bộ ca minh họa:

| ID | Tuổi | Mục đích |
| --- | ---: | --- |
| A01 | 12 | Đại diện lớp dưới ngưỡng |
| A02 | 17 | Sát ngoài biên dưới |
| A03 | 18 | Đúng biên dưới |
| A04 | 19 | Sát trong biên dưới |
| A05 | 35 | Đại diện nội bộ |
| A06 | 64 | Sát trong biên trên |
| A07 | 65 | Đúng biên trên |
| A08 | 66 | Sát ngoài biên trên |
| A09 | 72 | Đại diện lớp trên ngưỡng |

Có thể rút gọn các ca khi phù hợp rủi ro, nhưng cần bảo đảm mọi biên và lớp quan trọng vẫn có đại diện. Chuỗi "18", số thực 18.5, null và thiếu trường là những **lớp khác theo kiểu dữ liệu**.

## 6. Ví dụ xuyên suốt: tính phí giao hàng

Xét hàm **delivery_fee(subtotal_vnd, zone)** của một ứng dụng mua hàng. Ví dụ tập trung vào lựa chọn ca kiểm thử và có thể xác nhận kết quả bằng tính toán đơn giản.

### 6.1. Đặc tả đầu vào

**subtotal_vnd**:

- Là số nguyên VND, từ **0 đến 2.000.000**, gồm hai đầu.
- Không chấp nhận số âm, số lớn hơn 2.000.000, số thực, chuỗi, boolean hoặc null.
- Giá trị 0 được xem là hợp lệ để minh họa quy tắc phí, không đại diện cho toàn bộ quy trình duyệt đơn hàng.

**zone**:

- Chỉ nhận `"inner"` (nội thành) hoặc `"outer"` (ngoại thành).
- Phân biệt chữ hoa/thường, không tự chuyển `"INNER"` thành `"inner"`.

### 6.2. Đặc tả đầu ra

| Zone | Điều kiện trên subtotal hợp lệ | Phí (VND) |
| --- | --- | ---: |
| inner | 0 ≤ subtotal < 500.000 | 20.000 |
| inner | 500.000 ≤ subtotal ≤ 2.000.000 | 0 |
| outer | 0 ≤ subtotal < 1.000.000 | 40.000 |
| outer | 1.000.000 ≤ subtotal ≤ 2.000.000 | 0 |

Phản hồi lỗi:

- subtotal_vnd sai kiểu → **TypeError**.
- subtotal_vnd nguyên nhưng ngoài miền → **ValueError**.
- zone không được hỗ trợ → **ValueError**.
- Nếu hai tham số đều sai, kiểm tra subtotal trước zone.

Trong API thực, controller có thể ánh xạ lỗi hàm sang mã JSON và HTTP; hợp đồng ở đây là **hàm thuần** để tránh nhập nhằng.

### 6.3. Phân lớp theo miền đầu vào

| Mã | Miền/loại subtotal | Hợp lệ? | Đại diện |
| --- | --- | --- | --- |
| S1 | Số nguyên < 0 | Không | -100 |
| S2 | Số nguyên 0–2.000.000 | Có | 750.000 |
| S3 | Số nguyên > 2.000.000 | Không | 2.100.000 |
| S4 | Số thực | Không | 500000.0 |
| S5 | Chuỗi số | Không | "500000" |
| S6 | Boolean | Không | True |
| S7 | None | Không | None |
| S8 | Thiếu đối số | Không | Không truyền subtotal |

Trong Python, **bool là lớp con của int**; vì vậy isinstance(True, int) trả về True. Nếu hợp đồng từ chối boolean, kiểm tra kiểu trong mã phải xử lý trường hợp này.

### 6.4. Phân lớp theo nhánh nghiệp vụ

| Mã | Điều kiện kết hợp | Hợp lệ? | Phí |
| --- | --- | --- | ---: |
| R1 | inner, subtotal 0–499.999 | Có | 20.000 |
| R2 | inner, subtotal 500.000–2.000.000 | Có | 0 |
| R3 | outer, subtotal 0–999.999 | Có | 40.000 |
| R4 | outer, subtotal 1.000.000–2.000.000 | Có | 0 |
| R5 | zone không được hỗ trợ | Không | ValueError |

R1–R4 là các lớp theo **hai thuộc tính đồng thời**. Tổng tiền 750.000 thuộc R2 ở inner nhưng thuộc R3 ở outer. Chỉ thử một đại diện của “subtotal hợp lệ” mà không xét zone sẽ không bao phủ đúng quy tắc.

### 6.5. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Nhận subtotal và zone"] --> B{"subtotal đúng kiểu và trong miền?"}
    B -- "Không" --> E["Báo lỗi subtotal"]
    B -- "Có" --> C{"zone hợp lệ?"}
    C -- "Không" --> F["Báo lỗi zone"]
    C -- "Có" --> D{"zone = inner?"}
    D -- "Có" --> G{"subtotal >= 500.000?"}
    D -- "Không" --> H{"subtotal >= 1.000.000?"}
    G -- "Có" --> Z["Phí = 0"]
    G -- "Không" --> I["Phí = 20.000"]
    H -- "Có" --> Z
    H -- "Không" --> J["Phí = 40.000"]
~~~

Sơ đồ cho thấy **biên tính hợp lệ** tại 0 và 2.000.000, cùng **biên đổi phí** tại 500.000 và 1.000.000.

## 7. BVA cho tính phí giao hàng

Vì subtotal_vnd là tiền nguyên VND, các điểm sát ngưỡng cách nhau **1 VND**.

### 7.1. Biên miền hợp lệ

| Ngưỡng | Ngay dưới | Đúng tại | Ngay trên |
| --- | ---: | ---: | ---: |
| 0 | -1: lỗi | 0: hợp lệ | 1: hợp lệ |
| 2.000.000 | 1.999.999: hợp lệ | 2.000.000: hợp lệ | 2.000.001: lỗi |

### 7.2. Biên chuyển phí

| Zone | Ngưỡng | Ngay dưới | Đúng tại | Ngay trên |
| --- | ---: | --- | --- | --- |
| inner | 500.000 | 499.999 → 20.000 | 500.000 → 0 | 500.001 → 0 |
| outer | 1.000.000 | 999.999 → 40.000 | 1.000.000 → 0 | 1.000.001 → 0 |

Hai phía của ngưỡng 500.000 và 1.000.000 đều **có thể hợp lệ**: kiểm tra chỉ min/max của miền sẽ bỏ sót lỗi tính phí.

Zone là dữ liệu phân loại, không có ý nghĩa “inner + 1”. Thay vì BVA số học, hãy dùng EP: hai nhãn hợp lệ và các dạng sai như `"INNER"`, `"unknown"`, `""`, None, thiếu trường.

## 8. Lập bảng ca kiểm thử: đầu vào, expected và mục tiêu

Mỗi hàng test cần nêu rõ **input**, **kết quả mong đợi** và **lý do chọn**. Nếu chỉ có danh sách số, rất khó biết ca nào bảo vệ một yêu cầu.

### 8.1. Ca hợp lệ

| ID | subtotal_vnd | zone | Phí kỳ vọng | Mục đích |
| --- | ---: | --- | ---: | --- |
| F01 | 0 | inner | 20.000 | Biên hợp lệ dưới |
| F02 | 1 | inner | 20.000 | Sát trong biên dưới |
| F03 | 100.000 | inner | 20.000 | Đại diện R1 |
| F04 | 499.999 | inner | 20.000 | Dưới ngưỡng inner |
| F05 | 500.000 | inner | 0 | Đúng ngưỡng inner |
| F06 | 500.001 | inner | 0 | Trên ngưỡng inner |
| F07 | 750.000 | inner | 0 | Đại diện R2 |
| F08 | 1.999.999 | inner | 0 | Sát biên trên |
| F09 | 2.000.000 | inner | 0 | Biên hợp lệ trên |
| F10 | 0 | outer | 40.000 | Biên dưới khi outer |
| F11 | 750.000 | outer | 40.000 | Cùng subtotal với F07 |
| F12 | 999.999 | outer | 40.000 | Dưới ngưỡng outer |
| F13 | 1.000.000 | outer | 0 | Đúng ngưỡng outer |
| F14 | 1.000.001 | outer | 0 | Trên ngưỡng outer |
| F15 | 1.500.000 | outer | 0 | Đại diện R4 |
| F16 | 2.000.000 | outer | 0 | Biên trên khi outer |
| F17 | 500.000 | outer | 40.000 | Không áp ngưỡng inner cho outer |
| F18 | 999.999 | inner | 0 | Không áp ngưỡng outer cho inner |

F07 và F11 đặc biệt hữu ích: **cùng subtotal 750.000 nhưng zone khác nhau**, làm xuất hiện hai mức phí. Một bộ test chỉ thay subtotal với zone cố định có thể bỏ sót lỗi này.

### 8.2. Ca không hợp lệ

| ID | subtotal_vnd | zone | Kỳ vọng | Mục đích |
| --- | --- | --- | --- | --- |
| I01 | -1 | inner | ValueError | Ngay dưới min |
| I02 | -100 | inner | ValueError | Đại diện số âm |
| I03 | 2.000.001 | outer | ValueError | Ngay trên max |
| I04 | 2.100.000 | inner | ValueError | Đại diện vượt trần |
| I05 | 500000.0 | inner | TypeError | Từ chối số thực |
| I06 | "500000" | inner | TypeError | Từ chối chuỗi số |
| I07 | True | inner | TypeError | Từ chối boolean |
| I08 | None | inner | TypeError | Giá trị null |
| I09 | 100.000 | "INNER" | ValueError | Phân biệt chữ hoa |
| I10 | 100.000 | "unknown" | ValueError | Zone không tồn tại |
| I11 | 100.000 | "" | ValueError | Chuỗi zone rỗng |
| I12 | 100.000 | None | ValueError | Zone null |
| I13 | -1 | "unknown" | ValueError của subtotal | Kiểm tra thứ tự lỗi |
| I14 | Thiếu đối số | inner | TypeError của lời gọi hàm | Thiếu field/đối số |

I13 chỉ có expected rõ vì hợp đồng **đã quy định** subtotal được kiểm tra trước zone. Nếu không có yêu cầu này, không nên khóa test vào thứ tự báo lỗi tùy ý trong mã. Trong API HTTP, thiếu một field JSON và truyền null có thể là hai lớp riêng, còn lỗi thiếu đối số là hành vi của ngôn ngữ Python.

### 8.3. Bảng bao phủ theo yêu cầu

| Quy tắc | Test liên quan |
| --- | --- |
| subtotal không được âm | I01, I02 |
| subtotal không vượt 2.000.000 | I03, I04 |
| Hai đầu miền được chấp nhận | F01, F09, F10, F16 |
| Inner miễn phí từ 500.000 | F04, F05, F06 |
| Outer miễn phí từ 1.000.000 | F12, F13, F14 |
| Zone đổi kết quả phí | F07, F11, F17, F18 |
| Kiểm tra kiểu subtotal | I05–I08 |
| Kiểm tra zone | I09–I12 |
| Thứ tự ưu tiên khi nhiều trường lỗi | I13 |

Bảng giúp phát hiện lớp hoặc ngưỡng chưa được test và tránh xóa một ca quan trọng chỉ vì nó “gần giống” ca khác.

## 9. Tự động hóa bằng Python và pytest

Dưới đây là một hàm minh họa theo đúng hợp đồng. Trong dự án thực tế, expected của test phải bắt nguồn từ **đặc tả độc lập**, không sao chép máy móc cùng biểu thức điều kiện đang triển khai.

~~~python
def delivery_fee(subtotal_vnd: int, zone: str) -> int:
    # Không để True được coi như số nguyên 1 trong Python.
    if type(subtotal_vnd) is not int:
        raise TypeError("subtotal_vnd must be an integer VND amount")

    if subtotal_vnd < 0 or subtotal_vnd > 2_000_000:
        raise ValueError("subtotal_vnd is out of range")

    if zone not in ("inner", "outer"):
        raise ValueError("zone is not supported")

    if zone == "inner":
        return 0 if subtotal_vnd >= 500_000 else 20_000

    return 0 if subtotal_vnd >= 1_000_000 else 40_000
~~~

Ca test được tham số hóa với thư viện **pytest**. Khi dùng thật, cần import hàm từ module ứng dụng hoặc đặt cạnh test cho ví dụ tự học:

~~~python
import pytest


@pytest.mark.parametrize(
    "subtotal,zone,expected",
    [
        (0, "inner", 20_000),
        (1, "inner", 20_000),
        (100_000, "inner", 20_000),
        (499_999, "inner", 20_000),
        (500_000, "inner", 0),
        (500_001, "inner", 0),
        (750_000, "inner", 0),
        (1_999_999, "inner", 0),
        (2_000_000, "inner", 0),
        (0, "outer", 40_000),
        (750_000, "outer", 40_000),
        (999_999, "outer", 40_000),
        (1_000_000, "outer", 0),
        (1_000_001, "outer", 0),
        (1_500_000, "outer", 0),
        (2_000_000, "outer", 0),
        (500_000, "outer", 40_000),
        (999_999, "inner", 0),
    ],
)
def test_delivery_fee_valid(subtotal, zone, expected):
    assert delivery_fee(subtotal, zone) == expected


@pytest.mark.parametrize(
    "subtotal,zone,error_type",
    [
        (-1, "inner", ValueError),
        (-100, "inner", ValueError),
        (2_000_001, "outer", ValueError),
        (2_100_000, "inner", ValueError),
        (500_000.0, "inner", TypeError),
        ("500000", "inner", TypeError),
        (True, "inner", TypeError),
        (None, "inner", TypeError),
        (100_000, "INNER", ValueError),
        (100_000, "unknown", ValueError),
        (100_000, "", ValueError),
        (100_000, None, ValueError),
        (-1, "unknown", ValueError),
    ],
)
def test_delivery_fee_invalid(subtotal, zone, error_type):
    with pytest.raises(error_type):
        delivery_fee(subtotal, zone)


def test_missing_subtotal():
    with pytest.raises(TypeError):
        delivery_fee(zone="inner")
~~~

Bộ test này tập trung vào **đầu vào/đầu ra và ngoại lệ**, không yêu cầu database. Ứng dụng thực còn cần kiểm thử HTTP, dữ liệu thực, xác thực và các phụ thuộc khác.

### 9.1. Ví dụ lỗi so sánh tại đúng biên

Nếu điều kiện inner bị sửa thành:

~~~python
# Sai vì đúng 500.000 phải được miễn phí.
if zone == "inner":
    return 0 if subtotal_vnd > 500_000 else 20_000
~~~

F04 với 499.999 vẫn đạt; F06 với 500.001 vẫn đạt; nhưng **F05 với 500.000 thất bại**. Đó là lý do test “tại biên” có giá trị riêng. Kỹ thuật *mutation testing* chủ động tạo thay đổi nhỏ trong điều kiện để đánh giá bộ kiểm thử có phát hiện bug hay không.

## 10. Biên miền, biên nghiệp vụ và biên biểu diễn

Không phải mọi biên đều là min/max của một biến.

### 10.1. Biên miền

Với số lượng nguyên từ 1 đến 99:

~~~text
0 | 1 | 2 | ... | 98 | 99 | 100
sai đúng đúng    đúng đúng sai
~~~

Các ca 0, 1, 2, 98, 99, 100 rất hữu ích để phát hiện lỗi so sánh.

### 10.2. Biên đổi quy tắc

Giả sử quy tắc tích điểm:

~~~text
0–199.999 VND     -> 0 điểm
200.000–999.999   -> 10 điểm
Từ 1.000.000      -> 50 điểm
~~~

Cần kiểm tra: **199.999, 200.000, 200.001** và **999.999, 1.000.000, 1.000.001**. Tất cả đều có thể nằm trong miền số tiền hợp lệ, nhưng có những thay đổi hành vi ở mốc 200.000 và 1.000.000.

### 10.3. Biên biểu diễn dữ liệu

Một kiểu số nguyên không dấu 8 bit lưu được 0–255. Một số nguyên có dấu theo biểu diễn bù hai với b bit thường có miền -2^(b-1) đến 2^(b-1)-1. JavaScript kiểu **Number** chỉ bảo đảm biểu diễn chính xác mọi số nguyên trong khoảng ±(2^53−1).

Nếu yêu cầu dùng giá trị lớn hơn giới hạn biểu diễn an toàn, phải đánh giá chuyển đổi và chọn kiểu phù hợp, ví dụ số nguyên lớn hoặc chuỗi theo hợp đồng. Biên biểu diễn có thể gây **tràn số, mất chính xác hoặc biến thành giá trị không mong đợi**, ngay cả khi giá trị hợp lệ theo nghiệp vụ.

## 11. EP/BVA cho chuỗi và văn bản

Giả sử username từ 3 đến 20 **ký tự Latin không dấu hoặc chữ số**, ký tự đầu là chữ. Các lớp có thể gồm:

| Lớp | Đại diện | Kỳ vọng |
| --- | --- | --- |
| Đúng định dạng, dài 3–20 | "user01" | Hợp lệ |
| Quá ngắn | "ab" | Từ chối |
| Quá dài | Chuỗi hợp lệ có 21 ký tự | Từ chối |
| Ký tự đầu là số | "1abc" | Từ chối |
| Ký tự bị cấm | "ab!" | Từ chối |
| Rỗng | "" | Từ chối |
| Null / thiếu | null / không có field | Theo hợp đồng; giả định từ chối |
| Sai kiểu | 12345 | Từ chối |

Biên độ dài: **2, 3, 4, 19, 20, 21**. Khi kiểm tra giới hạn độ dài, giữ các điều kiện khác hợp lệ để biết chính xác nguyên nhân thất bại.

### 11.1. “Độ dài ký tự” cần một đơn vị rõ ràng

Với văn bản Unicode, có nhiều cách đếm:

- **Byte UTF-8:** một code point có thể dùng nhiều byte.
- **Code point Unicode:** đơn vị mã, không đồng nhất với byte.
- **Code unit UTF-16:** được một số runtime dùng để tính độ dài chuỗi.
- **Grapheme cluster:** một ký tự mà người dùng nhìn thấy có thể bao gồm nhiều code point.

Ví dụ một chữ có dấu có thể có dạng Unicode được dựng từ chữ nền và dấu kết hợp, hoặc dạng mã hóa khác trông giống hệt. Emoji ghép cũng có thể gồm nhiều code point. Nếu hệ thống hỗ trợ Unicode, yêu cầu “tối đa 20 ký tự” phải xác định **đếm gì và chuẩn hóa thế nào**.

Nếu giới hạn là 20 **byte**, phải tạo chuỗi dài đúng 19, 20, 21 byte sau khi mã hóa, không chỉ đếm số ký tự hiển thị. Nếu giới hạn là 20 **grapheme**, phải dùng phương pháp đếm grapheme tương ứng, không thay bằng độ dài UTF-16 code unit.

## 12. EP/BVA cho số thực và tiền

Với số thực, “ngay trên b” phụ thuộc **miền và độ chính xác** được cho phép. Nếu nhiệt độ hợp lệ 0,0–100,0 °C, bước đo đúng 0,1 °C, các điểm quanh đầu dưới là -0,1; 0,0; 0,1 và quanh đầu trên là 99,9; 100,0; 100,1.

Nếu dữ liệu cho phép số thực bất kỳ, 0,1 **không phải** số thực gần nhất với 0. Các kiểu dấu phẩy động chỉ biểu diễn một số giá trị rời rạc; khi cần kiểm tra sát biên theo biểu diễn máy, có thể dùng hàm như **nextafter**. Không tự chọn một bước mà chưa có căn cứ về kiểu hoặc yêu cầu.

### 12.1. Sai số biểu diễn

Trong Python sử dụng float nhị phân:

~~~python
print(0.1 + 0.2 == 0.3)
# False
~~~

Khi cần chính xác cho tiền, nên cân nhắc số nguyên đơn vị tiền nhỏ nhất hoặc kiểu thập phân với quy tắc làm tròn được xác định. Nếu yêu cầu “số nguyên VND”, đầu vào 500000.0 có thể phải **bị từ chối về kiểu** dù bằng 500000 theo toán học.

### 12.2. Biên làm tròn

Các trường hợp sát mốc 0,5 đơn vị có thể làm thay đổi kết quả, tùy chính sách:

- Làm tròn half-up, half-even hay hướng về 0?
- Làm tròn từng dòng rồi cộng, hay cộng trước rồi làm tròn?
- Cho phép bao nhiêu chữ số thập phân?
- Giá trị âm có dùng cùng quy tắc không?

Nếu chưa quy định cách làm tròn, cần hoàn thiện đặc tả trước khi viết expected.

## 13. EP/BVA cho ngày, giờ và thời hạn

Ngày giờ có nhiều ranh giới: phút cuối của thời hạn, kết thúc tháng, năm nhuận, múi giờ, thời điểm chuyển giờ mùa hè (*DST*) tại những nơi có áp dụng.

Ví dụ yêu cầu “cho phép hủy chỗ **trước 17:00:00 ngày 30/06/2026 theo giờ Việt Nam**”; hệ thống xử lý chính xác tới giây:

| Thời điểm (Asia/Ho_Chi_Minh) | Kết quả |
| --- | --- |
| 16:59:59 | Cho phép |
| 17:00:00 | Từ chối |
| 17:00:01 | Từ chối |

Nếu yêu cầu đổi thành “đến hết 17:00:00”, điểm **đúng tại** ranh giới sẽ cho kết quả khác. Test phải phản ánh điều kiện mở/đóng thật sự.

Các lớp cần cân nhắc:

- Ngày 28/02, 29/02, 01/03 trong năm nhuận và không nhuận.
- Ngày cuối tháng 30 hoặc 31 ngày, chuyển tháng và chuyển năm.
- Chuỗi thời điểm có offset, không có offset, sai định dạng.
- Trường hợp địa phương có giờ bị bỏ qua hoặc xuất hiện hai lần vì DST.
- Ngày hết hạn tính đến **đầu ngày** hay **cuối ngày**.

Không tự cộng 24 giờ và mặc định đó luôn là “cùng giờ địa phương ngày mai”: có nơi một ngày lịch có thể dài 23 hoặc 25 giờ. Cần chọn phép toán trên thời điểm tuyệt đối hay ngày lịch tùy mục đích nghiệp vụ.

## 14. EP/BVA cho mảng, tệp và phân trang

### 14.1. Số phần tử và chỉ số

Nếu API nhận 1–50 mã sản phẩm, thử kích thước **0, 1, 2, 49, 50, 51**. Ngoài số phần tử, cần các lớp như **mã trùng lặp, phần tử null, phần tử sai định dạng** nếu hợp đồng cấm.

Với mảng n phần tử và chỉ số bắt đầu từ 0, chỉ số hợp lệ thường là **0 đến n−1**. Với n = 5, các điểm -1, 0, 1, 3, 4, 5 giúp phát hiện điều kiện sai **index ≤ n** thay vì **index < n**. Riêng n = 0 cần thử vì không có chỉ số hợp lệ.

### 14.2. Kích thước byte khác độ dài danh sách

Một danh sách 50 tên ngắn có thể hợp lệ theo giới hạn số phần tử, nhưng JSON tổng cộng vẫn quá lớn nếu mỗi tên là chuỗi rất dài. Nếu API giới hạn **dung lượng payload**, phải phân lớp và kiểm tra biên theo **byte** riêng.

### 14.3. Phân trang

Giả sử page đánh từ 1, pageSize nguyên 1–100. Các biên là:

- page = 0, 1, 2.
- pageSize = 0, 1, 2, 99, 100, 101.
- Tổng số bản ghi bằng 0, bằng pageSize, bằng pageSize+1, bằng k×pageSize hoặc k×pageSize+1.

Các trường hợp “trang cuối vừa đủ” hay “trang cuối còn một bản ghi” thường làm lộ bug trả thừa, trả thiếu hoặc sinh trang rỗng. Kỳ vọng trang vượt quá tổng số trang (trả rỗng hay trả lỗi) phải được **đặc tả**, không suy diễn từ ví dụ.

## 15. Nhiều tham số và bùng nổ tổ hợp

Giả sử có n biến số độc lập, mỗi biến thử năm giá trị **min, min+1, nominal, max−1, max**. Nếu kết hợp toàn bộ:

~~~text
Số ca tổ hợp đầy đủ = 5^n

n = 2 -> 25 ca
n = 3 -> 125 ca
n = 5 -> 3.125 ca
~~~

Một cách giảm số ca là **thay một biến mỗi lần**, giữ các biến khác ở giá trị danh định. Với mô hình năm giá trị, bốn điểm khác danh định cho mỗi biến, số ca là:

~~~text
Số ca BVA thay từng biến = 4n + 1
~~~

Nếu bổ sung hai giá trị ngoài miền **min−1** và **max+1** cho mỗi biến, một dạng **robust BVA** có:

~~~text
Số ca robust BVA thay từng biến = 6n + 1
~~~

Đây là **công thức cho mô hình chọn điểm cụ thể**, không phải quy tắc áp dụng cho mọi bài toán. Miền quá ngắn có điểm trùng, giới hạn có bước khác 1, nhiều ngưỡng nội bộ hoặc tham số phụ thuộc nhau đều cần điều chỉnh.

### 15.1. Rủi ro khi chỉ thay một biến

Ở ví dụ giao hàng:

- Nếu luôn giữ zone = inner, ta **không kiểm tra** ngưỡng 1.000.000 của outer.
- Nếu luôn giữ subtotal = 750.000, ta thấy khác biệt theo zone nhưng **không kiểm tra** điểm biên 500.000/1.000.000.

Cần bổ sung **bảng quyết định** hoặc các tổ hợp có ý nghĩa nghiệp vụ.

### 15.2. Pairwise và các tương tác nhiều hơn hai biến

*Pairwise testing* cố gắng bảo đảm mọi cặp giá trị hoặc lớp của hai tham số được xuất hiện trong một ca nào đó. Kỹ thuật hữu ích khi nhiều lỗi do tương tác của hai yếu tố, nhưng không bảo đảm phát hiện lỗi chỉ xuất hiện khi **ba hoặc nhiều điều kiện cùng đúng**.

Nếu yêu cầu quy định cụ thể một tổ hợp ba điều kiện, phải tạo test trực tiếp cho nó, bất kể dùng công cụ rút gọn tổ hợp nào.

## 16. Chọn ca âm và xử lý nhiều trường sai

Nếu quantity phải là **số nguyên 1–20**:

| Lớp không hợp lệ | Ví dụ | Nguyên nhân |
| --- | --- | --- |
| Ngoài biên dưới | 0, -1 | Vi phạm min |
| Ngoài biên trên | 21, 100 | Vi phạm max |
| Số thập phân | 1.5 | Sai kiểu hoặc không nguyên |
| Chuỗi số | "10" | Có thể bị ép kiểu ngoài ý muốn |
| Boolean | True | Có thể bị hiểu là 1 |
| Null | None | Chính sách giá trị null |
| Thiếu | Không có quantity | Chính sách field bắt buộc |
| Quá lớn | Số vượt miền lưu an toàn | Tràn hoặc mất chính xác |

Để **cô lập nguyên nhân**, thường chỉ làm một điều kiện sai trong mỗi test âm và giữ những trường khác hợp lệ. Sau đó bổ sung test chứa nhiều điều kiện sai nếu cần kiểm tra thứ tự lỗi hoặc khả năng xử lý đồng thời.

Nếu đặc tả chỉ nói “tuổi từ 18 đến 65” mà không nói 18.5 và chuỗi "18" có được chuyển đổi hay không, ta **chưa có expected đáng tin cậy**. Cần ghi nhận giả định hoặc làm rõ hợp đồng trước khi kết luận bug.

## 17. Đo độ bao phủ theo lớp và biên

Sau khi chọn test, nên kiểm tra mức bao phủ **theo yêu cầu**. Đếm số test chạy thành công không cho biết ranh giới nào vẫn chưa được kiểm tra.

| Chỉ số | Câu hỏi | Giới hạn |
| --- | --- | --- |
| Bao phủ lớp hợp lệ | Mỗi lớp hợp lệ có ít nhất một test? | Không chứng minh toàn bộ lớp đúng |
| Bao phủ lớp không hợp lệ | Mỗi loại lỗi đã có đại diện? | Có thể thiếu loại lỗi chưa nhận diện |
| Bao phủ biên | Mỗi ngưỡng quan trọng có điểm tại và hai phía? | Không bảo đảm mọi giá trị giữa các ngưỡng |
| Bao phủ nhánh nghiệp vụ | Mỗi nhánh quyết định có test? | Tương tác nhiều nhánh vẫn có thể thiếu |
| Bao phủ mã nguồn | Những câu lệnh/nhánh nào đã thực thi? | Không chứng minh kết quả đúng yêu cầu |
| Bao phủ tổ hợp | Những cặp hoặc bộ điều kiện nào đã chạy? | Mức cặp không bao phủ mọi bộ ba trở lên |

Ví dụ có mười lớp đã xác định và tám lớp được ít nhất một test chạm đến, tỷ lệ **bao phủ lớp theo định nghĩa đó** là 8/10 = 80%. Nhưng nếu lớp thiếu là trường hợp làm thất thoát tiền hoặc vượt quyền truy cập, 80% không đủ để kết luận an toàn.

**Code coverage khác coverage theo đặc tả.** Một nhánh đã chạy nhưng không có assertion đúng vẫn có thể là test yếu. Ngược lại, một quy tắc hoàn toàn chưa được lập trình sẽ không thể được phát hiện chỉ bằng việc đọc báo cáo branch coverage từ đoạn code đã có.

Một bảng quản lý nên chứa: ID yêu cầu, lớp tương đương, biên, ID test, expected, mức ưu tiên, kết quả gần nhất và phiên bản đặc tả. Khi thay đổi chính sách, bảng đó giúp tìm đúng test cần cập nhật.

## 18. Khi kết quả còn phụ thuộc vào trạng thái hệ thống

EP/BVA cho dữ liệu đầu vào là nền tảng, nhưng nhiều chức năng còn phụ thuộc **trạng thái**.

Mã giảm giá đúng định dạng có thể:

- Chưa đến ngày bắt đầu.
- Đang có hiệu lực.
- Đã hết hạn.
- Đã dùng hết số lượt.
- Bị khóa.
- Chỉ hợp lệ với một nhóm tài khoản.

Đây là các **lớp tương đương theo trạng thái**; ngày bắt đầu và hết hạn tạo thêm **biên thời gian**. Khi kiểm thử chức năng từ API đến database, phải tạo dữ liệu ban đầu và đồng hồ kiểm thử có thể lặp lại. Một test “mã còn lượt” nhưng số lượt tự giảm sau mỗi lần chạy sẽ dễ thành **flaky test**.

Ví dụ một mã khuyến mại hợp lệ từ 00:00 ngày 01/08/2026 đến **trước** 00:00 ngày 01/09/2026 theo Asia/Ho_Chi_Minh:

| Thời điểm | Kỳ vọng |
| --- | --- |
| 31/07/2026 23:59:59 | Chưa hợp lệ |
| 01/08/2026 00:00:00 | Bắt đầu hợp lệ |
| 01/08/2026 00:00:01 | Hợp lệ |
| 31/08/2026 23:59:59 | Hợp lệ |
| 01/09/2026 00:00:00 | Đã hết hạn |
| 01/09/2026 00:00:01 | Đã hết hạn |

Đối với logic thuần túy, dùng **fake/stub** để chủ động cấp trạng thái. Với kiểm thử tích hợp, dùng fixture hoặc dữ liệu test được cô lập. Phải giữ kỳ vọng thống nhất giữa các tầng.

## 19. Các đặc tính bất biến và kiểm thử sinh dữ liệu

EP và BVA có thể kết hợp với kiểm thử dựa trên thuộc tính (*property-based testing*) hoặc biến đổi (*metamorphic testing*).

Ví dụ tính phí giao hàng, ta có các thuộc tính từ **đặc tả**:

1. Với subtotal hợp lệ, phí chỉ thuộc tập **{0, 20.000, 40.000}**.
2. Với cùng zone và subtotal hợp lệ tăng, phí **không được tăng** trong chính sách đã quy định.
3. Với inner, subtotal từ 500.000 trở lên luôn có phí 0.
4. Với outer, subtotal dưới 1.000.000 luôn có phí 40.000.
5. subtotal không hợp lệ phải bị từ chối, không được âm thầm tính phí.

Khi kiểm thử tự động sinh nhiều giá trị, các thuộc tính này có thể phát hiện lỗi **ở giữa lớp**, không chỉ tại biên. Nhưng cần tránh tạo các “thuộc tính” không có trong hợp đồng: nếu chính sách phí không đơn điệu, thuộc tính 2 sẽ không đúng.

Có thể kết hợp:

~~~text
BVA:
  499.999, 500.000, 500.001
  999.999, 1.000.000, 1.000.001

Property-based testing:
  Tự sinh nhiều subtotal hợp lệ và zone hợp lệ.
  Kiểm tra các thuộc tính đã được xác nhận.
  Khi lỗi, rút gọn trường hợp để dễ tái hiện.

Regression testing:
  Lưu lại input cụ thể đã làm chương trình sai.
~~~

Tính toán expected bằng chính cùng một biểu thức điều kiện của mã đang được kiểm thử có thể tạo **lỗi tương quan**: code sai và test sai theo giống một cách. Nên dựa vào bảng quyết định độc lập, ví dụ xác nhận bằng người sở hữu yêu cầu.

## 20. Chọn test theo rủi ro

Khi nguồn lực có hạn, ưu tiên:

1. **Ngưỡng ảnh hưởng trực tiếp tới nghiệp vụ:** đủ tuổi, chiết khấu, chuyển tiền, hạn mức, mức phí.
2. **Biên có ảnh hưởng bảo mật:** kích thước file upload, số lần thử đăng nhập, giới hạn tài nguyên, phân quyền.
3. **Biên dễ lỗi do biểu diễn:** số thực, tiền, Unicode, timezone, tràn số và ép kiểu.
4. **Biên thường dùng:** trường rỗng, một phần tử, trang đầu/cuối, số lượng tối đa.
5. **Tương tác rủi ro cao:** vai trò người dùng, khu vực, cấp dịch vụ hoặc trạng thái tài khoản làm thay đổi điều kiện.

Ưu tiên dựa trên **khả năng xảy ra và hậu quả khi sai**, kết hợp bằng chứng từ sự cố trước đây. Một trường hợp hiếm nhưng có thể tính tiền sai nhiều lần đáng ưu tiên hơn một lỗi hiển thị ít ảnh hưởng.

EP/BVA có thể triển khai ở các tầng khác nhau:

- **Unit test:** kiểm tra hàm, điều kiện và phép tính nhanh, độc lập.
- **API test:** kiểm tra kiểu JSON, trạng thái HTTP, mã lỗi, quyền và hợp đồng.
- **Integration test:** kiểm tra dữ liệu, schema và phụ thuộc có trạng thái.
- **End-to-end test:** kiểm tra luồng người dùng quan trọng.

Không nhất thiết chạy cùng một bảng ca lớn ở mọi tầng. Đặt phần lớn các giá trị biên ở **tầng rẻ nhất nhưng đủ tin cậy**, rồi bổ sung các test tầng cao cho điểm tích hợp quan trọng.

## 21. Những sai lầm phổ biến

### 21.1. Chỉ chia “hợp lệ” và “không hợp lệ”

Nếu miền hợp lệ có nhiều nhánh, như phí giao hàng inner/outer hoặc điểm số đổi loại tại 50 và 80, một lớp hợp lệ duy nhất quá rộng. Hãy tách theo hành vi cần kiểm tra.

### 21.2. Chỉ thử các số ở giữa

Số 35 trong miền 18–65 không phát hiện điều kiện bị viết thành **>18 và <65**. Thêm biên dưới và trên.

### 21.3. Quên điểm chính xác tại ngưỡng

Với quy tắc miễn phí từ 500.000, cả 499.999 và 500.001 có thể đúng dù mã dùng **>500.000** thay vì **≥500.000**. Test 500.000 là trường hợp phát hiện trực tiếp.

### 21.4. Tự chọn bước một đơn vị cho mọi kiểu

Với tiền hai chữ số thập phân, “ngay trên 5,00” có thể là 5,01; với số nguyên là 6; với float có thể là giá trị biểu diễn được tiếp theo. Hãy xác định miền trước khi sinh biên.

### 21.5. Một test chứa quá nhiều điều kiện lỗi

Nếu cả email, tuổi và mật khẩu đều sai, hệ thống chỉ trả lỗi đầu tiên, ta khó biết hai trường còn lại có được kiểm tra đúng. Thường cô lập từng lớp lỗi trước, rồi thử kết hợp khi có yêu cầu.

### 21.6. Coi mọi giá trị trong một lớp đều chắc chắn đúng

Lớp tương đương là một **giả thiết giảm số ca**. Nếu một giá trị nội bộ làm lộ bug riêng, cần điều tra, tách lại lớp nếu có quy tắc mới và lưu test hồi quy.

### 21.7. Sao chép expected từ code hiện tại

Nếu mã đang dùng sai toán tử so sánh, viết expected theo mã sẽ tạo test “xanh” dù sai đặc tả. Hãy xây expected từ yêu cầu hoặc phép tính độc lập.

### 21.8. Dùng số lượng test làm thước đo duy nhất

Một trăm test lặp cùng lớp không tương đương với test bao phủ mười lớp và nhiều ranh giới. Cần ma trận bao phủ và đánh giá rủi ro, không chỉ đếm ca.

### 21.9. Bỏ qua dữ liệu và trạng thái ban đầu

Test tạo đơn phụ thuộc vào tồn kho, giá hoặc trạng thái tài khoản; nếu dữ liệu thay đổi giữa các lần chạy, kết quả không ổn định. Dùng fixture, đồng hồ kiểm thử và các phụ thuộc được kiểm soát.

### 21.10. Không cập nhật test khi yêu cầu đổi

Nếu ngưỡng giao hàng từ 500.000 đổi sang 600.000, phải phân lớp và lập BVA lại. Bộ test cũ đang đạt không chứng minh hệ thống tuân thủ chính sách mới.

## 22. Quy trình thực hành từ yêu cầu đến mã test

**Bước 1 — Viết lại yêu cầu ở dạng kiểm chứng được.**

Ví dụ: “quantity là số nguyên 1–20 gồm hai đầu; từ 10 trở lên được giảm giá 5%.”

**Bước 2 — Xác định kiểu và miền đầu vào.**

Số nguyên, bước 1, bắt buộc, không nhận null hoặc chuỗi số.

**Bước 3 — Liệt kê lớp tương đương.**

- quantity < 1: sai.
- 1–9: hợp lệ, không giảm giá.
- 10–20: hợp lệ, được giảm giá.
- quantity > 20: sai.
- Sai kiểu, null, thiếu: các lớp lỗi khác.

**Bước 4 — Tìm tất cả biên.**

- 0, 1, 2 quanh biên dưới.
- 9, 10, 11 quanh ngưỡng giảm giá.
- 19, 20, 21 quanh biên trên.

**Bước 5 — Thêm đại diện nội bộ.**

Ví dụ 5 trong lớp 1–9 và 15 trong lớp 10–20.

**Bước 6 — Lập bảng ca.**

Ghi ID, precondition, input, expected, lớp/biên liên quan, nguồn yêu cầu.

**Bước 7 — Tự động hóa.**

Dùng parameterized test, assertion kiểm tra kết quả cụ thể; tránh phụ thuộc thứ tự chạy.

**Bước 8 — Rà soát khoảng trống.**

Có trường sai kiểu chưa thử? Có ngưỡng nội bộ hoặc nhiều biến làm đổi quy tắc? Có trạng thái database cần khởi tạo?

**Bước 9 — Chạy test và phân tích lỗi.**

Khi test thất bại, phân biệt bug triển khai, bug trong expected, môi trường sai và đặc tả chưa rõ. Một giá trị làm lộ hành vi mới có thể khiến phân hoạch cần sửa.

**Bước 10 — Lưu ca hồi quy.**

Giữ test của bug đã sửa ở đúng tầng kiểm thử, để lỗi không trở lại khi bảo trì mã.

## 23. Bài tập tự luyện có gợi ý giải

### Bài 1 — Phân loại điểm số

Hệ thống chấp nhận điểm nguyên 0–100: 0–49 chưa đạt; 50–79 đạt; 80–100 giỏi.

**Yêu cầu:** xác định lớp tương đương, ca ở tất cả các biên và đại diện giữa lớp.

**Gợi ý lời giải:**

| Lớp | Miền | Kết quả |
| --- | --- | --- |
| P1 | x < 0 | Không hợp lệ |
| P2 | 0–49 | Chưa đạt |
| P3 | 50–79 | Đạt |
| P4 | 80–100 | Giỏi |
| P5 | x > 100 | Không hợp lệ |

Các điểm quan trọng: **-1, 0, 1; 49, 50, 51; 79, 80, 81; 99, 100, 101**. Thử thêm 25, 65, 90 làm đại diện lớp hợp lệ. Nếu điểm phải nguyên, số thực và chuỗi là các lớp sai kiểu.

### Bài 2 — Mật khẩu Unicode

Mật khẩu từ 8 đến 64 **Unicode code point**, bắt buộc chứa ít nhất một chữ cái và một chữ số.

**Yêu cầu:** thiết kế test độ dài, định dạng và giải thích vì sao 8 code point không nhất thiết bằng 8 byte UTF-8.

**Gợi ý:** độ dài **7, 8, 9, 63, 64, 65**; chỉ chữ; chỉ số; hỗn hợp hợp lệ; null; thiếu; chuỗi có dấu kết hợp. Giữ định dạng hợp lệ trong test riêng về độ dài. Một code point có thể cần nhiều byte UTF-8.

### Bài 3 — Hạn mức rút tiền

ATM cho rút tiền nguyên dương, bội số **50.000 VND**, không vượt **2.000.000 VND** mỗi giao dịch; giả sử máy và tài khoản đều đủ tiền.

**Yêu cầu:** chia lớp và chọn giá trị biên cho tính dương, bội số và hạn mức.

**Gợi ý:** số không dương; số dương không chia hết 50.000; bội số hợp lệ 50.000–2.000.000; số quá hạn mức; sai kiểu. Kiểm tra **0, 1, 49.999, 50.000, 50.001, 1.950.000, 2.000.000, 2.000.001, 2.050.000**. Giá trị 2.050.000 là **bội số 50.000 tiếp theo** trên trần; 2.000.001 chỉ là một đơn vị trên trần.

### Bài 4 — Phân trang

API page đánh từ 1; pageSize là số nguyên từ 1 đến 100. Tổng có **201 bản ghi** với thứ tự ổn định.

**Yêu cầu:** thiết kế BVA cho pageSize và page khi pageSize = 100.

**Gợi ý:** pageSize = 0,1,2,99,100,101. Với pageSize 100: trang 1 và 2 có 100 bản ghi; trang 3 có 1; trang 4 vượt số trang. API trả trang rỗng hay lỗi khi vượt giới hạn phải được **đặc tả** trước khi kiểm tra.

### Bài 5 — Thời hạn dùng voucher

Voucher sử dụng được từ **00:00 ngày 01/08/2026** đến **trước 00:00 ngày 01/09/2026**, theo Asia/Ho_Chi_Minh, độ chính xác một giây.

**Yêu cầu:** chọn ba điểm quanh mỗi biên và mô tả expected.

**Gợi ý:** 31/07 23:59:59 (sai), 01/08 00:00:00 (đúng), 01/08 00:00:01 (đúng); 31/08 23:59:59 (đúng), 01/09 00:00:00 (sai), 01/09 00:00:01 (sai). Kiểm tra riêng trường hợp chuỗi thời điểm không có timezone nếu API có thể nhận.

### Bài 6 — Hai loại khách hàng

Chính sách miễn phí vận chuyển nếu **VIP** mua từ 300.000 VND hoặc **khách thường** mua từ 500.000 VND, với subtotal nguyên hợp lệ 0–2.000.000 VND.

**Yêu cầu:** lập lớp theo loại khách và biên theo từng ngưỡng; chọn trường hợp kiểm tra tương tác.

**Gợi ý:** VIP: 299.999, 300.000, 300.001. Khách thường: 499.999, 500.000, 500.001. Dùng cùng subtotal **400.000** với VIP và khách thường để kỳ vọng khác nhau. Thêm -1, 0, 2.000.000, 2.000.001 cho biên miền.

### Bài 7 — Đánh giá bộ test thiếu biên

Một hàm dùng điều kiện sai **age > 18 and age <= 65**. Bộ test hiện tại kiểm tra 25, 35, 60, 70.

**Yêu cầu:** giải thích vì sao các test có thể đều đạt; chọn test tối thiểu phát hiện lỗi và đề xuất bộ BVA có khả năng hồi quy.

**Gợi ý:** thiếu đúng **18**. Nếu expected của 18 là hợp lệ, một test 18 đã bắt được lỗi cụ thể. Bộ BVA rộng hơn gồm 17,18,19 và 64,65,66 bảo vệ cả hai đầu mút khỏi lỗi về sau.

### Bài 8 — Phát hiện yêu cầu còn mơ hồ

Đề bài ghi: “Mật khẩu dài tối đa 20 ký tự; mã ưu đãi có hiệu lực đến ngày 31/12.”

**Yêu cầu:** nêu những câu hỏi cần làm rõ trước khi lập test.

**Gợi ý:** 20 là số byte, code point, code unit hay grapheme? Có độ dài tối thiểu? Có chuẩn hóa Unicode? “Đến ngày 31/12” gồm cả ngày đó không? Theo timezone nào? Ngày hết hạn tính đến 23:59:59, hết một mili giây cuối cùng hay trước 00:00 ngày sau? Cách trả lỗi khi thiếu trường là gì?

## 24. Bảng kiểm trước khi hoàn thành

- [ ] Expected dựa trên hợp đồng đã xác nhận.
- [ ] Kiểu dữ liệu, đơn vị đo, miền hợp lệ, null và thiếu trường được định nghĩa rõ.
- [ ] Các lớp hợp lệ và không hợp lệ quan trọng đã được liệt kê.
- [ ] Miền hợp lệ có nhiều nhánh nghiệp vụ đã được phân lớp phù hợp.
- [ ] Mỗi biên có ca **dưới–tại–trên** khi kiểu dữ liệu cho phép.
- [ ] Có biên **nội bộ** của chính sách, không chỉ min/max tổng thể.
- [ ] Dữ liệu Unicode, số thực, ngày giờ và giới hạn biểu diễn được xem xét nếu liên quan.
- [ ] Ca âm thường cô lập từng nguyên nhân; kết hợp nhiều lỗi khi đặc tả yêu cầu.
- [ ] Các tham số hoặc trạng thái tương tác được kiểm tra.
- [ ] Mỗi test ghi input, expected, ID yêu cầu và mục đích.
- [ ] Test có dữ liệu và môi trường ban đầu có thể tái tạo.
- [ ] Có bảng đối chiếu lớp, biên và ca kiểm thử hiện có.
- [ ] Lỗi đã sửa được lưu thành ca hồi quy.
- [ ] Đã ghi rõ những rủi ro chưa được EP/BVA bao phủ.

## 25. Ghi nhớ

**Phân hoạch lớp tương đương** chia miền đầu vào lớn thành những lớp dự kiến có cách xử lý giống nhau theo yêu cầu; **phân tích giá trị biên** kiểm tra nơi điều kiện chuyển từ đúng sang sai hoặc nơi quy tắc nghiệp vụ đổi khác. Cách áp dụng hiệu quả là **đọc hợp đồng → phân lớp → tìm biên → chọn đại diện và điểm sát biên → xác định expected → xét tương tác → tự động hóa và rà soát bao phủ**.

Một bộ test có ít ca nhưng được chọn có lý do thường hữu ích hơn nhiều ca ngẫu nhiên không gắn với yêu cầu. Đồng thời, **không có một test đạt nào bảo đảm mọi giá trị cùng lớp đều đúng**. Cần kết hợp EP/BVA với kiểm thử trạng thái, tích hợp, tính chất bất biến và các rủi ro vận hành khác.

Trong tư duy khoa học máy tính, đây là việc **phân chia không gian đầu vào**, nhận diện **điểm chuyển của các mệnh đề logic**, rồi chọn mẫu để kiểm chứng đầu ra. Kỹ thuật có thể áp dụng từ một hàm số học đơn giản đến API, giao diện, cơ sở dữ liệu và hệ thống mạng phức tạp.
