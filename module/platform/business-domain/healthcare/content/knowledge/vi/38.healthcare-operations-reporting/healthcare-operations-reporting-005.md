# Thời gian từ chỉ định đến thực hiện và từ thực hiện đến trả kết quả

> **Trọng tâm bài học:** Tính hai độ chênh A/B và B/C bằng cách ghép đúng các số trên cùng một thẻ văn phòng phẩm giả lập, kín nội dung. **Nguyên tắc cốt lõi:** Chỉ đối chiếu đẳng thức cộng các trung bình khi tập thẻ và trọng số giống nhau; số thẻ bằng nhau chưa đủ chứng minh điều đó.

## Mục tiêu học tập

- Tính riêng độ chênh A→B và B→C trên một thẻ đủ dữ kiện.
- Phân biệt giá trị 0 với một ô không được cung cấp.
- Nhận ra thứ tự số không phù hợp với giả định của bài và tách thẻ đó khỏi phép tổng hợp.
- Công bố số thẻ đóng góp cho từng chỉ số thay vì chỉ đưa ra một số trung bình.
- Kiểm chứng khi nào đẳng thức cộng hai độ chênh còn đúng ở cấp tổng hợp.

## 1. Phạm vi của bài học

Bài thuộc chương **Báo cáo vận hành** của BUSINESS_DOMAIN_HEALTHCARE. Trong bài này, tên các chặng trong tiêu đề chỉ là bối cảnh đặt tên của chương. Toàn bộ phần thực hành được giới hạn ở **phép trừ giữa các giá trị tick tương đối do giảng viên cung cấp trên những thẻ văn phòng phẩm giả lập, kín nội dung**. Ba nhãn A, B, C là ký hiệu toán học; không gán chúng cho hoạt động y tế thực tế.

Tick trong bài là một giá trị số quy ước, không phải dấu thời gian trên đồng hồ. Không quy đổi tick sang giây, phút, giờ, ngày hoặc bất kỳ khoảng thời gian thực nào. Không suy ra quy trình, tốc độ, mức độ ưu tiên hay quyết định ngoài bài tập từ các con số này. Nội dung bên trong thẻ không được biết và không cần được biết để làm phép tính.

Mục tiêu là hiểu một lỗi báo cáo phổ biến ở mức số học: hai phép trừ nhìn tương tự nhau nhưng có thể dùng những tập thẻ khác nhau. Nếu bỏ qua khác biệt đó, người đọc có thể cộng hoặc so sánh những số tổng hợp không có cùng mẫu số.

## 2. Từ điển dữ liệu tối thiểu

Mỗi thẻ có một mã giả lập và tối đa ba giá trị tick:

| Thuộc tính | Ý nghĩa trong bài | Quy tắc |
|---|---|---|
| Mã thẻ | Phân biệt các thẻ giấy giả lập | Không chứa thông tin về một người hoặc một dịch vụ thực tế |
| `tA` | Giá trị số được giảng viên ghi tại nhãn A | Có thể có hoặc thiếu |
| `tB` | Giá trị số được giảng viên ghi tại nhãn B | Có thể có hoặc thiếu |
| `tC` | Giá trị số được giảng viên ghi tại nhãn C | Có thể có hoặc thiếu |
| Trạng thái số học | Kết quả xét tính đủ và thứ tự số | Chỉ dùng cho bài tính trên thẻ |

Tất cả tick trong bộ đề dùng cùng một thang số quy ước. Gốc tham chiếu thuộc từng thẻ, vì vậy chỉ trừ hai giá trị **trên cùng một thẻ**. Không lấy B của thẻ này trừ A của thẻ khác. Có thể tổng hợp các độ chênh đã tính đúng, nhưng không dùng trung bình tick gốc của các nhóm thẻ khác nhau để thay thế cho việc ghép đúng cặp.

Bộ đề quy ước thứ tự số mong đợi là:

```text
tA ≤ tB ≤ tC
```

Dấu bằng được chấp nhận trong bài tập. Đây là giả định số học do giảng viên đặt ra, không phải phát biểu về bất kỳ hoạt động thực tế nào.

## 3. Hai độ chênh phải được tính riêng

Với một thẻ đủ A, B, C và thỏa giả định thứ tự:

```text
ΔAB = tB − tA
ΔBC = tC − tB
ΔAC = tC − tA
```

Ví dụ, thẻ X có A = 3, B = 11, C = 16:

```text
ΔAB = 11 − 3  = 8 tick
ΔBC = 16 − 11 = 5 tick
ΔAC = 16 − 3  = 13 tick
```

Phép đối chiếu trên cùng thẻ:

