# Lựa chọn hit policy phù hợp với ý nghĩa nghiệp vụ

Một bảng quyết định có thể có nhiều dòng cùng khớp với một bộ đầu vào. Khi đó, cần biết kết quả là một giá trị, một danh sách hay một phép tổng hợp. Hit policy mô tả cách diễn giải những lần khớp đó. Chọn sai có thể làm một quy tắc bị che bởi thứ tự dòng, trả thiếu kết quả hoặc cộng những giá trị không được phép cộng.

BA cần chọn hit policy từ ý nghĩa đầu ra và quan hệ giữa các quy tắc. Không nên chọn First chỉ vì bảng đang chồng lấn, hoặc chọn Collect vì muốn “lấy hết” mà chưa biết hoạt động tiếp theo cần dùng gì.

Bài học dùng quy trình phân luồng phiếu giả lập làm ví dụ chính. Các ví dụ điểm minh họa, hoàn tiền và API là tình huống độc lập, không tạo thêm chính sách cho quy trình phiếu.

## 1. Hit policy trả lời câu hỏi gì?

Trước khi chọn, hãy hỏi:

- Trong miền áp dụng, một trường hợp được phép khớp mấy quy tắc?
- Nếu nhiều quy tắc khớp, các đầu ra có phải giống nhau không?
- Cần một kết quả hay toàn bộ kết quả?
- Nếu cần chọn một, ưu tiên dựa vào giá trị đầu ra hay vị trí dòng?
- Nếu cần nhiều, thứ tự có ý nghĩa không?
- Nếu cần tổng hợp, các đầu ra có cùng ý nghĩa và được phép cộng/đếm/so sánh không?

Hit policy không thay điều kiện trong các ô và không tự làm một bảng đầy đủ. Một bảng không có dòng khớp với một giá trị đáng lẽ thuộc miền vẫn cần được xem xét, dù chọn policy nào.

Nó cũng không phải thứ tự công việc BPMN. Việc dòng kiểm tra tiền nằm trên cùng không chứng minh hệ thống đã kiểm tra tiền trước một công việc xác minh chứng từ bên ngoài bảng.

## 2. Tổng quan các policy

| Mã | Tên | Ý nghĩa ngắn gọn |
|---|---|---|
| U | Unique | Tối đa một quy tắc được khớp; không chồng lấn |
| A | Any | Nhiều dòng có thể khớp nhưng các đầu ra phải bằng nhau |
| F | First | Lấy kết quả dòng khớp đầu theo thứ tự quy tắc |
| P | Priority | Lấy kết quả ưu tiên cao nhất theo danh sách giá trị đầu ra |
| C | Collect | Thu các kết quả khớp, không cam kết thứ tự |
| R | Rule order | Trả các kết quả khớp theo thứ tự quy tắc |
| O | Output order | Trả các kết quả khớp theo ưu tiên đầu ra |

