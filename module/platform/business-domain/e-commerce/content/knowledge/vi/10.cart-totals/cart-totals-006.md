# Phân bổ phần lẻ để tổng tiền các dòng khớp tổng giỏ

> **Trọng tâm:** Phân bổ phần lẻ của từng thành phần tiền xuống đúng dòng và phần lượng, để các tổng khớp mà quyền lợi không bị dịch chuyển. **Nguyên tắc cốt lõi:** Chọn tổng nguồn có thẩm quyền, tập nhận hợp lệ và khóa đồng hạng ổn định; sau khi nhận đơn phải dùng phân bổ lịch sử cho từng lần hoàn, không chia lại theo giỏ hiện tại.

## Mục tiêu học tập

- Xác định tổng nguồn, đồng tiền, tập nhận, cơ sở và giới hạn của từng khoản cần phân bổ.
- Tính phần nguyên, thứ tự phần dư và kết quả cuối ở cấp dòng rồi xuống suất lượng.
- Kiểm chứng bảo toàn từng thành phần, tính ổn định khi đổi thứ tự và cách xử lý cơ sở bằng không hoặc vượt giới hạn.
- Thiết kế bằng chứng nối phân bổ với điểm nhận đơn, tranh tồn và yêu cầu gửi lại.
- Đối chiếu hoàn từng phần, quyền tiền đang dành và hoàn lũy kế với thực trả lịch sử.

## 1. Phần lẻ là một quyết định về tiền của từng phần đơn

Một mã giảm 100.001đ áp dụng cho giỏ gồm 600.000đ áo và 400.000đ túi. Phân bổ theo tỷ trọng cho kết quả 60.000,6đ và 40.000,4đ. Không thể ghi nhận hai phần tiền đó như các khoản được thu hoặc hoàn bằng đồng nguyên. Nếu cả hai bị làm tròn xuống, tổng giảm ở dòng chỉ còn 100.000đ, lệch một đồng với ưu đãi đã xác nhận. Nếu làm tròn lên cả hai, cửa hàng lại giảm 100.002đ. Câu hỏi nghiệp vụ là: **một đồng còn lại thuộc dòng nào, theo quy tắc nào, và khi khách trả một chiếc thì quyền hoàn của chiếc đó là bao nhiêu?**

Bài này tập trung vào việc chia một tổng tiền đã được quyết định hợp lệ xuống các dòng hoặc phần số lượng, đồng thời bảo toàn tổng. Không học lại kỹ thuật thu thập yêu cầu BA chung và không chọn thay chính sách giá, điều kiện mã giảm hay phương pháp tính thuế của cửa hàng. Những chính sách đó là đầu vào phải được chốt trước khi chọn nơi nhận phần lẻ.

Sau bài học, người phân tích cần bàn giao được:

- Tổng nào là nguồn có thẩm quyền, ở đồng tiền và độ chính xác nào.
- Những dòng nào được góp cơ sở chia và những dòng nào được nhận phân bổ.
- Cách tính phần nguyên, xếp phần dư, xử lý đồng hạng và giới hạn tiền.
- Kết quả theo từng dòng, từng phần lượng và bằng chứng tổng đối chiếu.
- Cách giữ kết quả khi giỏ thay đổi, đặt hàng đồng thời, yêu cầu gửi lại hoặc trả từng phần sau mua.

**Quy ước của bài:** Các khoản VND trong ví dụ được ghi nhận bằng số nguyên đồng. Đây là chính sách tính tiền giả định của tình huống, không phải tuyên bố rằng mọi đồng tiền, phương thức thu hoặc chứng từ đều có cùng quy tắc. Thuế suất, điều kiện mã, phí và quyền hoàn được nêu riêng ở từng ca độc lập. Không cộng số liệu giữa các ca.

## 2. Chọn đúng tổng nguồn trước khi chia phần dư

### 2.1. Không phải tổng nào trên màn hình cũng là tổng nguồn

Phân bổ không có nhiệm vụ làm cho một tổng sai trở nên hợp lệ. Nếu chương trình chỉ cho giảm trên hàng của nhà bán S1, không thể tính giảm trên cả giỏ rồi chia xuống S1 để che sai phạm vi. Nếu một giỏ có hai loại tiền, không thể cộng các con số chưa quy đổi để tìm phần dư chung.

Một tổng nguồn có thể được xác định theo hai hướng:

| Hướng xác định | Ví dụ | Cách hiểu khi phân bổ |
|---|---|---|
| Từ cấp giỏ xuống dòng | Mã giảm cố định 100.001đ cho tập hàng đủ điều kiện | 100.001đ là tổng phải được chia đủ xuống đúng tập nhận |
| Từ nhóm tính thuế xuống dòng | Thuế giả định tính và làm tròn ở tổng một nhóm cùng căn cứ | Tổng thuế của nhóm là nguồn; từng dòng nhận phần nguyên và phần dư theo hợp đồng |
| Từ dòng xuống phần lượng | Dòng hai áo có thực trả tiền hàng 539.999đ | Hai phần lượng cộng lại đúng 539.999đ; không nhân hai lần một đơn giá hiển thị đã làm tròn |
| Từ các dòng lên giỏ | Tổng được định nghĩa là tổng những dòng đã làm tròn độc lập | Cộng đúng các dòng; không tạo một tổng giỏ mới theo công thức khác rồi ép phân bổ cho bằng |

Chọn một hướng cho từng thành phần tiền. Có thể giảm cấp giỏ đi từ trên xuống trong khi tiền hàng nền được tính ở dòng. Điều quan trọng là không để hai nguồn có thẩm quyền cạnh tranh cho **cùng một thành phần**.

### 2.2. Tách thành phần để còn giải thích và hoàn tiền

Giả sử tổng phải trả 930.000đ gồm 899.999đ tiền hàng sau giảm và 30.001đ phí giao. Nếu chỉ phân bổ 930.000đ theo một tỷ trọng duy nhất, ta có thể có tổng dòng đúng nhưng không còn biết một dòng chứa bao nhiêu tiền hàng, bao nhiêu phí. Khi chỉ tiền hàng được hoàn, tổng gộp không đủ làm căn cứ.

Nên lưu các thành phần có ý nghĩa khác nhau riêng biệt:

| Thành phần | Tổng nguồn và tập chia phải nói rõ | Vì sao không gộp tùy tiện |
|---|---|---|
| Giảm giá tiền hàng cấp giỏ | Giá trị giảm đã chấp thuận, phạm vi mã, cơ sở trước hoặc sau giảm dòng | Dòng ngoài chương trình không được nhận lợi ích |
| Thuế | Nhóm cùng quy tắc thuế, cơ sở và cấp làm tròn | Không chuyển phần dư giữa nhóm khác nghĩa vụ hoặc khác thuế suất |
| Phí giao | Nhóm giao, chính sách chia theo lượng/giá trị/trọng lượng | Quyền hoàn phí khác quyền hoàn hàng |
| Giảm phí giao | Khoản phí thực sự đủ quyền nhận giảm | Không biến giảm phí thành giảm giá tiền hàng |
| Khoản điều chỉnh riêng | Căn cứ được phê duyệt, người chịu khoản và loại chứng từ | Không dùng “điều chỉnh làm tròn” để che lỗi tính giá hoặc thiếu tiền |

Các số ở dòng vừa là dữ liệu để hiển thị vừa là cơ sở vận hành. Chúng phải có tên thành phần và dấu rõ ràng, không chỉ một trường “chênh lệch”.

## 3. Xác định tập nhận, cơ sở chia và đơn vị lượng

### 3.1. Dòng giỏ không chỉ được nhận diện bằng tên sản phẩm

Một sản phẩm có thể có nhiều biến thể, nhà bán, quy cách đóng gói và giá áp dụng. Hai dòng cùng tên nhưng khác chào bán có thể có quyền mã giảm khác nhau. Trước khi chia, chốt danh tính của mỗi phần nhận:

- Mã dòng ổn định trong phiên bản giỏ đang tính.
- Biến thể, chào bán, nhà bán và đơn vị bán.
- Số lượng được chọn mua, không bao gồm hàng chỉ lưu để xem sau.
- Tiền và quyền lợi đã qua bước tính trước, cùng phiên bản chính sách.
- Phạm vi nhóm giao hoặc nhóm thuế nếu đang chia thành phần tương ứng.

**Đồng hạng theo mã dòng** chỉ có nghĩa khi mã đó ổn định. Số thứ tự hiển thị hoặc vị trí trong mảng không phải danh tính: kéo dòng lên đầu màn hình không được làm đổi tiền hoàn của đơn cũ.

### 3.2. Tập xét điều kiện và tập được chia có thể khác nhau

Một chương trình có thể xét ngưỡng trên tổng giỏ nhưng chỉ giảm cho một ngành hàng. Đó là hai tập khác nhau. Ví dụ, một túi được phép góp vào ngưỡng 900.000đ nhưng không được nhận giảm của mã dành riêng cho áo. Phân bổ chỉ chạy trên tập áo đủ quyền, dù túi đã giúp giỏ đạt ngưỡng.