```text
ΔAB + ΔBC = (tB − tA) + (tC − tB)
          = tC − tA
          = ΔAC
```

B là giá trị chung của hai phép trừ. Không thay B bằng giá trị của thẻ khác và không tự chọn một trong nhiều giá trị B chưa được giảng viên xác nhận.

```mermaid
flowchart LR
    A["A: giá trị tA trên một thẻ"] --> AB["ΔAB = tB − tA"]
    B["B: giá trị tB trên cùng thẻ"] --> AB
    B --> BC["ΔBC = tC − tB"]
    C["C: giá trị tC trên cùng thẻ"] --> BC
    A --> AC["ΔAC = tC − tA"]
    C --> AC
    AB --> EQ["Đối chiếu: ΔAB + ΔBC = ΔAC"]
    BC --> EQ
    AC --> EQ
```

Sơ đồ chỉ mô tả quan hệ giữa ba số; không phải sơ đồ quy trình hay lịch thực hiện công việc.

## 4. Quy tắc xét dữ kiện trước khi trừ

### 4.1. Có đủ một cặp không đồng nghĩa có đủ cả bộ ba

- Có A và B, thiếu C: tính được ΔAB, chưa tính được ΔBC.
- Thiếu A, có B và C: tính được ΔBC, chưa tính được ΔAB.
- Có A và C, thiếu B: tính được hiệu C−A về số học, nhưng không phân rã được thành hai độ chênh kề nhau.
- Thiếu một ô không có nghĩa ô đó bằng 0.

Không nội suy B, không dùng trung bình của thẻ khác và không điền giá trị để làm cho mọi dòng đều có kết quả. Một giá trị được suy đoán sẽ thay đổi bài toán, không còn là phép tính trên dữ kiện đã cho.

### 4.2. Tách thẻ có mâu thuẫn thứ tự

Nếu hai nhãn đã có số mà thứ tự của chúng trái với giả định, đánh dấu thẻ là **cần giảng viên làm rõ**. Bài dùng một quy tắc bảo thủ, nhất quán: thẻ đã có mâu thuẫn thứ tự bị loại khỏi tất cả các phép tổng hợp đang xét, kể cả khi một cặp khác trên thẻ cho hiệu không âm.

Ví dụ A = 17, B = 13, C = 30 có B−A = −4. Không dùng trị tuyệt đối để biến thành 4. Cũng không giữ riêng C−B = 17 trong bảng tổng hợp của bài này. Cả thẻ được giữ ở nhóm cần làm rõ để tránh chọn phần thuận tiện rồi bỏ phần mâu thuẫn.

Cần kiểm tra cả các cặp có dữ kiện. Nếu B bị thiếu nhưng A > C, thẻ vẫn trái với giả định A≤B≤C. Nếu A≤C và B bị thiếu thì chưa có mâu thuẫn được chứng minh, nhưng vẫn chưa đủ dữ kiện tính hai độ chênh kề nhau.

### 4.3. Không âm thầm chọn giữa các số trùng nhãn

Nếu cùng một mã thẻ có hai giá trị khác nhau cho B mà đề chưa xác nhận giá trị dùng để tính, kết quả là chưa xác định. Không chọn số nhỏ hơn, số lớn hơn hay số xuất hiện sau theo ý người làm bài. Giữ nguyên ghi nhận về mâu thuẫn và yêu cầu giảng viên xác nhận dữ kiện.

Hai thẻ có bộ số A/B/C giống nhau không tự động là một thẻ trùng. Ngược lại, hai dòng cùng mã thẻ chưa chắc là hai thẻ độc lập. Cần làm rõ số lượng thẻ trước khi tính mẫu số; không tự gộp hoặc nhân đôi.

## 5. Bộ thẻ giả lập dùng xuyên suốt

Giảng viên cung cấp mười thẻ dưới đây. Dấu `—` nghĩa là không cung cấp giá trị, không phải 0. Các thẻ không chứa dữ kiện về một hoạt động thực tế nào.

| Mã thẻ | A | B | C | Nhận xét theo quy tắc bài tập |
|---|---:|---:|---:|---|
| T01 | 3 | 11 | 16 | Đủ bộ ba, đúng thứ tự số |
| T02 | 5 | 15 | 22 | Đủ bộ ba, đúng thứ tự số |
| T03 | 8 | 14 | 23 | Đủ bộ ba, đúng thứ tự số |
| T04 | 10 | 22 | 26 | Đủ bộ ba, đúng thứ tự số |
| T05 | 12 | 20 | — | Chỉ đủ cặp A/B |
| T06 | — | 18 | 25 | Chỉ đủ cặp B/C |
| T07 | 17 | 13 | 30 | A > B, cần làm rõ |
| T08 | 7 | 16 | 14 | B > C, cần làm rõ |
| T09 | 11 | 19 | 27 | Đủ bộ ba, đúng thứ tự số |
| T10 | 9 | 9 | 15 | Đủ bộ ba; A = B được chấp nhận |