Các chính sách này được mô tả trong [đặc tả DMN, phần hit policy](https://www.omg.org/spec/DMN/1.5/PDF#page=80).

U/A/F/P là nhóm cho một kết quả theo ý nghĩa tương ứng. C/R/O có thể cho danh sách; C còn có dạng tổng hợp. Cần xác định cả kiểu kết quả ở hợp đồng sử dụng: bên nhận chờ một cấp khác với bên nhận chờ danh sách các phát hiện.

Đối với bảng nhiều cột đầu ra, phải xem toàn bộ kết quả và các hạn chế tương ứng, không chỉ cột dễ nhìn nhất. Phần thực hành chính dùng một cột đầu ra để làm rõ ý nghĩa trước.

## 3. Unique: một kết luận duy nhất trong miền đã xác định

U phù hợp khi các quy tắc cần chia miền thành những phần không chồng lấn. “Tối đa một dòng” khác “bảng đã bao phủ mọi giá trị hợp lệ”. Cần kiểm tra riêng việc có dòng khớp với mọi đầu vào thuộc miền mong đợi hay không.

Ví dụ bảng cấp của bài:

| Miền áp dụng | Số tiền | Cấp |
|---|---|---|
| Tiền nguyên dương, chứng từ đủ | <20.000.000 đồng | Trưởng bộ phận |
| Tiền nguyên dương, chứng từ đủ | ≥20.000.000 đồng | Giám đốc |

Hai phần dưới/từ không chồng lấn và bao phủ miền đủ điều kiện. U diễn đạt đúng ý nghĩa một lượt thuộc một cấp theo ngưỡng.

Nếu thêm một dòng trùng nghĩa cùng kết quả, U vẫn không cho phép nhiều dòng cùng khớp chỉ vì đầu ra bằng nhau. Đó là khác biệt quan trọng với A.

Nếu dùng `<20 triệu` và `>20 triệu`, không có chồng lấn nhưng bỏ đúng mốc 20 triệu. U không tự sửa khoảng bỏ sót. Cần sửa điều kiện theo căn cứ, không tự đặt một cấp mặc định.

## 4. Any: nhiều căn cứ cùng cho một kết quả

A phù hợp khi nhiều điều kiện có thể cùng đúng và tất cả các dòng khớp đều tạo cùng đầu ra. Nó không có nghĩa “lấy tùy ý một kết quả kể cả khi khác nhau”.

Ví dụ hư cấu độc lập: hai điều kiện khác nhau đều kết luận một hồ sơ cần rà soát. Nếu cả hai đúng và đầu ra chỉ là cùng một nhãn “Cần rà soát”, A có thể diễn đạt kết quả một nhãn ấy.

Nếu bổ sung cột đầu ra lý do và hai dòng cho hai lý do khác nhau, cần xem lại: các đầu ra không còn hoàn toàn bằng nhau. Nếu lý do chỉ là chú giải chứ không phải thành phần trả về, ý nghĩa kiểm tra policy lại khác. Phải phân biệt output với annotation.

Không đổi bảng phân cấp đang mâu thuẫn sang A để “cho phép nhiều dòng”. Nếu tại 20 triệu một dòng cho trưởng bộ phận, dòng kia cho giám đốc, điều kiện bằng đầu ra của A không được đáp ứng.

## 5. First và Priority: hai loại ưu tiên khác nhau

### First — thứ tự quy tắc có ý nghĩa

F trả dòng khớp đầu tiên. Nếu đổi thứ tự các dòng khớp khác kết quả, đầu ra có thể đổi. Vì vậy thứ tự trở thành một phần của logic cần căn cứ và kiểm chứng.

F có thể phù hợp khi nghiệp vụ thật sự xác định thứ tự lựa chọn theo quy tắc. Không dùng nó chỉ để một bảng có mâu thuẫn vẫn trả được một giá trị.

Ví dụ hai dòng sai cùng khớp 20 triệu: đặt trưởng bộ phận trước sẽ cho trưởng bộ phận; đặt giám đốc trước có thể cho giám đốc. Kết quả sau có vẻ đúng ở ca này nhưng bản định nghĩa điều kiện vẫn sai/chồng lấn. Cần sửa miền, không chỉ đổi vị trí.

### Priority — ưu tiên giá trị đầu ra

P dựa vào danh sách giá trị đầu ra được sắp theo mức ưu tiên, không dựa vào dòng nằm trước. Nó cũng không tự hiểu cấp cao hơn hoặc số lớn hơn là ưu tiên cao hơn.

Ví dụ nếu danh sách ưu tiên minh họa là `[2, 3]`, giá trị 2 được ưu tiên trước 3 dù 3 lớn hơn. Danh sách đó cần lý do nghiệp vụ trong tình huống sử dụng.

Quy tắc phân cấp của bài không cung cấp một ưu tiên “giám đốc luôn thắng trưởng bộ phận” khi nhiều dòng khớp. Nó xác định hai miền loại trừ. Vì vậy không dùng P để thay việc chia đúng ngưỡng hoặc ngầm tạo quyền thay thế.

## 6. Collect, Rule order và Output order

Cả ba có thể trả nhiều kết quả nhưng khác ý nghĩa thứ tự:

| Policy | Kết quả nhiều dòng | Điều cần chốt |
|---|---|---|
| C | Thu các đầu ra, thứ tự không được dùng làm ý nghĩa nghiệp vụ | Bên nhận xử lý tập kết quả như thế nào? |
| R | Đầu ra theo thứ tự quy tắc | Thứ tự dòng có căn cứ và được quản lý không? |
| O | Đầu ra theo danh sách ưu tiên kết quả | Tập giá trị ưu tiên được xác nhận ở đâu? |

Không lấy phần tử đầu của C rồi coi như nó có mức ưu tiên cao nhất. Nếu muốn chọn một hoặc có thứ tự, phải mô tả đúng kết quả và policy tương ứng.

Một danh sách phát hiện khác một cấp được chọn. Nếu nghiệp vụ cần nhiều lý do cần xử lý, không ép chúng thành một kết quả chỉ vì màn hình hiện có một ô. Ngược lại, bảng chọn một cấp không nên trả cả trưởng bộ phận và giám đốc để người sau tự đoán.

## 7. Collect có phép tổng hợp

Các dạng tổng hợp thường gặp:

| Ký hiệu | Ý nghĩa |
|---|---|
| C+ | Tổng các đầu ra |
| C< | Giá trị nhỏ nhất |
| C> | Giá trị lớn nhất |
| C# | Số lượng đầu ra |

Phép tổng hợp Collect không được định nghĩa cho kết quả nhiều cột; cần thiết kế phù hợp hoặc xử lý danh sách ở phần khác khi cần. [OMG DMN, phần Collect operators và compound outputs](https://www.omg.org/spec/DMN/1.5/PDF#page=81).

Cần hỏi mỗi giá trị đại diện cho gì, có cùng đơn vị và có được cộng cùng nhau không. C# đếm đầu ra khớp trong lần đánh giá bảng, không tự đếm yêu cầu nghiệp vụ duy nhất hoặc khử trùng bản tin. C+ không tự biết hai kết quả có cùng nguyên nhân để tránh cộng trùng.

Ví dụ tổng điểm giả lập chỉ có ý nghĩa nếu mỗi quy tắc đóng góp một phần điểm được phép cộng. Không dùng C+ để cộng các mức ưu tiên dạng 1/2/3 rồi coi tổng là thẩm quyền hoặc mức rủi ro đã được xác nhận.

## 8. Cùng bộ quy tắc, policy khác cho kết quả khác

### Dữ liệu hư cấu độc lập

Có ba cờ A/B/C và ba quy tắc đóng góp một giá trị minh họa. Đây không phải chính sách duyệt hoặc chấm nhà cung cấp.

| Thứ tự | Điều kiện | Đầu ra số |
|---|---|---:|
| 1 | Cờ A đúng | 2 |
| 2 | Cờ B đúng | 3 |
| 3 | Cờ C đúng | 2 |

Giả sử cả ba cờ đều đúng. Nếu cần ưu tiên đầu ra cho P/O, bài tập quy định thứ tự `[2, 3]`, nghĩa 2 ưu tiên trước 3.

| Policy | Kết quả/đánh giá cho dữ kiện này |
|---|---|
| U | Không đáp ứng policy vì ba dòng cùng khớp |
| A | Không đáp ứng vì các đầu ra không đều bằng nhau |
| F | 2 từ dòng 1 |
| P | 2 theo danh sách ưu tiên, không phải chọn số lớn nhất |
| C | Danh sách có hai giá trị 2 và một giá trị 3, không dùng thứ tự làm cam kết |
| R | `[2, 3, 2]` theo thứ tự dòng |
| O | `[2, 2, 3]` theo ưu tiên đã cho |
| C+ | 2+3+2 = 7 |
| C< | 2 |
| C> | 3 |
| C# | 3 đầu ra, không phải 2 giá trị phân biệt |

Nếu chỉ A/C đúng, hai dòng 1/3 cùng cho 2: A có thể phù hợp với một cột đầu ra này, trong khi U vẫn không cho phép hai dòng cùng khớp. Nếu đổi dòng 2 lên đầu khi cả ba đúng, F cho 3 và R đổi danh sách; P/O vẫn dựa danh sách ưu tiên đầu ra.

Kết quả số 7 không tự là một kết quả nghiệp vụ hợp lệ. Nó chỉ minh họa phép tổng hợp; cần chính sách điểm có căn cứ trước khi dùng trong quyết định thực tế.

## 9. Chọn policy cho quy trình phiếu

### Căn cứ và điều kiện trước

Quy tắc giả lập được cung cấp:

1. Kiểm tra tiền là số nguyên dương trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước chọn cấp.
3. Hợp lệ, đủ chứng từ dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc.
4. Đo chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng.

Đối với câu hỏi “lượt đủ điều kiện thuộc cấp nào?”, U phù hợp với hai phần miền rời nhau. Không cần ưu tiên giám đốc theo P hoặc dựa vị trí dòng theo F. Đầu ra là một cấp, nên C/R/O không phù hợp với ý nghĩa chọn cả danh sách cấp trong bài.

### Trình tự vẫn phải được bảo đảm

Có thể mô tả process:

```text
Kiểm tra tiền trước
  → Nếu hợp lệ: kiểm tra chứng từ
      Thiếu: trả bổ sung trước chọn cấp
      Chưa xác minh: chưa đủ căn cứ chọn cấp
      Đủ: dùng bảng cấp U với <20 triệu / >=20 triệu
```

Đây là mô tả logic, chưa phải sơ đồ thực thi. Với tiền sai hoặc chưa xác minh, hành vi cụ thể còn cần xác nhận; không tạo cấp mặc định.

Đặt một dòng “tiền sai” đầu bảng F không tự chứng minh việc xác minh chứng từ bên ngoài chưa được thực hiện trước đó. Policy quy định cách chọn kết quả của bảng; BPMN/cách gọi quyết định cần bảo vệ thứ tự công việc.

## 10. Không sửa sai nghiệp vụ bằng đổi policy

Một bảng nháp có:

| Số tiền trong miền đủ điều kiện | Cấp |
|---|---|
| ≤20.000.000 | Trưởng bộ phận |
| ≥20.000.000 | Giám đốc |

Tại đúng 20 triệu, cả hai dòng khớp và khác cấp. Cách xử lý đúng là đối chiếu căn cứ: trưởng bộ phận phải là dưới 20 triệu, giám đốc từ 20 triệu.

Các cách không đủ:

- Đổi U thành F rồi đặt dòng mong muốn lên trước.
- Đổi sang A dù kết quả hai dòng khác nhau.
- Đổi sang P và tự tuyên bố cấp cao hơn ưu tiên.
- Đổi sang C để trả cả hai cấp cho bước sau chọn tay.

Những cách đó thay ý nghĩa xử lý khớp, không làm điều kiện trở nên đúng với quy tắc đã cho.

Một bảng dùng `<=20`/`>20` lại có thể chỉ khớp một dòng nhưng vẫn sai mốc. Vì vậy chọn U không thay thế ca kiểm chứng nghiệp vụ.

## 11. Phân biệt tổng hợp đầu ra với khử trùng nghiệp vụ

### Hoàn tiền độc lập

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả định hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác.

Tổng hoàn duy nhất là 500.000 đồng, còn 400.000 đồng. Nếu một phép tính nhận cả ba bản ghi như ba khoản hoàn thì có thể cộng thành 700.000 đồng, sai đơn vị nghiệp vụ.

Hit policy không tự sửa tập đầu vào hoặc nhận diện bản gửi lại theo mã yêu cầu. Cần định nghĩa yêu cầu duy nhất, bản ghi đã xử lý và dữ liệu hợp lệ trước phép tổng hợp tương ứng. Hai yêu cầu cùng một đơn hàng không tự trùng; cùng số tiền cũng chưa đủ chứng minh cùng yêu cầu.

### API giao hàng độc lập

Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Đối soát theo mã vận đơn + mã sự kiện. Cùng cặp khóa gửi lại không tự thành một sự kiện nghiệp vụ mới; cùng khóa khác nội dung cần đối soát.

C# trong một bảng đếm các đầu ra khớp của bảng, không tự đếm số sự kiện duy nhất trong hệ thống. Không lấy thứ tự của Collect hoặc thứ tự nhận event làm thứ tự trạng thái nghiệp vụ. Mã event không tự là số thứ tự thời gian, và thiếu bản tin chưa chứng minh hoạt động không xảy ra.

Hai ví dụ không được cộng vào mẫu số sai cấp của quy trình phiếu.

## 12. Cây câu hỏi để lựa chọn có căn cứ

Có thể đi theo chuỗi sau:

1. **Nghiệp vụ chỉ cần một kết quả?** Nếu có, xác định quy tắc phải loại trừ nhau hay được phép cùng khớp.
2. **Phải loại trừ nhau?** Xem U và kiểm tra riêng bao phủ/ca biên.
3. **Được cùng khớp nhưng phải cùng kết quả?** Xem A, kiểm tra mọi cột output thật sự.
4. **Được cùng khớp, khác kết quả và có ưu tiên đầu ra?** Xem P với danh sách ưu tiên có căn cứ.
5. **Có thứ tự quy tắc thực sự được nghiệp vụ xác định?** Có thể xem F, giữ thứ tự như một phần logic và kiểm chứng ảnh hưởng khi đổi dòng.
6. **Cần toàn bộ kết quả?** Xem C/R/O theo ý nghĩa thứ tự.
7. **Cần một phép tổng hợp?** Xem C với toán tử phù hợp, cùng đơn vị và điều kiện không cộng trùng.

Nếu không trả lời được về đầu ra hoặc ưu tiên, cần làm rõ câu hỏi nghiệp vụ trước. Không chọn policy chỉ vì công cụ mặc định hoặc vì nó làm mất thông báo lỗi.

Khi triển khai, cần xác minh công cụ/engine được chọn hỗ trợ policy, kiểu kết quả và hành vi liên quan trong phạm vi yêu cầu. Không suy mọi công cụ đều thực thi mọi lựa chọn giống nhau chỉ vì có màn hình bảng quyết định.

## 13. Bài thực hành phần A: policy và bộ quy tắc điểm

### Đề bài

Dùng ba cờ và đầu ra 2/3/2 tại phần 8, ưu tiên đầu ra `[2,3]`. Trả lời:

1. Khi cả ba cờ đúng, tính F/P/C+/C</C>/C# và danh sách R/O.
2. Vì sao A không phù hợp khi cả ba đúng nhưng có thể phù hợp khi chỉ A/C đúng?
3. Vì sao U vẫn không phù hợp khi hai dòng cùng cho 2?
4. Nếu đưa dòng cho 3 lên trước, policy nào trong ví dụ thay kết quả/thứ tự và policy nào không dựa thứ tự dòng?
5. Có được hiểu 2 ưu tiên trước 3 là chọn số lớn nhất không?
6. Nếu thêm cột output lý do khác nhau cho hai dòng cùng 2, cần xem lại A thế nào?

### Gợi ý tự đối chiếu

Cả ba đúng: F=2; P=2 theo ưu tiên; C+=7; C<=2; C>=3; C#=3. Ở đây cách viết “C<=2” nghĩa kết quả của policy C< là 2, không phải một biểu thức so sánh FEEL. R trả `[2,3,2]`; O trả `[2,2,3]`. C không cam kết thứ tự.

A đòi đầu ra khớp đều bằng nhau, nên 2/3/2 không đáp ứng; chỉ hai dòng 2 thì có thể đáp ứng với một cột này. U đòi tối đa một dòng khớp, không phụ thuộc việc kết quả bằng nhau. Đổi thứ tự ảnh hưởng F/R; P/O dựa ưu tiên đầu ra trong ví dụ. C không có thứ tự bảo đảm, các phép tổng hợp dùng các đầu ra nên không đổi chỉ vì đổi dòng.

Nếu lý do là output thực và khác nhau, toàn bộ kết quả không còn bằng nhau nên A cần được đánh giá lại. Nếu chỉ là annotation thì phải phân biệt rõ khỏi dữ liệu trả về.

## 14. Bài thực hành phần B: bảng cấp và dữ liệu thực thi

### Đề bài

Chọn policy cho bảng cấp theo căn cứ bài và kiểm chứng 0 đồng, số dương không nguyên, 19.999.999 đủ, 20 triệu đủ và 25 triệu thiếu. Giải thích miền gọi bảng và vì sao F không thay thứ tự kiểm tra tiền/chứng từ.

Tập độc lập giả lập có sáu lượt khác nhau. Số tiền có đơn vị đồng; các thời điểm cùng ngày và múi giờ; mốc chốt 10:00. Dữ liệu điều kiện và lần phân công đầu tiên được giả định đầy đủ; dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| H01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| H02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| H03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| H04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| H05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| H06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |

Không có mốc đúng cấp bắt đầu sau chuyển lại của H02. Bảng chưa có ai đã duyệt cuối cùng.

Tính tỷ lệ sai cấp lần đầu trên các lượt hợp lệ, đủ chứng từ có phân công đầu tiên; tính chờ trung bình hoàn tất và tuổi chờ mở H06. Nêu vì sao đầu ra U của mô hình không tự sửa cấp thực tế hoặc tạo dấu thời gian.

### Gợi ý tự đối chiếu

U phù hợp bảng cấp trong miền nguyên dương, đủ chứng từ với `<20 triệu`/`>=20 triệu`. 0 hoặc số dương không nguyên không vào chọn cấp; 19.999.999 đủ tới trưởng bộ phận; đúng 20 triệu đủ tới giám đốc; 25 triệu thiếu trả trước chọn cấp. Hành vi cụ thể cho tiền sai/chưa xác minh, danh mục chứng từ và quyền duyệt thay chưa được cung cấp. Không tự tạo mặc định hoặc ngoại lệ.

H01/H02/H05/H06 là bốn lượt đủ điều kiện đã phân công; H02 sai, tỷ lệ 1/4 = 25%. Sửa sau không xóa sai lần đầu; H03/H04 không thuộc mẫu số này.

Chờ sau phân công bằng lúc người nhận cùng lần bắt đầu trừ lúc phân công. Ba chờ hoàn tất là 10,20,30 phút, trung bình 20 phút. H06 có tuổi chờ mở 40 phút tại 10:00, báo riêng; không điền 0 hoặc đưa 40 vào trung bình như đã bắt đầu. Chưa có SLA để kết luận vi phạm thời hạn, chưa có mốc tới đúng cấp sau chuyển để đo chỉ số đó cho H02.

Policy cho cách diễn giải kết quả bảng; dữ liệu thực thi vẫn phải được lấy/giữ và đối soát. Một mô hình đúng không biến lịch sử sai thành đúng hoặc cho biết ai đã duyệt cuối cùng.

## 15. Ghi lý do chọn policy cùng với bảng

Một bản mô tả nên giữ:

- Câu hỏi, miền áp dụng và kiểu đầu ra.
- Số dòng được phép khớp và ý nghĩa khi cùng khớp.
- Lý do chọn U/A/F/P/C/R/O hoặc toán tử tổng hợp.
- Căn cứ thứ tự/ưu tiên nếu có, không chỉ thứ tự do người vẽ tiện đặt.
- Ca không khớp, một khớp, nhiều khớp và các biên liên quan.
- Cách phân biệt output, annotation và dữ liệu thực thi.
- Công cụ/phiên bản được kiểm chứng khi triển khai, cùng phần chưa có bằng chứng.

Khi đổi policy, đó có thể là đổi ý nghĩa quyết định chứ không chỉ đổi một ký tự. Cần xem lại hợp đồng kết quả, ca và nơi sử dụng. Khi chỉ sửa điều kiện, vẫn cần kiểm chứng rằng số dòng khớp và kết quả còn phù hợp policy.

Hit policy có ích khi nó diễn đạt đúng cách nghiệp vụ muốn hiểu các quy tắc cùng áp dụng. Chọn từ ý nghĩa kết quả, giữ miền rõ và kiểm chứng ca chồng lấn giúp BA tránh dùng policy như một cách che lỗi trong bảng.