Tình huống ngược lại cũng cần quy tắc: hàng tặng có giá bằng không không tự được nhận một phần mã cố định; hàng đã được giảm trực tiếp tới không còn tiền hàng cũng không thể tiếp tục nhận giảm khiến dòng âm. Không suy tập nhận từ việc dòng có xuất hiện trong giỏ.

### 3.3. Cơ sở chia phải là một con số có nghĩa

Với giảm cấp giỏ theo giá trị, cửa hàng có thể chọn tiền hàng sau giảm từng dòng, trước thuế và phí. Với phí giao, có thể chọn trọng lượng hoặc số kiện. Không có một cơ sở đúng cho mọi loại tiền.

Cần đặc tả:

1. Tên và công thức cơ sở của từng phần nhận.
2. Cấp tính, đơn vị và mức chính xác dùng để so tỷ trọng.
3. Những khoản bị loại khỏi cơ sở.
4. Quy tắc cho phần nhận có cơ sở bằng không.
5. Giới hạn tối đa một phần được nhận.

Không làm tròn tỷ trọng thành 33,33% trước rồi nhân tổng, vì việc cắt tỷ lệ sớm tạo sai số khác với chia từ số gốc. Có thể hiển thị phần trăm rút gọn, nhưng quyết định tiền phải giữ căn cứ đủ chính xác.

### 3.4. Số lượng là chiếc, lốc hay phần số đo?

Nếu dòng ghi hai lốc, mỗi lốc sáu chai, quyền trả có thể theo lốc nguyên. Không tự chia tiền thành mười hai suất hoàn theo chai nếu cửa hàng không cho tách. Với hàng cân đo, đơn vị phân bổ nhỏ nhất phải gắn với đơn vị lượng được phép bán/trả, không giả định luôn tồn tại “chiếc thứ nhất”.

Bài mẫu dùng hàng đếm nguyên chiếc. Khi chia dòng hai chiếc, hai suất tiền ổn định là cách bảo toàn tiền, không nhất thiết là hai số serial vật lý. Chính sách nối lượng trả vào suất nào cần được ghi rõ và thực thi nhất quán.

## 4. Quy tắc phần dư lớn nhất cho các khoản không âm

### 4.1. Hợp đồng toán học tối thiểu

Gọi:

- `T`: tổng nguồn cần chia, đã là số nguyên theo đơn vị tiền ghi nhận.
- `w_i`: cơ sở chia không âm của phần nhận `i`.
- `W`: tổng cơ sở của tập nhận đủ điều kiện.
- `x_i`: số phân bổ lý tưởng, có thể có phần lẻ.
- `a_i`: số tiền nguyên cuối cùng ghi vào phần nhận `i`.

Với `W > 0`, số lý tưởng là:

```text
x_i = T × w_i / W
b_i = floor(x_i)
r_i = x_i - b_i
R   = T - tổng(b_i)
```

`b_i` là phần nguyên ban đầu. `R` là số đơn vị tiền còn phải cấp. Xếp theo `r_i` giảm dần, rồi dùng khóa đồng hạng ổn định. Cấp thêm một đơn vị cho `R` phần đầu. Sau cùng:

```text
a_i = b_i + phần thêm của i
Tổng(a_i) = T
```

Trong phép chia tỷ trọng không có giới hạn đang ràng buộc, `R` là số nguyên từ 0 tới nhỏ hơn số phần nhận. Mỗi phần nhận thêm tối đa một đơn vị trong vòng này. Không cần “cộng một đồng vào dòng cuối” bất kể dư nhỏ hay lớn.

Khi các cơ sở được biểu diễn dưới dạng số nguyên cùng đơn vị, có thể so phần dư bằng số dư của `T × w_i` khi chia `W`, tránh dựa vào phần trăm hiển thị. Đặc tả nghiệp vụ không cần chọn thư viện số học, nhưng phải yêu cầu kết quả tái hiện đúng và không để sai số biểu diễn làm đổi thứ tự.

### 4.2. Ví dụ độc lập: ba cơ sở gần nhau

Tổng giảm 10đ, ba dòng có cơ sở lần lượt 50đ, 30đ và 20đ. Cả ba đủ điều kiện, không có giới hạn khác:

| Dòng | Cơ sở | Số lý tưởng | Phần nguyên | Phần dư | Cấp thêm | Kết quả |
|---|---:|---:|---:|---:|---:|---:|
| L01 | 50 | 5 | 5 | 0 | 0 | 5 |
| L02 | 30 | 3 | 3 | 0 | 0 | 3 |
| L03 | 20 | 2 | 2 | 0 | 0 | 2 |
| Tổng | 100 | 10 | 10 | — | 0 | 10 |

Không có phần dư thì không điều chỉnh. Thay tổng giảm thành 11đ, giữ nguyên ba cơ sở:

| Dòng | Số lý tưởng | Phần nguyên | Phần dư | Cấp thêm | Kết quả |
|---|---:|---:|---:|---:|---:|
| L01 | 5,5 | 5 | 0,5 | 1 | 6 |
| L02 | 3,3 | 3 | 0,3 | 0 | 3 |
| L03 | 2,2 | 2 | 0,2 | 0 | 2 |
| Tổng | 11 | 10 | — | 1 | 11 |

Đây là hai ca độc lập. Không lấy phân bổ của ca 10đ rồi cộng thêm một đồng cho bất kỳ dòng nào theo thao tác người dùng.

### 4.3. Đồng hạng phải có một câu trả lời

Tổng giảm 1đ cho ba dòng có cơ sở bằng nhau, mã ổn định `L01`, `L02`, `L03`. Chính sách chọn mã tăng dần khi phần dư bằng nhau. Kết quả là `1, 0, 0`.

- Đổi thứ tự hiển thị thành L03, L01, L02 vẫn cho L01 nhận 1đ.
- Yêu cầu tính lại cùng phiên bản và cùng dữ kiện vẫn cho kết quả ấy.
- Một giỏ **mới** có thể có mã dòng khác. Đó không phải lý do được viết lại phân bổ của đơn đã nhận.
- Không dùng ngẫu nhiên, thời điểm phản hồi nhanh hơn hoặc số lần gọi để chọn người nhận đồng lẻ.

Khóa đồng hạng là một phần chính sách tính tiền. Nếu muốn ưu tiên theo tiêu chí khác, phải công bố trong hợp đồng và bảo đảm tiêu chí đó ổn định, không vi phạm phạm vi ưu đãi.

## 5. Giới hạn, cơ sở bằng không và số âm

### 5.1. Bảo toàn tổng không cho phép tiền dòng âm

Giảm giá phân bổ không được vượt tiền hàng đủ quyền giảm của dòng. Nếu `T` lớn hơn tổng khả năng nhận của tập đủ điều kiện, không có phép chia hợp lệ. Phải quay về quy tắc của chương trình để từ chối, giới hạn tổng hoặc đưa vào xử lý theo chính sách đã chọn; không tự thêm dòng ngoài phạm vi.

Ví dụ độc lập: ba dòng mỗi dòng còn 1đ có thể giảm, tổng giảm yêu cầu là 4đ. Tổng khả năng nhận chỉ 3đ. Không chia thành `2,1,1`, không coi một dòng âm là chấp nhận được và không dùng phí giao để hấp thụ đồng thừa.

Nếu tổng đã được chính sách giới hạn về 3đ thì đó là **một quyết định tổng nguồn mới** có bằng chứng. Sau đó mới phân bổ 3đ, mỗi dòng 1đ.

### 5.2. Nếu cơ sở chia khác với khả năng nhận

Giảm cấp giỏ theo tiền hàng thường có cơ sở và giới hạn tương thích. Nhưng một loại tiền khác có thể dùng trọng lượng hoặc có hạn mức riêng. Khi một phần chạm giới hạn, không tiếp tục cấp phần dư cho nó.

Hợp đồng phải chọn một trong hai cách:

- Dữ liệu đầu vào bảo đảm không chạm giới hạn trong phép chia, nếu không thì báo không thể tính theo hợp đồng.
- Có quy tắc tái phân bổ phần chưa chia cho tập còn khả năng nhận, dùng cùng cơ sở và khóa đồng hạng đã chọn, lặp tới khi chia đủ hoặc xác định không có lời giải.

Nếu dùng cách hai, cần lưu từng bước đóng giới hạn và số còn lại. Không mô tả mơ hồ “đẩy phần chênh sang dòng khác” vì người thực hiện sẽ không biết dòng nào được nhận, có còn quyền nhận hay không và khi nào phải dừng.

### 5.3. Không chia cho tổng cơ sở bằng không

Nếu tất cả `w_i` bằng không, tỷ lệ chưa được xác định. Chỉ vì các dòng có mặt không có nghĩa được chia đều. Quy tắc chia đều theo lượng có thể là một chính sách riêng, nhưng phải được chốt trước, không phải cách chữa lỗi âm thầm.