### 5.1. Kết quả từng thẻ

| Mã thẻ | ΔAB | ΔBC | ΔAC dùng đối chiếu bộ ba | Cách đưa vào tổng hợp |
|---|---:|---:|---:|---|
| T01 | 8 | 5 | 13 | Nhóm đầy đủ và các nhóm theo cặp |
| T02 | 10 | 7 | 17 | Nhóm đầy đủ và các nhóm theo cặp |
| T03 | 6 | 9 | 15 | Nhóm đầy đủ và các nhóm theo cặp |
| T04 | 12 | 4 | 16 | Nhóm đầy đủ và các nhóm theo cặp |
| T05 | 8 | Không tính | Không tính | Chỉ nhóm A/B |
| T06 | Không tính | 7 | Không tính | Chỉ nhóm B/C |
| T07 | Không dùng | Không dùng | Không dùng | Tách cả thẻ vì mâu thuẫn thứ tự |
| T08 | Không dùng | Không dùng | Không dùng | Tách cả thẻ vì mâu thuẫn thứ tự |
| T09 | 8 | 8 | 16 | Nhóm đầy đủ và các nhóm theo cặp |
| T10 | 0 | 6 | 6 | Nhóm đầy đủ và các nhóm theo cặp |

T10 có ΔAB bằng 0 do 9−9=0. Thẻ này vẫn đóng góp một quan sát vào mẫu số A/B. Nếu bỏ số 0 vì cho rằng nó là ô trống, số trung bình sẽ bị thay đổi.

T07 và T08 vẫn xuất hiện trong phần mô tả số thẻ cần làm rõ. Chúng không biến mất khỏi tổng số mười thẻ, nhưng không được đưa vào mẫu số tính các độ chênh hợp lệ.

### 5.2. Kiểm tra số lượng

```text
6 thẻ đủ bộ ba, đúng thứ tự
+ 1 thẻ chỉ đủ A/B
+ 1 thẻ chỉ đủ B/C
+ 2 thẻ cần làm rõ
= 10 thẻ trong đề
```

Phép cộng trên dùng các nhóm loại trừ nhau. Trái lại, số thẻ của nhóm A/B và B/C có phần giao nên không được cộng chúng để suy ra tổng số thẻ.

## 6. Hai cách tổng hợp và hai câu hỏi khác nhau

### 6.1. Cách 1: dùng mọi cặp đủ dữ kiện theo quy tắc

Cách này trả lời: “Trong các thẻ đủ dữ kiện cho từng cặp và không có mâu thuẫn đã biết, độ chênh trung bình của cặp đó là bao nhiêu?”

Nhóm A/B gồm T01, T02, T03, T04, T05, T09, T10:

```text
nAB = 7
Tổng ΔAB = 8 + 10 + 6 + 12 + 8 + 8 + 0 = 52
Trung bình ΔAB = 52/7 ≈ 7,43 tick
```

Nhóm B/C gồm T01, T02, T03, T04, T06, T09, T10:

```text
nBC = 7
Tổng ΔBC = 5 + 7 + 9 + 4 + 7 + 8 + 6 = 46
Trung bình ΔBC = 46/7 ≈ 6,57 tick
```

Cả hai có mẫu số bằng 7, nhưng **không phải cùng bảy thẻ**: nhóm đầu có T05, nhóm sau có T06. Mẫu số bằng nhau không chứng minh tập quan sát giống nhau.

Bảng báo cáo số học tối thiểu:

| Chỉ số | Số thẻ đóng góp | Tổng độ chênh | Trung bình |
|---|---:|---:|---:|
| ΔAB theo cặp đủ | 7 | 52 tick | 52/7 ≈ 7,43 tick |
| ΔBC theo cặp đủ | 7 | 46 tick | 46/7 ≈ 6,57 tick |

Không diễn giải phép cộng 52/7 + 46/7 = 14 là trung bình ΔAC của các thẻ đủ bộ ba. Hai số hạng không được tính trên cùng một tập thẻ.

### 6.2. Cách 2: dùng cùng một nhóm đầy đủ

Chọn nhóm G = {T01, T02, T03, T04, T09, T10}. Cả ba độ chênh đều được tính trên đúng sáu thẻ này:

| Chỉ số trên nhóm G | Số thẻ | Tổng độ chênh | Trung bình |
|---|---:|---:|---:|
| ΔAB | 6 | 44 tick | 44/6 ≈ 7,33 tick |
| ΔBC | 6 | 39 tick | 39/6 = 6,50 tick |
| ΔAC | 6 | 83 tick | 83/6 ≈ 13,83 tick |

Đối chiếu trước khi làm tròn:

```text
44/6 + 39/6 = 83/6
```

Đây là đẳng thức hợp lệ vì từng thẻ trong G có ΔAB+ΔBC=ΔAC và cả ba phép tổng hợp dùng cùng G, cùng trọng số một thẻ một quan sát.

Không chọn cách 1 hay cách 2 chỉ để có một con số đẹp hơn. Hai cách trả lời hai câu hỏi khác nhau. Báo cáo cần ghi tên tập thẻ và số lượng đóng góp để người đọc biết mình đang thấy câu trả lời nào.

### 6.3. Trung vị không có tính cộng như trung bình

Ngay cả trên cùng nhóm G, không được mặc định cộng hai trung vị để có trung vị của tổng.

```text
ΔAB sắp tăng: 0, 6, 8, 8, 10, 12  → trung vị = 8
ΔBC sắp tăng: 4, 5, 6, 7, 8, 9    → trung vị = 6,5
ΔAC sắp tăng: 6, 13, 15, 16, 16, 17 → trung vị = 15,5
```

8+6,5=14,5, khác 15,5. Không có lỗi dữ kiện trong ví dụ này. Trung vị của tổng các cặp không nhất thiết bằng tổng hai trung vị, vì vị trí giữa của các dãy có thể thuộc các thẻ khác nhau.

## 7. Mẫu số và độ phủ cần xuất hiện cạnh kết quả

Chỉ nêu “trung bình A/B là 7,43” bỏ mất ba thông tin quan trọng: đơn vị quy ước là tick, bảy thẻ nào được dùng và ba thẻ còn lại được xử lý ra sao.

Có thể trình bày ngắn gọn:

> Trên bộ 10 thẻ giả lập, ΔAB tính được theo quy tắc trên 7 thẻ, tổng 52 tick và trung bình 52/7 tick. Có 1 thẻ thiếu A và 2 thẻ bị tách vì mâu thuẫn thứ tự. ΔBC cũng tính trên 7 thẻ nhưng khác tập thẻ A/B.

Các tỷ lệ mô tả bộ đề:

- Độ phủ cặp A/B: 7/10 = 70%.
- Độ phủ cặp B/C: 7/10 = 70%.
- Độ phủ bộ ba đầy đủ, đúng thứ tự: 6/10 = 60%.
- Tỷ lệ thẻ cần giảng viên làm rõ: 2/10 = 20%.

Đây chỉ là tỷ lệ số thẻ trong một bộ đề. Không coi chúng là mức đánh giá một tổ chức, một con người hoặc một hoạt động y tế. Cũng không cộng độ phủ A/B với độ phủ B/C vì các thẻ đóng góp có phần giao.

Khi đổi mẫu số, phải nói rõ. Chẳng hạn 6/8 mô tả số thẻ đầy đủ trong tám thẻ không có mâu thuẫn đã biết; nó không thay thế được 6/10 khi câu hỏi nói về toàn bộ mười thẻ được phát.

## 8. Cách lập bảng tính tay có thể đối chiếu lại

Không cần xem nội dung thẻ, dùng phần mềm hay kết nối một hệ thống. Với giấy và bút, người học làm theo thứ tự:

1. Chép đúng mã thẻ và ba ô A/B/C được cung cấp; giữ dấu thiếu.
2. Kiểm tra mã thẻ có bị lặp không và mỗi nhãn có một giá trị đã xác nhận hay chưa.
3. Kiểm tra thứ tự giữa các nhãn đã có số; tách cả thẻ nếu có mâu thuẫn.
4. Với thẻ không bị tách, tính từng cặp đủ dữ kiện bằng phép trừ.
5. Ghi rõ thẻ thuộc nhóm A/B, nhóm B/C và có thuộc nhóm đầy đủ G hay không.
6. Cộng riêng từng nhóm; ghi cả tổng và số thẻ đóng góp.
7. Chia để lấy trung bình; giữ phân số hoặc đủ chữ số trước khi trình bày làm tròn.
8. Đối chiếu đẳng thức trên từng thẻ đầy đủ và trên tổng của nhóm G.
9. Kiểm tra các nhóm loại trừ nhau có cộng lại bằng tổng số thẻ ban đầu không.