- Nếu `T = 0`, ghi kết quả phân bổ bằng không và lý do phù hợp; không cần sinh phần dư.
- Nếu `T > 0` nhưng không có tập nhận hợp lệ hoặc tổng cơ sở bằng không, dừng tính thành phần đó theo trạng thái có nghĩa.
- Nếu nguồn tính bị lỗi, hiển thị chưa xác định hoặc lỗi cần xử lý, không đổi thành khoản giảm bằng không rồi thu tiền như bình thường.

### 5.4. Không áp dụng máy móc công thức cho hoàn tiền âm

Thu và hoàn có thể được trình bày dấu ngược nhau trong báo cáo. Điều đó không cho phép dùng hàm lấy phần nguyên cho số âm như trường hợp không âm. Với hoàn giao dịch cũ, ưu tiên lấy **quyền tiền lịch sử còn lại** của lượng được trả. Không chạy lại phép chia ưu đãi hiện tại trên những số mang dấu âm.

Nếu nghiệp vụ thật sự tạo một khoản điều chỉnh âm mới cần phân bổ, phải định nghĩa riêng về trị tuyệt đối, dấu, giới hạn và căn cứ chứng từ. Bài mẫu dưới đây chỉ phân bổ các tổng không âm, sau đó ghi nhận chiều hoàn riêng.

## 6. Phân bổ theo thành phần và đi xuống phần số lượng

### 6.1. Thứ tự chia có thể đổi quyền lợi từng chiếc

Có hai thiết kế thường gặp:

1. Chia tổng giảm xuống dòng, rồi chia phần của mỗi dòng xuống các suất lượng.
2. Chia thẳng tổng giảm xuống mọi suất lượng đủ điều kiện trong giỏ.

Hai cách có thể cho cùng tổng giỏ nhưng khác dòng nhận một đồng lẻ khi có nhiều phần dư đồng hạng. Không gọi chúng là tương đương chỉ vì báo cáo tổng bằng nhau. Chọn một thiết kế, đưa vào bộ dữ liệu đối chứng và giữ phiên bản.

Tình huống chính của bài chọn cách một: **giỏ → dòng → suất lượng**. Mã dòng xử lý đồng hạng ở cấp giỏ; mã suất xử lý đồng hạng bên trong dòng.

### 6.2. Làm rõ tiền nào được chia cho lượng

Một dòng có thể cần chia riêng tiền hàng, giảm phân bổ và thuế. Không nên chia tổng cuối xuống lượng rồi suy ngược các thành phần bằng những phép làm tròn mới không khớp.

Một hợp đồng phù hợp cho hàng nguyên chiếc có thể là:

- Phân bổ giảm theo các suất lượng có cùng tiền hàng nền trong dòng.
- Suy ra thực trả tiền hàng của từng suất từ tiền nền trừ phần giảm được gán.
- Nếu thuế hoặc phí cần lưu tới suất, phân bổ theo đúng tổng và cơ sở đã định nghĩa của thành phần đó.
- Mỗi thành phần có tổng kiểm riêng; tổng thực trả của các suất bằng thực trả dòng.

Không để “đơn giá sau giảm” hiển thị rút gọn thay cho danh sách suất. Với dòng hai chiếc có thực trả 539.999đ, có thể hiển thị một đơn giá bình quân phục vụ tham khảo, nhưng không hứa mỗi chiếc đều có cùng quyền hoàn 270.000đ.

### 6.3. Nối trả một phần với suất tiền ổn định

Với hàng không có serial, cửa hàng có thể chọn suất chưa trả theo mã tăng dần khi chấp thuận trả từng chiếc. Khi đó phải lưu phần lượng đã được dành cho yêu cầu trả đang xử lý, tránh hai yêu cầu cùng chọn một suất tiền.

Một cách khác là hoàn theo tổng quyền lũy kế với quy tắc phân bổ phần dư được định nghĩa rõ. Cách nào cũng phải bảo đảm:

- Cùng lượng trả đã được nhận không tự nhận thêm tiền khi gửi lại.
- Hoàn lần cuối lấy đúng quyền còn lại, không vượt thực trả gốc.
- Hai yêu cầu đang chờ không cùng sử dụng một phần quyền tiền.
- Thất bại hoặc chưa rõ kết quả không bị coi là chưa từng gửi rồi tạo hoàn mới tùy tiện.

## 7. Sản phẩm mẫu: một đồng lẻ ở mã giảm và một đồng lẻ ở phí

### 7.1. Dữ kiện và chính sách cố định

Giỏ `G1`, phiên bản `V7`, gồm hai dòng của cùng cửa hàng:

| Dòng | Biến thể/chào bán | Lượng | Giá mỗi chiếc | Tiền hàng trước mã |
|---|---|---:|---:|---:|
| L01 | Áo A đen M, chào bán S1-A | 2 | 300.000đ | 600.000đ |
| L02 | Túi B, chào bán S1-B | 1 | 400.000đ | 400.000đ |
| Tổng | — | 3 chiếc | — | 1.000.000đ |

Các giả định áp dụng riêng cho ca này:

- Không có giảm trực tiếp ở dòng; giá đã bao gồm mọi khoản thuế liên quan trong tình huống. Không cộng thêm thuế.
- Mã M1 giảm cố định 100.001đ khi tiền hàng trước mã từ 900.000đ. Cả hai dòng đủ điều kiện nhận giảm.
- Phân bổ mã theo tiền hàng trước mã, đi từ giỏ xuống dòng, rồi xuống suất lượng bằng nhau trong từng dòng.
- Phí giao đã xác định là 30.001đ cho cả giỏ, không được giảm và được chia theo tiền hàng trước mã để lưu đối chiếu nội bộ. Phí không hoàn khi khách tự trả hàng sau giao đủ.
- Khóa đồng hạng theo mã tăng dần; hai suất áo là `L01-U01`, `L01-U02`, suất túi là `L02-U01`.
- Khách đã xác nhận tổng V7. Cửa hàng nhận đơn D1, giữ đủ tồn đúng một lần và sau đó thu thành công toàn bộ 930.000đ bằng một nguồn thẻ.
- Đơn đã giao đủ. Chính sách cho trả từng áo hoặc túi theo điều kiện kiểm tra được chấp thuận, bảo lưu ưu đãi của hàng khách giữ; không chạy lại ngưỡng mã khi trả sau mua. Chưa có hoàn trước chuỗi trả dưới đây.

### 7.2. Chia mã giảm xuống hai dòng

| Dòng | Cơ sở | Phân bổ lý tưởng | Phần nguyên | Phần dư | Cấp thêm | Giảm ghi nhận |
|---|---:|---:|---:|---:|---:|---:|
| L01 | 600.000 | 60.000,6 | 60.000 | 0,6 | 1 | 60.001đ |
| L02 | 400.000 | 40.000,4 | 40.000 | 0,4 | 0 | 40.000đ |
| Tổng | 1.000.000 | 100.001 | 100.000 | — | 1 | 100.001đ |

L01 nhận đồng dư vì 0,6 lớn hơn 0,4. Đây không phải vì L01 đứng đầu màn hình. Tiền hàng sau mã:

```text
L01: 600.000 - 60.001 = 539.999đ
L02: 400.000 - 40.000 = 360.000đ
Tổng: 539.999 + 360.000 = 899.999đ
```

### 7.3. Chia phí riêng và đối chiếu tổng phải trả

Tổng phí 30.001đ theo cùng cơ sở cho số lý tưởng 18.000,6đ và 12.000,4đ. Kết quả phí là 18.001đ cho L01 và 12.000đ cho L02.

| Dòng | Tiền hàng trước mã | Giảm mã | Thực trả hàng | Phí phân bổ | Tổng gắn với dòng |
|---|---:|---:|---:|---:|---:|
| L01 | 600.000 | 60.001 | 539.999 | 18.001 | 558.000 |
| L02 | 400.000 | 40.000 | 360.000 | 12.000 | 372.000 |
| Tổng | 1.000.000 | 100.001 | 899.999 | 30.001 | 930.000 |

Có ba kiểm độc lập: tổng giảm bằng 100.001đ; tổng phí bằng 30.001đ; tổng gắn với dòng bằng tổng đơn 930.000đ. Tổng dòng đúng không thay cho hai kiểm thành phần.

### 7.4. Chia phần của dòng áo xuống hai suất lượng

Giảm 60.001đ chia đều cho hai suất áo cho số lý tưởng 30.000,5đ mỗi suất. Phần nguyên cộng lại 60.000đ, dư 1đ. Hai phần dư bằng nhau, nên `L01-U01` nhận đồng thêm theo khóa đã chọn.

Phí 18.001đ của dòng áo cũng có hai phần lý tưởng 9.000,5đ; U01 nhận đồng phí thêm. Đây là phép chia **độc lập theo thành phần**, không phải cố tình bù trừ để đơn giá hai áo nhìn đẹp.