Không lấy “tổng B của bảy thẻ bất kỳ trừ tổng A của bảy thẻ bất kỳ” để thay cho tổng ΔAB. Dù số lượng bằng nhau, thành phần thẻ phải khớp theo mã. Trừ hai tổng chỉ cho cùng kết quả khi chúng lấy từ đúng cùng tập thẻ đủ cặp.

## 9. Sản phẩm mẫu: phiếu số học P-ABC hoàn chỉnh

Giảng viên yêu cầu lập một phiếu từ đúng mười thẻ T01–T10 ở mục 5, không mở nội dung thẻ và không bổ sung dữ kiện. Phiếu phải cho phép người khác tính lại bằng giấy bút, phân biệt hai nhóm theo cặp với nhóm đầy đủ và nêu được các thẻ chưa dùng. Các mục 5–8 là phần tính chi tiết; sản phẩm bàn giao ngắn gọn như sau:

```text
PHIẾU P-ABC — chỉ áp dụng bộ thẻ kín giả lập T01–T10
Đơn vị: tick số học quy ước; mỗi thẻ có trọng số 1.
Quy tắc: không điền ô thiếu; tách cả thẻ có mâu thuẫn thứ tự.
Nhóm AB = {T01, T02, T03, T04, T05, T09, T10}.
  n = 7; tổng ΔAB = 52; trung bình = 52/7 ≈ 7,43 tick.
Nhóm BC = {T01, T02, T03, T04, T06, T09, T10}.
  n = 7; tổng ΔBC = 46; trung bình = 46/7 ≈ 6,57 tick.
Nhóm G = {T01, T02, T03, T04, T09, T10}; n = 6.
  Tổng (ΔAB, ΔBC, ΔAC) = (44, 39, 83) tick.
  Trung bình = (44/6, 39/6, 83/6) tick.
  Đối chiếu chính xác: 44 + 39 = 83; 44/6 + 39/6 = 83/6.
Thiếu cặp AB: T06. Thiếu cặp BC: T05.
Cần giảng viên làm rõ, không dùng trong tổng hợp: T07, T08.
Đếm nhóm loại trừ nhau: 6 đầy đủ + 1 chỉ AB + 1 chỉ BC + 2 cần làm rõ = 10.
Giới hạn: không gọi 52/7 + 46/7 là trung bình ΔAC trên G.
```

**Bốn điểm phân tích thiết kế:**

1. **Ghi cả mã thẻ và mẫu số:** hai dòng có n=7 nhưng khác T05/T06. Mã thẻ làm rõ thành phần nhóm mà một con số đếm không thể hiện được.
2. **Giữ các nhóm loại trừ nhau để đối chiếu tổng:** phép cộng 6+1+1+2 kiểm tra đủ mười thẻ; không thay bằng 7+7 vì sẽ đếm lại sáu thẻ chung.
3. **Tách cả thẻ mâu thuẫn:** T07/T08 không đóng góp riêng cặp thuận tiện nào. Đây là quy tắc bài tập đã công bố, không phải quy luật toán học buộc mọi bài khác phải dùng.
4. **Giữ phân số và một nhóm G chung:** bảo toàn đẳng thức trước khi làm tròn. Kết quả trình bày hai chữ số thập phân không thay cho phân số trong phép đối chiếu.

**Điều kiện chấp nhận của phiếu:**

| Dữ kiện đã cho | Khi lập phiếu | Kết quả phải có |
|---|---|---|
| T10 có A=B=9, C=15 | Tính cặp A/B | Ghi ΔAB=0 và vẫn tính T10 vào nAB |
| T05 có A=12, B=20, thiếu C | Xét tư cách thành viên | Có trong AB, không có trong BC hoặc G; không điền C=0 |
| T07 có A=17, B=13, C=30 | Xét thứ tự | Ghi cần làm rõ và không lấy cả hiệu C−B vào BC |
| Nhóm G đã xác định sáu mã | Đối chiếu tổng | Thu được 44+39=83 và dùng cùng n=6 |
| AB và BC cùng n=7 nhưng khác mã | Viết kết luận | Không khẳng định tổng hai trung bình là trung bình ΔAC trên G |

**Nhánh biên:** Nếu một bộ thẻ độc lập khác không có thẻ nào đủ cặp B/C, ghi nBC=0 và “không tính được trung bình B/C”. Không thực hiện phép chia cho 0 và không thay kết quả chưa xác định bằng 0 tick. Nếu có hai số B chưa thống nhất trên cùng mã thẻ, giữ thẻ ở nhóm cần làm rõ cho đến khi giảng viên xác nhận một bộ dữ kiện; không dùng việc ΔAB+ΔBC=ΔAC để tự chọn B.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai trong bài này | Cách sửa |
|---|---|---|
| Điền 0 vào ô C bị thiếu | Tạo thêm dữ kiện không được cung cấp | Giữ ô thiếu; không tính ΔBC của thẻ đó |
| Bỏ ΔAB=0 khỏi trung bình | Nhầm kết quả hợp lệ với ô thiếu | Giữ số 0 và tính thẻ vào mẫu số |
| Lấy trị tuyệt đối của hiệu âm | Che mâu thuẫn thứ tự của bộ số | Tách thẻ, chờ giảng viên xác nhận |
| Chỉ giữ cặp thuận tiện của thẻ mâu thuẫn | Trái quy tắc loại cả thẻ đã công bố | Áp dụng cùng quy tắc cho mọi thẻ |
| Cộng trung bình hai nhóm khác nhau | Không có đẳng thức theo từng thẻ trên một nhóm chung | Dùng cùng G nếu muốn đối chiếu cộng |
| Cộng hai trung vị | Trung vị không có tính cộng này | Tính ΔAC theo từng thẻ rồi lấy trung vị riêng |
| Cộng nAB+nBC thành tổng số thẻ | Đếm lại các thẻ thuộc cả hai nhóm | Đếm mã thẻ phân biệt hoặc dùng nhóm loại trừ nhau |
| Làm tròn từng dòng trước khi cộng | Có thể tạo sai lệch làm tròn tích lũy | Tính bằng giá trị gốc; làm tròn ở phần trình bày |
| Gán ý nghĩa thực tế cho một hiệu lớn | Tick không có nghĩa ngoài bộ đề | Chỉ mô tả phép tính, không suy diễn quy trình |

## Bài thực hành

Các bài A–E độc lập với nhau và độc lập với bộ T01–T10. Giữ nguyên đơn vị tick quy ước, không cộng dồn các bộ thẻ giữa các bài. Thứ tự đi từ tính trực tiếp đến xử lý dữ kiện thiếu, phân biệt tập thẻ và lập một phiếu tổng hợp.

### Bài A: hai thẻ đủ dữ kiện

Giảng viên phát thêm hai thẻ độc lập:

| Thẻ | A | B | C |
|---|---:|---:|---:|
| X1 | 4 | 13 | 19 |
| X2 | 7 | 7 | 12 |

Hãy tính ba độ chênh của mỗi thẻ, rồi tính trung bình ΔAB, ΔBC và ΔAC trên cùng hai thẻ. Nêu cách xử lý kết quả 0 nếu có.

### Bài B: thiếu nhãn ở giữa

Thẻ X3 có A=5, C=17 nhưng không có B. Có thể tính được những phép trừ nào từ dữ kiện đã cho? Có suy ra được riêng ΔAB và ΔBC không? Không tự thêm giả định về B.

### Bài C: hai nhóm có cùng số thẻ

Nhóm A/B gồm X4, X5, X6. Nhóm B/C gồm X4, X5, X7. Hai nhóm đều có ba thẻ. Chỉ dựa trên thông tin này, có thể cộng hai số trung bình và gọi kết quả là trung bình ΔAC của một nhóm đầy đủ không? Giải thích bằng thành phần tập thẻ, không dùng ý nghĩa thực tế cho các nhãn.

### Bài D: giá trị chưa thống nhất

Trên cùng mã thẻ X8, A=4, C=18; có hai ghi nhận B=10 và B=12, chưa có xác nhận của giảng viên. Hãy nêu vì sao không được tự chọn một B để đưa X8 vào bảng trung bình.

### Bài E: lập một phiếu có nhánh mâu thuẫn

Một bộ bốn thẻ kín độc lập có dữ kiện sau:

| Thẻ | A | B | C |
|---|---:|---:|---:|
| Y1 | 2 | 6 | 9 |
| Y2 | 4 | 4 | 10 |
| Y3 | 3 | 8 | — |
| Y4 | 9 | 7 | 13 |

Hãy lập phiếu gồm: kết quả từng thẻ; thành viên, số thẻ, tổng và trung bình của nhóm AB, nhóm BC, nhóm đầy đủ G; phép đối chiếu trên G; cách đối chiếu đủ bốn thẻ bằng nhóm loại trừ nhau. Nêu một điều kiện chấp nhận cho Y2 và một điều kiện cho Y4. Không biến dấu `—` thành số và không chỉ giữ cặp B/C thuận tiện của Y4.

## Câu hỏi tự kiểm tra