| Suất | Tiền hàng nền | Giảm mã | Thực trả hàng | Phí | Tổng suất |
|---|---:|---:|---:|---:|---:|
| L01-U01 | 300.000 | 30.001 | 269.999 | 9.001 | 279.000 |
| L01-U02 | 300.000 | 30.000 | 270.000 | 9.000 | 279.000 |
| Tổng dòng L01 | 600.000 | 60.001 | 539.999 | 18.001 | 558.000 |

Hai tổng suất tình cờ bằng nhau, nhưng quyền hoàn tiền hàng **khác nhau một đồng**. Không được bỏ cột thành phần chỉ vì tổng cuối bằng nhau.

### 7.5. Chuỗi trả một phần và số tiền còn giữ

Khách lần lượt trả hai áo rồi túi. Các yêu cầu đều được chấp thuận sau kiểm tra; khoản hoàn chỉ ghi thành công khi bên thanh toán xác nhận. Suất được chọn theo mã chưa trả tăng dần.

| Bước của cùng D1 | Quyền tiền hàng được hoàn | Hoàn thành công lũy kế | Tiền thực thu còn giữ sau hoàn |
|---|---:|---:|---:|
| Ban đầu đã thu đủ | 0 | 0 | 930.000 |
| Trả áo thứ nhất, gắn U01, hoàn RF1 thành công | 269.999 | 269.999 | 660.001 |
| Trả áo thứ hai, gắn U02, hoàn RF2 thành công | 270.000 | 539.999 | 390.001 |
| Trả túi, gắn L02-U01, hoàn RF3 thành công | 360.000 | 899.999 | 30.001 |

Sau bước cuối, toàn bộ tiền hàng đã hoàn đúng 899.999đ; 30.001đ phí giao được giữ theo giả định. Không có “một đồng mồ côi” và không hoàn trùng đồng dư. Đẳng thức đối chiếu sau mỗi bước là:

```text
Tiền thu gốc = hoàn thành công lũy kế + tiền thu còn giữ
```

Trước khi RF1 được xác nhận, phải tách quyền đã dành cho hoàn với tiền đã hoàn thực tế. Thông báo gửi lại cùng kết quả RF1 không tăng hoàn lũy kế. Nếu RF1 chưa rõ kết quả, giữ tham chiếu và đối soát; không giải phóng suất U01 để yêu cầu khác hoàn lại nó.

### 7.6. Nhánh độc lập: bỏ túi trước khi nhận đơn

Đây không tiếp nối chuỗi trả của D1. Một khách khác có giỏ tương tự nhưng **chưa được nhận đơn**, bỏ túi trước xác nhận. Giỏ mới chỉ còn hai áo 600.000đ, không đạt ngưỡng 900.000đ, nên không có giảm M1. Nếu báo phí mới vẫn là 30.001đ theo dữ kiện riêng của nhánh, tổng mới là 630.001đ và phải trình khách xác nhận lại.

Không lấy giảm 60.001đ của L01 trong D1 để bảo lưu cho giỏ mới. Ngược lại, không dùng giỏ mới mất mã để truy thu hoặc giảm quyền hoàn lịch sử của D1. Hai thời điểm có hai hợp đồng tiền khác nhau.

### 7.7. Sản phẩm bàn giao: hợp đồng và bằng chứng đầu-cuối

Bảng sau là bộ quy tắc để nhóm phát triển và kiểm thử thực hiện chính ca G1/V7. Các bước NT01–NT06 mô tả vòng đời của cùng D1, không phải sáu đơn hay sáu lần bắt đầu lại số dư. Dữ kiện, một nguồn thẻ, phạm vi hoàn phí và thứ tự suất giữ đúng mục 7.1–7.5.

| Mã | Cho trước | Khi | Kết quả và bằng chứng phải có |
|---|---|---|---|
| NT01 — Phân bổ trước xác nhận | V7 có L01=600.000đ, L02=400.000đ; M1=100.001đ; phí=30.001đ | Tính riêng giảm và phí | Giảm L01/L02=60.001đ/40.000đ; phí=18.001đ/12.000đ; hàng sau mã=899.999đ; tổng=930.000đ. Hồ sơ lưu tổng nguồn, tập nhận và quy tắc dư của mỗi thành phần. |
| NT02 — Cam kết | Khách xác nhận đúng V7 và 930.000đ; tồn và quyền mã còn đáp ứng | Quyết định nhận yêu cầu mua | Một D1 gắn V7 và bộ tiền trên; lượng giữ đúng hai A và một B, không trộn phiên bản. Nếu không đủ cam kết thì không nhận âm thầm một giỏ khác tổng. |
| NT03 — Gửi lại và thu | Yêu cầu đã nhận D1; cùng mã và nội dung được gửi lại | Đọc kết quả cũ, rồi nhận bằng chứng thu thành công | Trả cùng D1/phân bổ; không thêm đơn, giữ tồn hoặc nghĩa vụ thu. Kết quả thu thực tế chỉ ghi một khoản 930.000đ theo tham chiếu; không coi lần trả kết quả cũ là một lần thu mới. |
| NT04 — Dành quyền trả | D1 đã giao đủ; chưa trả; U01 có hàng 269.999đ, phí 9.001đ | Chấp thuận trả áo đầu | Dành U01 cho RF1 với nghĩa vụ tiền hàng 269.999đ; phí không hoàn theo giả định. Trước xác nhận tiền, ghi đang xử lý, không ghi đã hoàn. |
| NT05 — Kết quả lặp | RF1 đang xử lý cho đúng U01 | Nhận xác nhận thành công rồi nhận lại cùng xác nhận | Hoàn thành công lũy kế vẫn 269.999đ; tiền còn giữ 660.001đ; cùng U01 và cùng nghĩa vụ không nhận tiền lần hai. |
| NT06 — Đóng chuỗi trả | RF1 đã thành công; U02 và túi sau đó đều được trả hợp lệ | RF2=270.000đ và RF3=360.000đ lần lượt thành công | Tổng hoàn hàng=899.999đ, giữ phí=30.001đ; đối chiếu 930.000=899.999+30.001. Không tính lại mã theo giá, lượng hoặc thứ tự hiện tại. |

**Bốn quyết định thiết kế và lý do:**

1. **Tách tổng giảm với tổng phí:** Hai khoản tình cờ cùng chia theo tỷ trọng 60/40, nhưng có quyền hoàn khác nhau. Lưu riêng giúp trả hàng không kéo theo hoàn 9.001đ phí của U01 trái giả định.
2. **Chia hai tầng, có khóa ổn định:** Giỏ → dòng → suất thể hiện rõ nơi nhận từng đồng lẻ. U01/U02 có cùng tổng suất nhưng khác thực trả hàng, nên không thể thay bảng suất bằng đơn giá bình quân.
3. **Chốt cùng ảnh chụp với giao dịch:** V7, mã M1 và bộ phân bổ phải đi cùng D1. Kiểm bảo toàn tiền không tự bảo đảm tồn; quyết định nhận đơn vẫn phải bảo vệ lượng được cam kết.
4. **Giữ quyền cho nghĩa vụ đang mở:** Dành U01 trước xử lý tiền ngăn hai yêu cầu trả độc lập sử dụng cùng 269.999đ. Bằng chứng thu/hoàn thực tế được đối chiếu riêng với quyền nghiệp vụ, thay vì suy từ nút thao tác.

**Nhánh ngoại lệ độc lập — RF1 chưa rõ kết quả:** Bắt đầu tại NT04, không tiếp tục các bước hoàn thành công của NT05–NT06. Nếu bên thanh toán chưa trả lời, D1 vẫn có tiền thu gốc 930.000đ, hoàn thành công lũy kế 0đ và quyền 269.999đ đang dành cho RF1. Hiển thị đang kiểm tra/đang hoàn theo bằng chứng, giữ U01 cùng tham chiếu RF1; không lập RF1b để “thử lại cho nhanh”. Chỉ khi có kết quả đã xác minh mới ghi thành công hoặc chuyển nghĩa vụ sang hướng xử lý được phép. Nếu khách gửi thêm yêu cầu cùng nhắm U01, nối hoặc từ chối xung đột theo hợp đồng, không dành quyền lần hai.

## 8. Những thành phần không được chia chung dù tổng vẫn khớp

### 8.1. Thuế giả định tính theo nhóm khác với làm tròn từng dòng

Ca độc lập: ba dòng có cơ sở thuế 7đ, 7đ, 6đ, cùng mức thuế giả định 10%. Hợp đồng mẫu chọn tính thuế ở tổng nhóm và làm tròn tổng về đồng nguyên theo quy tắc gần nhất, nửa lên. Thuế lý tưởng là 0,7đ; 0,7đ; 0,6đ, tổng đúng 2đ.