1. Một bộ ba thỏa A≤B≤C có bắt buộc hai độ chênh kề nhau đều lớn hơn 0 không? Vì sao?
2. Đẳng thức ΔAB+ΔBC=ΔAC trên một thẻ có đủ để chứng minh bộ ba đúng thứ tự không?
3. Nếu cộng cùng một số vào cả A, B và C của một thẻ, ba độ chênh thay đổi thế nào?
4. Vì sao trung vị ΔAB và trung vị ΔBC trên cùng G vẫn không nhất thiết cộng thành trung vị ΔAC?
5. Hai trung bình theo cặp có thể tình cờ cộng đúng bằng trung bình ΔAC trên G hay không, và nếu có thì điều đó chứng minh được gì về thành viên các nhóm?
6. Khi một nhóm không có thẻ đủ cặp nào, ghi trung bình bằng 0 khác gì với ghi “không tính được”?

## Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành A–E</summary>

**Bài A.** X1 có ΔAB=9, ΔBC=6, ΔAC=15. X2 có ΔAB=0, ΔBC=5, ΔAC=5. Trên cùng hai thẻ, trung bình lần lượt là 9/2=4,5 tick; 11/2=5,5 tick; 20/2=10 tick. Có 4,5+5,5=10. Giá trị 0 của X2 hợp lệ và X2 vẫn được tính vào mẫu số.

**Bài B.** Tính được C−A=12 tick. Chưa tính được riêng ΔAB hoặc ΔBC. Có nhiều giá trị B thỏa 5≤B≤17 và mỗi giá trị có thể cho một cách phân rã khác nhau. Biết tổng không xác định duy nhất hai phần.

**Bài C.** Không. Hai nhóm khác thành phần: X6 chỉ thuộc nhóm A/B và X7 chỉ thuộc nhóm B/C. Cùng số lượng ba không đủ để áp dụng đẳng thức cộng trung bình theo từng thẻ. Cần lập một nhóm chung đủ bộ ba rồi tính cả ba chỉ số trên đúng nhóm đó.

**Bài D.** Nếu chọn B=10 thì hai độ chênh kề nhau là 6 và 8; nếu chọn B=12 thì là 8 và 6. Cả hai phương án đều có ΔAC=14 nhưng kết quả từng cặp khác nhau. Đẳng thức cộng đúng không xác định được B nào là dữ kiện chính thức. Giữ X8 ngoài bảng tổng hợp cho đến khi dữ kiện được giảng viên xác nhận.

**Bài E.** Y1 có (ΔAB, ΔBC, ΔAC)=(4,3,7); Y2 có (0,6,6); Y3 chỉ có ΔAB=5; Y4 bị tách cả thẻ do A>B. Không dùng ΔBC=6 của Y4 trong tổng hợp vì trái quy tắc đã công bố.

| Nhóm | Thành viên | n | Tổng độ chênh | Trung bình |
|---|---|---:|---:|---:|
| AB theo cặp đủ | Y1, Y2, Y3 | 3 | 9 tick | 3 tick |
| BC theo cặp đủ | Y1, Y2 | 2 | 9 tick | 4,5 tick |
| ΔAB trên G | Y1, Y2 | 2 | 4 tick | 2 tick |
| ΔBC trên G | Y1, Y2 | 2 | 9 tick | 4,5 tick |
| ΔAC trên G | Y1, Y2 | 2 | 13 tick | 6,5 tick |