Phần nguyên đều bằng 0, còn cấp 2đ. L01 và L02 có phần dư lớn nhất cùng 0,7, nên mỗi dòng nhận 1đ, L03 nhận 0đ. Tổng sau thuế là 8đ + 8đ + 6đ = 22đ.

Nếu làm tròn độc lập từng dòng sẽ ra 1đ + 1đ + 1đ = 3đ. Đó là **một chính sách cấp tính khác**, không phải lỗi có thể sửa bằng cách giảm ngẫu nhiên 1đ ở dòng cuối. Bộ kiểm phải chứng minh hệ thống làm đúng chính sách đã chọn. Nếu thuế có nhiều nhóm khác căn cứ, phân bổ và đối chiếu trong từng nhóm, không gộp dư của nhóm này sang nhóm kia.

### 8.2. Nguồn thanh toán không phải một khoản giảm mới

Giỏ phải trả 930.000đ, khách dùng 100.000đ số dư và 830.000đ thẻ, thì tổng hàng/phí không giảm còn 830.000đ. Việc chia quyền hoàn về từng nguồn là một bài toán tiếp theo có chính sách riêng, với giới hạn đã thu của từng nguồn.

Không đem số dư 100.000đ vào cơ sở chia mã rồi tính giảm lần nữa. Khi hoàn một phần, tổng quyền hoàn hàng phải được xác định từ dòng gốc trước; sau đó mới chia về nguồn theo hợp đồng thanh toán, nguyên tệ và giới hạn còn hoàn được. Không chuyển một đồng phần dư giữa hai đồng tiền khác nhau để làm đẹp tổng báo cáo quy đổi.

### 8.3. Nhóm giao, nhà bán và phần được hoàn

Nếu tổng đơn chứa hai nhóm giao, tổng phí của từng nhóm có căn cứ riêng. Một đồng dư của phí nhóm S1 không tự chuyển sang hàng S2. Hủy một kiện cũng không mặc nhiên làm phí mọi kiện khác phải phân bổ lại.

Sau cam kết, bất kỳ khoản giảm/phí nào được điều chỉnh phải được theo dõi như nghĩa vụ có căn cứ, không ghi đè các cột gốc. Mục tiêu là giải thích được cả giao dịch ban đầu và điều chỉnh sau đó.

## 9. Giữ phân bổ đúng qua đổi giỏ và các yêu cầu đồng thời

### 9.1. Một ảnh chụp tiền nhất quán cho một phiên bản giỏ

Một kết quả tính phải dùng cùng tập dòng, lượng, địa chỉ, quyền ưu đãi và chính sách. Không lấy tổng nguồn của V7 chia theo các dòng V8. Nếu một yêu cầu tính V7 phản hồi sau V8, nó không được ghi đè số đang hiển thị hoặc bộ tiền khách xác nhận.

Khi thay lượng, nhà bán, phương thức giao hoặc quyền mã trước cam kết:

1. Sinh phiên bản ngữ cảnh mới.
2. Xác định lại tổng nguồn và tập nhận theo đúng phạm vi thay đổi.
3. Tính lại toàn bộ phân bổ chịu tác động, không chỉ vá đồng chênh vào một dòng.
4. Trình tổng và thay đổi quyền lợi cần thiết cho khách xác nhận.
5. Chỉ sử dụng bộ tiền được chấp thuận tương ứng khi nhận đơn.

### 9.2. Tranh chiếc cuối không được sửa tổng âm thầm

Hai khách cùng thấy chiếc túi cuối trong giỏ. Tính tiền và chia mã cho cả hai không có nghĩa cả hai đã giữ được tồn. Tại điểm nhận đơn có thẩm quyền, chỉ tối đa một khách được cam kết chiếc đó.

Với khách không giữ được túi:

- Không tạo cam kết tiền cho dòng không được nhận.
- Nếu chính sách nhận nguyên giỏ, toàn bộ yêu cầu thất bại theo hợp đồng, không để giữ tạm hoặc quyền mã treo.
- Nếu cho mua phần còn lại, phải tính lại tổng nguồn và phân bổ của phần đó, trình lại cho khách; không tự đặt một đơn khác tổng đã xác nhận.
- Không hủy quyền lịch sử của đơn người thắng bằng một phản hồi tính lại từ giỏ cũ.

Phân bổ giải quyết bảo toàn tiền, còn kiểm soát cam kết tồn và hạn mức giải quyết quyền nhận đơn. Hai kiểm phải phối hợp, không thay thế nhau.

### 9.3. Yêu cầu gửi lại phải trả đúng giao dịch đã có

Cùng mã yêu cầu và cùng nội dung đã tạo D1 phải trả lại D1 cùng bộ phân bổ đã nhận, không sinh một lần chia mới theo mã dòng khác. Nếu mã cũ nhưng lượng hoặc chào bán khác, cần nhận diện xung đột nội dung thay vì coi là lặp hợp lệ.

Cần có liên kết giữa ý định mua, phiên bản giỏ đã xác nhận, kết quả nhận đơn và quyền giữ/thu. Với hoàn, có mã nghĩa vụ và tham chiếu riêng gắn suất lượng. Không dùng một khóa của yêu cầu đặt hàng cho mọi sự kiện hoàn khác nhau.

### 9.4. Sơ đồ quyết định cho một bộ phân bổ

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ngữ cảnh mua"] --> B{"Đã có kết quả cho cùng mã và nội dung?"}
    B -->|"Có"| C["Trả giao dịch và phân bổ đã lưu"]
    B -->|"Không"| D["Chốt tổng nguồn và tập nhận của từng thành phần"]
    D --> E{"Đủ căn cứ và giới hạn hợp lệ?"}
    E -->|"Không"| F["Báo chưa thể tính hoặc từ chối đúng nguyên nhân"]
    E -->|"Có"| G["Tính phần nguyên và xếp phần dư bằng khóa ổn định"]
    G --> H["Cấp đơn vị dư và đối chiếu tổng, phạm vi, giới hạn"]
    H --> I["Trình bộ tiền cùng phiên bản cho khách xác nhận"]
    I --> J{"Nhận được cam kết tồn và quyền mua hợp lệ?"}
    J -->|"Không"| K["Không tự nhận đơn mới tổng khác; đề nghị tính lại"]
    J -->|"Có"| L["Lưu đơn, suất tiền và căn cứ lịch sử"]
    L --> M["Thu tiền theo bộ đã nhận và theo dõi kết quả"]
    M --> N["Trả một phần: dùng quyền tiền gốc còn lại"]
    N --> O["Hoàn có tham chiếu, chống lặp và đối chiếu lũy kế"]
```

Sơ đồ mô tả trách nhiệm nghiệp vụ, không quy định công nghệ giao dịch. Nhánh kiểm cam kết phải có cơ chế bảo đảm quyết định tồn/quyền và đơn không mâu thuẫn; chỉ kiểm tồn trên màn hình trước đó là chưa đủ.

## 10. Mô hình thông tin và bảng quyết định bàn giao

### 10.1. Dữ liệu cần tái hiện được quyết định

| Nhóm | Thông tin cần có | Câu hỏi kiểm chứng |
|---|---|---|
| Ngữ cảnh | Mã giỏ/phiên bản, người mua, chào bán, lượng, địa chỉ liên quan | Cùng một ảnh chụp hay trộn hai lần tính? |
| Tổng nguồn | Thành phần, số tiền, đồng tiền, đơn vị ghi nhận, căn cứ/quyền | Vì sao tổng giảm là số này và được dùng lúc nào? |
| Tập nhận | Mã dòng, trạng thái đủ điều kiện, cơ sở và giới hạn | Dòng nào được chia, dòng nào bị loại, vì sao? |
| Quy tắc | Phiên bản, cấp chia, phương pháp phần nguyên/phần dư, khóa đồng hạng | Chạy lại có ra cùng kết quả không? |
| Kết quả dòng | Phần nguyên, phần thêm, phân bổ cuối và thực trả theo thành phần | Một đồng chênh được gán ở đâu? |
| Phần lượng | Suất ổn định hoặc phương pháp quyền lũy kế tương đương | Trả một trong hai chiếc nhận đúng bao nhiêu? |
| Cam kết | Mã yêu cầu, nội dung đã nhận, đơn, giá/phân bổ đã xác nhận | Gửi lại có nối đúng giao dịch cũ không? |
| Hoàn/điều chỉnh | Nghĩa vụ, lượng/suất được dành, số yêu cầu, kết quả, lũy kế | Khoản chờ có bị tạo lại hoặc dùng quyền lần hai không? |

Không nhất thiết lưu mọi giá trị trung gian thành cột riêng nếu hệ thống có thể tái hiện chính xác từ dữ liệu bất biến và phiên bản quy tắc. Tuy nhiên, kết quả tiền đã cam kết và liên kết hoàn phải được bảo toàn, không phụ thuộc vào bảng giá đang thay đổi.

### 10.2. Bảng quyết định rút gọn

| Mã | Điều kiện | Kết quả bắt buộc |
|---|---|---|
| PB01 | Tổng nguồn bằng không | Phân bổ không, không phát sinh đồng dư giả |
| PB02 | Tổng dương, không có tập nhận hoặc cơ sở bằng không | Không chia tùy tiện; báo trạng thái theo hợp đồng |
| PB03 | Các phần lý tưởng đều nguyên | Giữ nguyên, không sửa một đồng cho đủ “bước làm tròn” |
| PB04 | Có dư và không chạm giới hạn | Cấp từng đơn vị theo phần dư giảm dần và khóa đồng hạng |
| PB05 | Cùng dữ kiện nhưng đổi thứ tự hiển thị | Kết quả theo mã nhận không đổi |
| PB06 | Tổng vượt khả năng nhận | Không để dòng âm; xử lý tổng nguồn theo chính sách có căn cứ |
| PB07 | Giỏ đổi trước nhận đơn | Tính lại tổng/tập bị ảnh hưởng ở phiên bản mới và xác nhận lại |
| PB08 | Yêu cầu nhận đơn trùng cùng nội dung đã thành công | Trả cùng đơn và phân bổ cũ; không giữ/thu thêm |
| PB09 | Một dòng tranh tồn thất bại | Không tự loại rồi nhận phần còn lại với tổng khác chưa xác nhận |
| PB10 | Trả một phần sau mua | Dùng quyền tiền lịch sử của lượng được chấp thuận |
| PB11 | Kết quả hoàn bị gửi lại | Không tăng lũy kế hoặc giải phóng thêm quyền lượng |
| PB12 | Hoàn chưa rõ kết quả | Giữ tham chiếu và quyền đang dành; đối soát trước xử lý tiếp |

## 11. Tiêu chí nghiệm thu có thể quan sát

Bộ tiêu chí cần có cả phép tính chính xác lẫn kết quả vận hành, không chỉ so tổng cuối.

| Mã | Cho trước | Khi | Kết quả kỳ vọng |
|---|---|---|---|
| AC01 | Ca G1 V7 ở mục 7 | Chia mã 100.001đ | L01 giảm 60.001đ, L02 giảm 40.000đ; tổng đúng 100.001đ |
| AC02 | Cùng dữ kiện G1 | Đổi vị trí hai dòng trên màn hình rồi tính | Phân bổ theo mã không đổi |
| AC03 | Ba dòng bằng cơ sở, tổng giảm 1đ, khóa mã tăng | Tính phân bổ | L01 nhận 1đ; L02/L03 bằng 0; không chọn ngẫu nhiên |
| AC04 | Các phần lý tưởng nguyên ở ca 10đ mục 4.2 | Tính | Kết quả 5,3,2; không tạo điều chỉnh dư |
| AC05 | Một dòng có trong ngưỡng nhưng không thuộc tập hưởng | Chia mã dành riêng tập hưởng | Dòng ấy không nhận giảm, dù đã góp ngưỡng |
| AC06 | Tổng dương nhưng mọi cơ sở bằng 0 | Tính | Không chia đều ngầm, không chia cho 0, không thu theo tổng chưa đủ căn cứ |
| AC07 | Ba dòng khả năng giảm mỗi dòng 1đ | Tổng nguồn được yêu cầu 4đ | Không dòng âm; trả kết quả không thể tính/giới hạn tổng theo đúng chính sách, có lý do |
| AC08 | Dòng L01 của D1 | Chia tới hai suất | U01 giảm 30.001đ, U02 giảm 30.000đ; thực trả hàng 269.999đ và 270.000đ |
| AC09 | G1 có cả giảm và phí | Đối chiếu thành phần | Giảm 100.001đ, phí 30.001đ, hàng 899.999đ, tổng 930.000đ đều khớp riêng |
| AC10 | D1 đã thu/giao đủ và trả U01 hợp lệ | RF1 thành công | Hoàn đúng 269.999đ tiền hàng; phí không hoàn; còn giữ 660.001đ |
| AC11 | RF1 đã thành công | Nhận lại thông báo RF1 | Lũy kế vẫn 269.999đ, không tăng lượng trả hoặc tạo hoàn mới |
| AC12 | RF1 chưa rõ kết quả | Nhận yêu cầu trả khác cố dùng U01 | Không dành lại cùng quyền tiền; lưu trạng thái và đối soát nghĩa vụ đang mở |
| AC13 | Chuỗi trả đủ hàng mục 7.5 | RF1/RF2/RF3 đều thành công | Hoàn hàng lũy kế 899.999đ; giữ phí 30.001đ, không thừa/thiếu đồng |
| AC14 | Giỏ chưa nhận đơn bỏ túi như mục 7.6 | Tính lại | Mất mã vì còn 600.000đ; tổng mới 630.001đ nếu phí như giả định; chỉ nhận sau xác nhận mới |
| AC15 | V7 đang tính, V8 đã có kết quả được chọn | Phản hồi V7 đến muộn | Không ghi đè tổng/phân bổ của V8; đơn không trộn hai phiên bản |
| AC16 | Túi chỉ còn một, hai khách đặt đồng thời | Quyết định nhận đơn | Tối đa một khách được giữ túi; khách còn lại không bị thu/nhận giỏ khác tổng âm thầm |
| AC17 | Mã yêu cầu đã nhận D1 | Gửi lại cùng nội dung rồi thử mã đó với lượng khác | Lần trùng trả D1 không tác động thêm; nội dung khác bị phát hiện xung đột |
| AC18 | Ca thuế giả định 7,7,6 ở mục 8.1 | Chia tổng thuế nhóm 2đ | Thuế dòng 1,1,0; tổng sau thuế 22đ, không thành 23đ |

Ngoài các ca số cụ thể, cần một nhóm kiểm bảo toàn cho nhiều cơ sở hợp lệ: tổng phân bổ đúng nguồn; không nhận ngoài phạm vi; không vượt giới hạn; chạy lại và đổi thứ tự trình bày không đổi kết quả theo danh tính. Không thay kiểm số cụ thể bằng câu chung “sai số cho phép một đồng”: hợp đồng tiền đã chốt cần giải thích được từng đơn vị tiền.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Làm tròn độc lập mọi tỷ lệ rồi cộng | Tổng dòng khác tổng mã đã xác nhận | Chọn tổng nguồn và chia phần nguyên/phần dư có đối chiếu |
| Dồn phần dư vào dòng cuối hiển thị | Kéo thả dòng đổi tiền; gửi lại có thể đổi quyền hoàn | Xếp phần dư và dùng khóa đồng hạng ổn định |
| Chỉ kiểm tổng thanh toán | Giảm sai phạm vi hoặc phí bị coi là hàng vẫn có thể khớp tổng | Kiểm riêng từng thành phần và từng tập nhận |
| Dùng tiền niêm yết làm cơ sở dù hợp đồng chọn sau giảm dòng | Tỷ trọng và đồng dư đi sai dòng | Ghi công thức cơ sở theo đúng tầng tiền |
| Chia giảm cho cả dòng không được hưởng | Vi phạm điều kiện mã và quyền nhà bán | Tách tập xét ngưỡng, tập hưởng và tập phân bổ |
| Bù dòng âm bằng phần dư dòng khác | Giảm vượt khả năng nhận, khó hoàn hoặc xuất chứng từ | Kiểm giới hạn và xử lý tổng nguồn không hợp lệ |
| Chia đều khi tổng cơ sở bằng 0 | Tự phát minh chính sách | Dừng đúng trạng thái hoặc dùng phương án dự phòng đã phê duyệt |
| Ghi một đơn giá sau giảm cho mọi chiếc | Hai lần hoàn có thể vượt/thiếu thực trả dòng | Lưu suất tiền ổn định hoặc quyền lũy kế có quy tắc phần dư |
| Gộp thuế, phí, giảm rồi chia một lần | Không còn căn cứ khi chỉ hoàn một thành phần | Phân bổ riêng theo nhóm và chính sách từng loại tiền |
| Tính lại phân bổ đơn cũ theo giỏ hiện tại | Mất ưu đãi đã cam kết, đổi đồng lẻ của khách | Bảo toàn kết quả lịch sử và tách điều chỉnh sau mua |
| Gọi gửi yêu cầu hoàn là hoàn thành | Báo sai cho khách, dễ hoàn trùng khi chưa rõ kết quả | Tách nghĩa vụ, quyền đang dành, yêu cầu và xác nhận thực tế |
| Coi tính tiền thành công là giữ được chiếc cuối | Nhận đơn vượt tồn hoặc tự đổi giỏ sau khách xác nhận | Kiểm cam kết tồn/quyền tại điểm nhận và xử lý lại có xác nhận |

## Bài thực hành

Các bài sau độc lập, không dùng tiếp số dư hoặc lượng đã trả của ca G1, trừ khi đề nói rõ.

### Bài 1. Chia một ưu đãi và kiểm tra đồng hạng

Ba dòng L01, L02, L03 có cơ sở tiền hàng lần lượt 101đ, 101đ, 98đ. Cả ba được nhận mã giảm 10đ, không thuế/phí hoặc giảm khác. Chia tỷ trọng bằng phần dư lớn nhất, khóa mã tăng khi đồng hạng.

1. Tính phần lý tưởng, phần nguyên và số đơn vị dư cần cấp.
2. Chỉ rõ dòng nhận đồng thêm và kết quả cuối.
3. Nếu hiển thị L03 trước L01, kết quả có thay đổi không?
4. Nêu hai kiểm khác tổng cuối để phát hiện phân bổ sai.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Tổng cơ sở 300đ. Phần lý tưởng là `10 × 101/300 = 3,3666…đ`, `3,3666…đ`, `10 × 98/300 = 3,2666…đ`. Phần nguyên mỗi dòng 3đ, tổng 9đ, còn cấp 1đ. Phần dư của L01/L02 bằng nhau và lớn hơn L03.
2. Khóa mã tăng chọn L01, nên kết quả L01=4đ, L02=3đ, L03=3đ. Tổng 10đ, không dòng âm hoặc vượt tiền nền.
3. Không đổi. Thứ tự trình bày không phải khóa đồng hạng. Nếu kết quả theo vị trí thay vì mã, hợp đồng chưa được thực hiện đúng.
4. Có thể kiểm tập hưởng, giới hạn không vượt cơ sở tiền còn giảm được, ổn định khi gửi lại/đổi thứ tự, và bằng chứng phần dư/khóa đồng hạng. Chỉ cần hai kiểm đúng và có điều kiện quan sát rõ.

</details>

### Bài 2. Chia xuống lượng và trả từng phần

Đơn D2 có một dòng L10 mua ba chiếc, mỗi chiếc 100đ. Mã giảm 2đ áp dụng đúng dòng này; không phí, không thuế tách riêng, không khoản giảm khác. Tổng đã thu thành công là 298đ và đã giao đủ. Quy tắc chia tới suất lượng: chia đều giảm, phần dư lớn nhất, mã U01/U02/U03 tăng. Chính sách chấp thuận trả từng chiếc, giữ nguyên ưu đãi phần khách giữ; chọn suất chưa trả theo mã tăng. Chưa có hoàn trước đó.

1. Tính giảm và thực trả của từng suất.
2. Khách trả hai lần, mỗi lần một chiếc, đều được chấp thuận và hoàn thành công. Mỗi lần hoàn bao nhiêu? Còn giữ bao nhiêu?
3. Khi trả chiếc cuối được chấp thuận, quyền hoàn còn lại là bao nhiêu?
4. Nếu thông báo hoàn lần hai bị gửi lại, những số nào không được tăng?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Giảm lý tưởng mỗi suất là 2/3đ, phần nguyên bằng 0, cần cấp 2đ. U01 và U02 mỗi suất nhận giảm 1đ; U03 nhận 0đ. Thực trả lần lượt 99đ, 99đ, 100đ; tổng 298đ.
2. Lần một gắn U01 hoàn 99đ, còn giữ 199đ. Lần hai gắn U02 hoàn 99đ, hoàn lũy kế 198đ, còn giữ 100đ. Đây là chuỗi tiếp nối của cùng D2, không phải hai ca bắt đầu lại.
3. U03 có quyền 100đ. Sau hoàn thành công, tổng hoàn 298đ và còn giữ 0đ. Không chia lại 298/3 rồi làm tròn 99đ cho cả ba vì sẽ chỉ hoàn 297đ.
4. Lượng trả/hoàn đã ghi nhận, tiền hoàn thành công lũy kế 198đ và số nghĩa vụ cho U02 không tăng do cùng kết quả. Phải nối đúng tham chiếu lần hoàn đã có, không tạo thêm khoản tiền mới.

</details>

### Bài 3. Phân biệt giỏ đổi, tranh tồn và tiền lịch sử

Giỏ V1 của khách K có hai dòng: L01 gồm hai A giá 200đ/chiếc; L02 gồm một B giá 201đ. Mã giảm cố định 5đ cho tiền hàng từ 600đ, cả hai dòng được hưởng. Không thuế/phí, một nguồn thẻ. Chia từ giỏ xuống dòng theo tiền hàng, rồi chia tới suất lượng bằng phần dư lớn nhất, khóa mã tăng. Đơn D3 được nhận từ V1, thu đủ thành công và giao đủ; chính sách cho trả từng chiếc, bảo lưu ưu đãi phần giữ. Ba nhánh dưới đây độc lập, không cộng lũy kế giữa nhánh:

1. Với D3 đã mua, tính giảm của từng dòng, tiền đã thu và quyền hoàn một chiếc A đầu tiên theo suất mã tăng.
2. Với một giỏ khác chưa được nhận đơn nhưng có cùng nội dung V1, khách bỏ B. Tổng và mã thay đổi thế nào? Có được tự thu ngay không?
3. Với một lần đặt khác có cùng nội dung V1, B chỉ còn một và bị khách khác giữ trước ở điểm nhận đơn. Hệ thống có được tự nhận hai A theo phân bổ cũ không? Nêu kết quả nghiệp vụ cần bảo vệ khi yêu cầu gửi lại.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Tổng nền 601đ. Giảm lý tưởng L01 là `5 × 400/601 = 3 + 197/601đ`; L02 là `5 × 201/601 = 1 + 404/601đ`. Phần nguyên cộng 4đ, cần cấp 1đ cho L02 vì phần dư lớn hơn. Kết quả giảm L01=3đ, L02=2đ; thực trả hàng L01=397đ, L02=199đ; tổng đã thu 596đ. Ba đồng giảm trong dòng A chia hai suất thành 2đ và 1đ theo mã tăng, nên suất A đầu thực trả 198đ, suất sau 199đ. Quyền hoàn chiếc đầu được chấp thuận là 198đ, không phải 200đ hoặc đơn giá bình quân làm tròn tùy ý.
2. Giỏ mới chỉ có 400đ, dưới ngưỡng 600đ nên mất mã. Không phí/thuế nên tổng mới 400đ. Phải trình thay đổi và nhận xác nhận phù hợp, không tự dùng xác nhận cũ 596đ để thu/nhận một giao dịch khác nội dung.
3. Không được tự nhận hai A theo phân bổ giảm cũ. Nếu chính sách nguyên giỏ thì từ chối và không để giữ/quyền tiền treo; nếu cho mua phần còn lại thì tính lại, mất mã và cần xác nhận tổng 400đ. Gửi lại cùng ý định đã có kết quả không tạo thêm đơn, lượng giữ hoặc khoản thu; nếu đổi nội dung nhưng dùng mã cũ phải phát hiện xung đột. Đơn D3 của nhánh một không bị viết lại bởi các nhánh chưa cam kết này.

</details>

### Bài 4. Thiết kế phân bổ nhiều phạm vi và giữ quyền đang hoàn

Một giỏ mới, không liên quan G1 hay D2/D3, có ba dòng: L20 của S1 gồm ba chiếc X giá 101đ/chiếc; L21 của S1 gồm một Y giá 197đ; L30 của S2 gồm một Z giá 100đ. Mã M7 giảm 7đ chỉ cho hàng S1 khi tiền hàng S1 trước mã từ 500đ. Không giảm trực tiếp, không thuế tách riêng. Phí đã xác định là 5đ cho nhóm S1 và 0đ cho S2; phí S1 chia theo số chiếc. Giảm chia theo giá trị tiền hàng đủ điều kiện. Cả hai thành phần đều chia giỏ/nhóm xuống dòng rồi xuống suất, dùng phần dư lớn nhất, khóa mã tăng; các suất trong L20 có mã U01/U02/U03. Sau nhận đơn, một thẻ thu đủ và đơn giao đủ; trả hợp lệ được hoàn tiền hàng, không hoàn phí, bảo lưu ưu đãi phần giữ. Chọn suất chưa trả theo mã tăng. Các câu 1–4 dùng cùng đơn D4; câu 5 là giỏ trước nhận độc lập.

1. Tính giảm, tiền hàng sau giảm, phí và tổng gắn từng dòng; đối chiếu tổng phải thu.
2. Chia giảm và phí của L20 xuống ba suất; giải thích vì sao tổng suất có thể bằng nhau nhưng quyền hoàn khác nhau.
3. D4 chấp thuận trả U01, RF4 chưa rõ kết quả. Cần giữ những quyền và số liệu gì? Một yêu cầu thứ hai nhắm lại U01 được xử lý thế nào?
4. Sau khi RF4 thành công và cùng kết quả đến lần nữa, hoàn lũy kế và tiền thu còn giữ là bao nhiêu? Đổi thứ tự hiển thị có làm đổi khoản đó không?
5. Với giỏ khác chưa nhận có cùng dữ kiện ban đầu, khách bỏ L21. Cho trước phí S1 vẫn là 5đ: tổng mới là bao nhiêu, và phải xác nhận điều gì?

<details>
<summary>Tự đối chiếu bài 4</summary>

1. S1 có cơ sở 303+197=500đ nên đạt ngưỡng. Giảm lý tưởng L20=7×303/500=4,242đ, L21=2,758đ; phần nguyên 4+2=6đ, đồng dư về L21. Giảm cuối là 4đ/3đ; L30 không nhận vì ngoài S1. Tiền hàng sau mã L20=299đ, L21=194đ, L30=100đ, cộng 593đ. Phí 5đ theo lượng 3:1 cho 3,75đ/1,25đ, kết quả 4đ/1đ. Tổng gắn dòng lần lượt 303đ, 195đ, 100đ; cả đơn phải thu 598đ. Kiểm riêng giảm=7đ, phí=5đ và hàng=593đ, không chỉ tổng 598đ.
2. Bốn đồng giảm ở L20 chia đều ba suất: phần nguyên 1đ mỗi suất, dư 1đ về U01, nên giảm 2/1/1đ. Thực trả hàng 99/100/100đ, tổng 299đ. Bốn đồng phí cũng chia 2/1/1đ theo mã tăng. Tổng suất đều 101đ nhưng U01 chỉ được hoàn hàng 99đ, U02/U03 mỗi suất 100đ; phí được giữ. Hai phép chia độc lập theo thành phần tạo ra sự bằng nhau tình cờ của tổng.
3. Dành U01 với quyền tiền hàng 99đ cho đúng RF4, giữ tham chiếu và trạng thái chưa rõ. Chưa có hoàn thành công nên lũy kế vẫn 0đ, tiền thu thực còn giữ vẫn 598đ, đồng thời có nghĩa vụ 99đ đang mở. Không được dành lại U01 cho yêu cầu thứ hai; phải nối đúng ý định hoặc trả xung đột. “Chưa rõ” không có nghĩa quyền đã được giải phóng.
4. Hoàn thành công một lần 99đ, tiền thu còn giữ 499đ; 598=99+499. Kết quả lặp không tăng lũy kế hay lượng trả. Đổi vị trí dòng/suất trên màn hình không đổi phân bổ lịch sử hoặc danh tính U01.
5. Giỏ mới chỉ còn hàng S1=303đ, không đạt ngưỡng 500đ, nên mất M7. Hàng còn lại 303+100=403đ, cộng phí đã cho 5đ thành 408đ. Trình lại nội dung, mất mã và tổng mới cho khách xác nhận; không dùng phân bổ hoặc xác nhận 598đ của giỏ cũ. Không tác động tới D4 đã nhận và RF4 của các câu trước.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng dòng bằng tổng giỏ vẫn chưa chứng minh phân bổ đúng?
2. Tập góp ngưỡng khác tập hưởng giảm thế nào? Dòng góp ngưỡng có mặc nhiên được nhận đồng dư không?
3. Khi phần dư bằng nhau, tại sao không chọn dòng cuối trên màn hình?
4. Tổng nguồn dương nhưng tổng cơ sở bằng không có cho phép chia đều không?
5. Chia giảm xuống dòng rồi xuống suất có luôn giống chia thẳng xuống mọi suất không?
6. Vì sao quyền đã dành cho hoàn chưa rõ kết quả phải được theo dõi dù hoàn thành công lũy kế chưa tăng?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Hai sai sót khác thành phần có thể bù nhau: chia giảm ra ngoài phạm vi và chia phí sai vẫn khớp tổng cuối. Phải đối chiếu tổng nguồn, tập nhận, giới hạn và dấu của từng thành phần, rồi mới kiểm tổng dòng/giỏ.
2. Tập góp ngưỡng xác định đủ điều kiện chương trình; tập hưởng là những dòng được nhận lợi ích. Một túi có thể giúp đạt ngưỡng mã áo mà không được chia giảm. Phần dư chỉ cấp trong tập nhận hợp lệ, không mở rộng quyền vì còn một đồng.
3. Vị trí trình bày thay đổi khi sắp xếp hoặc nhận phản hồi khác thứ tự. Khóa ổn định theo danh tính và phiên bản chính sách tái hiện cùng kết quả, bảo vệ tiền của đơn cũ khi gửi lại hoặc trả hàng.
4. Không có tỷ trọng hợp lệ để chia. Chỉ được dùng phương án dự phòng đã chốt, chẳng hạn chia theo lượng đủ điều kiện; nếu chưa có thì trả trạng thái chưa thể tính. Không biến lỗi thiếu cơ sở thành phân bổ tùy ý rồi thu tiền.
5. Không luôn giống. Đồng hạng và nơi nhận phần dư có thể khác giữa hai cấp, dù tổng giỏ bằng nhau. Hợp đồng phải chọn thiết kế và khóa cho từng cấp, lưu kết quả lịch sử để không thay giữa các lần hoàn.
6. Khoản tiền có thể đã hoặc sẽ được bên thanh toán xử lý dù hệ thống chưa nhận kết quả. Nếu giải phóng quyền rồi dành lại cho yêu cầu mới, cùng suất có thể hoàn hai lần. Cần giữ nghĩa vụ/tham chiếu, đối soát và chỉ thay trạng thái khi có căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi thành phần có tổng nguồn, đồng tiền, đơn vị ghi nhận và cấp tính có thẩm quyền; không dùng hai tổng cạnh tranh.
- [ ] Tập góp ngưỡng, tập hưởng và tập nhận phần dư được xác định riêng, có ca dòng ngoài chương trình.
- [ ] Cơ sở chia có công thức và độ chính xác rõ; không nhân từ tỷ trọng đã cắt tròn trên màn hình.
- [ ] Phần nguyên cộng đơn vị dư bằng đúng tổng nguồn; kiểm cả ca không dư và nhiều phần dư đồng hạng.
- [ ] Khóa đồng hạng theo danh tính ổn định; đổi thứ tự trình bày/gửi lại cùng dữ kiện không đổi tiền theo mã.
- [ ] Cơ sở bằng không, tổng vượt khả năng nhận và giới hạn đang chạm có kết quả theo hợp đồng, không dòng âm hoặc chia ngầm.
- [ ] Giảm, thuế, phí và giảm phí được chia/đối chiếu riêng trong đúng nhóm; không bù dư xuyên đồng tiền hoặc chủ thể ngoài phạm vi.
- [ ] Cấp chia giỏ → dòng → lượng và đơn vị được bán/trả được chốt; tổng suất khớp từng thành phần của dòng.
- [ ] Đổi giỏ và phản hồi đến muộn dùng đúng phiên bản; tổng thay đổi cần xác nhận trước cam kết mới.
- [ ] Tranh chiếc cuối và gửi lại yêu cầu không tạo đơn, giữ tồn, lượt mã hoặc khoản thu trùng; nội dung đổi với mã cũ có xử lý xung đột.
- [ ] Hoàn từng phần bám suất/quyền lũy kế lịch sử, bảo lưu hoặc điều chỉnh theo chính sách đã nhận; lần cuối khớp quyền còn lại.
- [ ] Quyền đang dành, nghĩa vụ hoàn và kết quả tiền thực tế có tham chiếu; ca chưa rõ/kết quả lặp không sử dụng lại cùng quyền tiền.

## Kết luận

Kết quả phân bổ tốt không chỉ “khớp số” ở một lần thanh toán. Nó giải thích được vì sao một dòng nhận đồng dư, vì sao một chiếc được hoàn đúng số đó, và vì sao các lần tính lại hay thông báo lặp không làm tiền tự dịch chuyển giữa các phần đơn. Đó là tiêu chuẩn để bàn giao hợp đồng tính tiền cho phát triển, kiểm thử và vận hành cùng dùng.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu mô hình tiền, phân bổ và vòng đời hoàn của nền tảng; thuật toán phần dư lớn nhất, khóa đồng hạng, quyền hoàn phí và các số mẫu trong bài là hợp đồng giả định cần chốt riêng, không được suy thành mặc định của mọi nền tảng.

- [commercetools — Carts and Orders APIs overview](https://docs.commercetools.com/api/carts-orders-apis-overview): Tra quan hệ giữa dòng hàng, đơn, thanh toán và các quy tắc độ chính xác/làm tròn khi thiết kế những tổng kiểm riêng.
- [commercetools — Carts](https://docs.commercetools.com/api/projects/carts): Tra các trường tổng tiền, giá dòng và cấu hình làm tròn để đối chiếu hợp đồng nghiệp vụ với dữ liệu thực thi.
- [Shopify — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/discountallocation): Tra khoản giảm thực được phân bổ tới dòng hàng/phí giao và liên kết với chương trình tạo ra khoản giảm, phân biệt ý định giảm với kết quả tiền.
- [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, giới hạn tổng hoàn và trạng thái chưa hoàn tất, phục vụ phân biệt nghĩa vụ đang dành với tiền đã hoàn thực tế.