Trên G, 4+9=13 và 2+4,5=6,5. Theo hai nhóm cặp riêng, 3+4,5=7,5 không bằng 6,5; đây là khác tập thẻ, không phải lỗi phép trừ. Đối chiếu số lượng: 2 thẻ đầy đủ + 1 thẻ chỉ AB + 0 thẻ chỉ BC + 1 thẻ cần làm rõ = 4. Điều kiện chấp nhận: với Y2, khi tính trung bình AB phải giữ giá trị 0 và tăng mẫu số một thẻ; với Y4, khi phát hiện A>B phải không đưa bất kỳ độ chênh nào của Y4 vào các nhóm tổng hợp.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Không. Dấu bằng được chấp nhận nên A=B cho ΔAB=0 hoặc B=C cho ΔBC=0. Các giá trị 0 này là kết quả số học có dữ kiện đầy đủ.
2. Không. Đẳng thức triệt tiêu B đúng với mọi ba số đã xác định, kể cả bộ có hiệu âm. Phải xét thứ tự riêng trước khi áp dụng quy tắc đưa thẻ vào tổng hợp.
3. Không thay đổi: với số k, (B+k)−(A+k)=B−A; hai hiệu còn lại tương tự. Điều này không cho phép lấy B của thẻ khác, vì các thẻ có gốc tham chiếu riêng.
4. Trung vị chọn theo vị trí giữa sau khi sắp xếp từng dãy, không theo một phép cộng từng thẻ chung. Các vị trí giữa có thể ứng với những thẻ khác nhau; bộ G đã minh họa 8+6,5 khác 15,5.
5. Có thể tình cờ bằng nhau về số. Sự bằng nhau đó không chứng minh hai nhóm chứa cùng mã thẻ; phải đối chiếu thành viên và trọng số trước khi viện dẫn đẳng thức cộng trung bình theo thẻ.
6. 0 khẳng định đã tính được một giá trị số, còn n=0 làm phép chia tổng/n chưa xác định. Ghi “không tính được” kèm n=0 giúp không nhầm nhóm rỗng với nhóm có đủ cặp và các hiệu bằng 0.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi dữ kiện chỉ là số trên thẻ văn phòng phẩm giả lập, kín nội dung; không mở hoặc suy ra nội dung thẻ.
- [ ] Giữ A/B/C là nhãn toán học và tick là đơn vị quy ước, không ánh xạ ra thời gian hoặc hoạt động thực tế.
- [ ] Kiểm tra mỗi mã thẻ và mỗi nhãn có một dữ kiện đã xác nhận; tách trường hợp trùng mã hoặc xung đột giá trị để làm rõ.
- [ ] Giữ dấu thiếu khác 0; thẻ có hiệu bằng 0 vẫn được tính vào mẫu số nếu đủ điều kiện.
- [ ] Xét thứ tự trên mọi cặp nhãn đã có số, kể cả A/C khi B thiếu; tách cả thẻ có mâu thuẫn.
- [ ] Tính hiệu từ hai số trên cùng mã thẻ, không ghép chéo số giữa các thẻ.
- [ ] Ghi rõ thành viên, số thẻ, tổng và trung bình của từng nhóm theo cặp và của G.
- [ ] Đối chiếu các nhóm loại trừ nhau cộng đủ tổng số thẻ; không cộng nAB+nBC để suy ra tổng.
- [ ] Chỉ dùng đẳng thức cộng trung bình theo thẻ trên cùng tập đầy đủ, cùng trọng số; không áp dụng tính cộng đó cho trung vị.
- [ ] Giữ phân số khi đối chiếu rồi mới làm tròn phần trình bày; với n=0 ghi không tính được, không chia cho 0.
- [ ] Kiểm tra mọi bài thực hành và câu hỏi có đáp án khớp mã, khớp số và được ẩn trong khối mở rộng.

## Tổng kết

Hai độ chênh A/B và B/C là hai phép trừ riêng, luôn cần ghép đúng số trên cùng một thẻ. Báo cáo số học đáng tin cậy không chỉ có kết quả mà còn có quy tắc xét dữ kiện, tập thẻ sử dụng và mẫu số. Chỉ cộng các trung bình theo đẳng thức khi cả hai được tính trên cùng nhóm đầy đủ, với cùng trọng số. Không mở rộng kết quả tick của những thẻ kín giả lập thành nhận định về khoảng thời gian hay hoạt động thực tế.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để tra cứu phép toán và khái niệm số học, không yêu cầu cài đặt hoặc chạy R. Nhãn A/B/C, đơn vị tick và quy tắc tách cả thẻ là quy ước riêng của đề; các nguồn không gán ý nghĩa ngoài bài tập cho chúng.

1. [R Core Team — Arithmetic Operators](https://stat.ethz.ch/R-manual/R-devel/library/base/html/Arithmetic.html): Tra cứu phép cộng, trừ và chia trên dữ liệu số; dùng cho việc đối chiếu ý nghĩa của các phép tính trong bài.
2. [R Core Team — Arithmetic Mean](https://stat.ethz.ch/R-manual/R-devel/library/base/html/mean.html): Tra cứu trung bình số học và lựa chọn xử lý giá trị thiếu trước khi tính; việc chọn đúng thành viên tập thẻ vẫn phải được công bố riêng.
3. [R Core Team — Median Value](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/median.html): Tra cứu trung vị mẫu và cách xử lý dãy có giá trị thiếu; phân biệt với trung bình số học.
4. [R Core Team — Not Available / Missing Values](https://stat.ethz.ch/R-manual/R-devel/library/base/html/NA.html): Tra cứu ký hiệu dữ liệu thiếu và phép nhận diện giá trị thiếu, để không thay ô chưa được cung cấp bằng số 0.
