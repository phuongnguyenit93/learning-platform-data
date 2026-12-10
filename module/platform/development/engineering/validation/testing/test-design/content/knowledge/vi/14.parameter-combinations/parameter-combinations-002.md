# Chọn yếu tố, giá trị và mức trừu tượng phù hợp

Một chức năng thường nhận nhiều tham số cùng lúc. Kết quả có thể phụ thuộc vào vai trò người dùng, trạng thái tài khoản, loại sản phẩm, khu vực, phương thức thanh toán, cấu hình hoặc dữ liệu đã tồn tại. Nếu kiểm tra từng tham số riêng lẻ, nhóm có thể bỏ sót lỗi chỉ xuất hiện khi hai hoặc nhiều yếu tố kết hợp. Nếu kiểm tra mọi giá trị có thể, số trường hợp lại tăng nhanh và khó duy trì.

Thiết kế kiểm thử kết hợp tham số (*combinatorial testing*) giải quyết vấn đề này bằng cách chọn một tập yếu tố, xác định các giá trị đại diện cho từng yếu tố, rồi tạo những tổ hợp có mục tiêu bao phủ rõ ràng. Chất lượng của tập kiểm thử phụ thuộc vào việc chọn đúng **yếu tố cần kiểm tra, giá trị có ý nghĩa và mức trừu tượng phù hợp**. Thuật toán sinh tổ hợp không thể sửa một mô hình tham số thiếu hoặc sai.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, việc lựa chọn này cần gắn với yêu cầu, quy tắc nghiệp vụ, phân lớp tương đương, giá trị biên và rủi ro. Mỗi tổ hợp cuối cùng phải trở thành test case có dữ liệu, kỳ vọng và liên kết truy vết rõ ràng.

## 1. Phân biệt yếu tố, giá trị và tổ hợp

Trong một mô hình kiểm thử kết hợp, các khái niệm cơ bản là:

- **Yếu tố (*factor*):** một biến đầu vào hoặc điều kiện có thể ảnh hưởng đến hành vi đang kiểm tra.
- **Giá trị (*value/level*):** một lựa chọn hoặc lớp đại diện mà yếu tố có thể nhận.
- **Tổ hợp (*combination*):** một bộ gồm một giá trị được chọn cho mỗi yếu tố trong phạm vi của test case.
- **Ràng buộc (*constraint*):** quy tắc xác định tổ hợp nào hợp lệ, không thể xảy ra hoặc không cần thực thi.
- **Mục tiêu bao phủ (*coverage criterion*):** mức độ tương tác cần được kiểm tra, chẳng hạn mọi giá trị, mọi cặp giá trị hoặc mọi bộ ba giá trị giữa các yếu tố.

Ví dụ, khi kiểm tra API tìm kiếm sản phẩm, các yếu tố có thể gồm:

| Yếu tố | Giá trị minh họa |
|---|---|
| Ngôn ngữ | Tiếng Việt, tiếng Anh |
| Cách sắp xếp | Mức độ phù hợp, giá tăng dần |
| Kích thước trang | 10 kết quả, 50 kết quả |

Một tổ hợp là: tiếng Việt + sắp xếp theo mức độ phù hợp + 10 kết quả. Một test case cụ thể sẽ bổ sung từ khóa, dữ liệu nền, bước gọi API và kết quả mong đợi.

Không nên nhầm yếu tố với mọi trường trong request. Một trường chỉ cần trở thành yếu tố nếu nó có thể làm thay đổi hành vi cần kiểm tra hoặc có rủi ro đáng kể. Những trường định danh chỉ dùng để tìm bản ghi có thể là dữ liệu chuẩn bị, không nhất thiết là một chiều tổ hợp.

## 2. Chọn yếu tố theo hành vi và rủi ro

Điểm khởi đầu không phải là liệt kê toàn bộ tham số kỹ thuật. Hãy đọc yêu cầu và hỏi yếu tố nào có thể làm thay đổi quyết định, kết quả, trạng thái hoặc tác động nghiệp vụ.

### Nguồn để tìm yếu tố

- Yêu cầu chức năng và tiêu chí chấp nhận.
- Quy tắc nghiệp vụ và bảng quyết định.
- Hợp đồng API, giao diện hoặc thông điệp tích hợp.
- Mô hình trạng thái và sự kiện.
- Phân lớp tương đương và phân tích giá trị biên.
- Lịch sử lỗi, thay đổi gần đây và phản hồi vận hành.
- Phụ thuộc bên ngoài, cấu hình và quyền truy cập.

Ví dụ, quy tắc tính phí giao hàng có thể phụ thuộc vào khu vực, khối lượng, tốc độ giao, hạng thành viên và phương thức thanh toán. Các yếu tố này có thể làm thay đổi phí hoặc việc chấp nhận yêu cầu nên có lý do để được xem xét.

### Tiêu chí giữ một yếu tố trong mô hình

Một yếu tố đáng được đưa vào khi có ít nhất một căn cứ rõ ràng:

1. Nó làm thay đổi kết quả nghiệp vụ hoặc nhánh quyết định.
2. Nó có quy tắc riêng, miền dữ liệu riêng hoặc điều kiện biên riêng.
3. Nó tương tác với yếu tố khác theo yêu cầu hoặc kiến trúc.
4. Lỗi ở nó có tác động cao, dù xác suất xảy ra thấp.
5. Nó thay đổi thường xuyên hoặc từng gây lỗi.
6. Nó là một phần của hợp đồng mà hệ thống phải hỗ trợ.

Không cần đưa một yếu tố vào chỉ vì nó xuất hiện trong payload. Nếu `request_id` chỉ dùng để truy vết và không ảnh hưởng logic, có thể giữ nó như dữ liệu thực thi. Nếu định dạng `request_id` có quy tắc xác thực, khi đó định dạng hoặc lớp giá trị của nó có thể trở thành yếu tố riêng.

### Xếp hạng yếu tố theo rủi ro

Khi có quá nhiều yếu tố, hãy ưu tiên theo:

- **Tác động:** sai kết quả có ảnh hưởng tiền, quyền, dữ liệu, an toàn hoặc hoạt động không?
- **Khả năng xảy ra:** yếu tố có nhiều giá trị, nhiều nhánh hoặc phụ thuộc bên ngoài không?
- **Tương tác:** có lý do tin rằng yếu tố này kết hợp với yếu tố khác tạo lỗi không?
- **Khả năng phát hiện:** lỗi có thể bị bỏ sót hoặc chỉ xuất hiện sau nhiều bước không?
- **Tính thay đổi:** yếu tố có vừa được sửa, cấu hình lại hoặc tích hợp mới không?

Có thể dùng thang điểm đơn giản để sắp thứ tự thảo luận, nhưng điểm số không thay thế quyết định chuyên môn. Các yếu tố liên quan đến phân quyền, tiền, dữ liệu không thể khôi phục hoặc giới hạn tài nguyên thường cần được xem xét sâu hơn.

## 3. Chọn giá trị cho từng yếu tố

Sau khi xác định yếu tố, cần chọn các giá trị đại diện. Giá trị không nên được lấy tùy tiện hoặc chỉ lấy các ví dụ thuận tiện. Hãy dùng phân lớp tương đương và giá trị biên để chọn những nhóm có hành vi khác nhau.

### Dùng phân lớp tương đương

Nếu nhiều giá trị được xử lý theo cùng một quy tắc, hãy gom chúng thành một lớp và chọn đại diện. Ví dụ, khối lượng kiện hàng có thể chia thành:

- Lớp hợp lệ nhẹ: lớn hơn 0 và không vượt 1 kg.
- Lớp hợp lệ trung bình: trên 1 kg đến 5 kg.
- Lớp hợp lệ nặng: trên 5 kg đến giới hạn cho phép.
- Lớp không hợp lệ: bằng 0, âm hoặc vượt giới hạn.

Giá trị đại diện có thể là một điểm nằm trong lớp; giá trị biên được chọn bổ sung nếu mục tiêu cần kiểm tra giới hạn. Không nên đưa hàng trăm giá trị gần giống nhau vào mô hình nếu chúng không tạo ra hành vi khác biệt.

### Dùng giá trị biên

Với một ngưỡng (b), các giá trị ngay dưới, tại và ngay trên biên thường có khả năng phát hiện lỗi so sánh:

\[
b-\delta,\quad b,\quad b+\delta
\]

Trong đó `δ` là bước nhỏ nhất phù hợp với kiểu dữ liệu và đơn vị. Nếu mức giao hàng miễn phí bắt đầu từ 500.000 đồng, có thể chọn 499.999, 500.000 và 500.001 đồng. Nếu chỉ chọn một giá trị ở giữa lớp, lỗi dùng `<` thay vì `<=` có thể bị bỏ sót.

### Chọn giá trị đặc biệt có ý nghĩa

Tùy kiểu dữ liệu, cần xem xét:

- Giá trị rỗng, thiếu trường, `null` và giá trị mặc định.
- Giá trị 0, âm, nhỏ nhất và lớn nhất.
- Chuỗi có khoảng trắng, chữ hoa/thường, ký tự đặc biệt hoặc Unicode.
- Trạng thái đầu tiên, trạng thái kết thúc và trạng thái ít gặp.
- Cấu hình bật/tắt, quyền thấp nhất/cao nhất và vai trò đặc biệt.
- Giá trị được tạo từ hệ thống ngoài hoặc được chuẩn hóa trước khi xử lý.

Chỉ đưa giá trị vào nếu nó thuộc miền nhận đầu vào hoặc cần xác minh rằng hệ thống từ chối nó. Nếu một trường không thể nhận `null` theo schema, việc kiểm tra `null` có thể thuộc test xác thực schema hoặc lớp tích hợp khác, không nhất thiết nằm trong mọi tổ hợp nghiệp vụ.

## 4. Chọn mức trừu tượng phù hợp

Mức trừu tượng xác định mức chi tiết mà yếu tố và giá trị được mô tả. Nếu quá thấp, mô hình có quá nhiều giá trị kỹ thuật và số tổ hợp phình to. Nếu quá cao, những khác biệt nghiệp vụ quan trọng bị gộp lại và lỗi có thể bị che giấu.

### Mức nghiệp vụ

Mô tả yếu tố theo quy tắc người dùng hoặc nghiệp vụ quan tâm, ví dụ:

- Thành viên / không phải thành viên.
- Khu vực giao hàng hỗ trợ / không hỗ trợ.
- Đơn hàng dưới ngưỡng / đạt ngưỡng / vượt ngưỡng.
- Tài khoản hoạt động / bị khóa.

Mức này dễ trao đổi với bên nghiệp vụ và phù hợp khi mục tiêu là kiểm tra quyết định nghiệp vụ.

### Mức dữ liệu

Mô tả lớp dữ liệu hoặc miền giá trị, ví dụ:

- Khối lượng từ 0 đến 1 kg, trên 1 đến 5 kg, trên 5 kg.
- Chuỗi rỗng, chuỗi đúng định dạng, chuỗi sai định dạng.
- Ngày trước hạn, đúng hạn, sau hạn.

Mức này phù hợp khi kiểm tra xác thực, tính toán, phân lớp tương đương và giá trị biên.

### Mức giao diện hoặc hợp đồng

Mô tả tham số theo request, response, cấu hình hoặc giao thức, ví dụ:

- `delivery_mode = STANDARD | EXPRESS`.
- `page_size = 10 | 50 | 100`.
- Header `Accept-Language` có giá trị được hỗ trợ.

Mức này phù hợp với kiểm thử API, tích hợp và xác minh hợp đồng.

### Mức triển khai

Mô tả chi tiết nội bộ như tên cờ cấu hình, loại cache, chiến lược retry hoặc lựa chọn worker. Chỉ dùng mức này khi mục tiêu kiểm thử là hành vi kỹ thuật được cam kết hoặc một rủi ro kỹ thuật cụ thể.

Không nên đưa tên lớp, hàm hoặc bảng dữ liệu nội bộ vào test case nghiệp vụ nếu thay đổi triển khai không làm thay đổi hợp đồng hành vi. Test ở mức triển khai có ích cho kiểm thử thành phần và chẩn đoán, nhưng có thể làm test nghiệp vụ dễ hỏng khi refactor.

### Chọn mức trừu tượng theo câu hỏi kiểm thử

| Câu hỏi | Mức trừu tượng phù hợp |
|---|---|
| Chính sách có áp dụng cho thành viên không? | Nghiệp vụ |
| Phí thay đổi thế nào quanh ngưỡng khối lượng? | Dữ liệu và giá trị biên |
| API chấp nhận giá trị enum nào? | Hợp đồng |
| Bộ xử lý retry có xử lý cùng message hai lần không? | Triển khai/tích hợp |
| Người dùng có hoàn tất được hành trình đặt hàng không? | Nghiệp vụ, có thể thực thi E2E |

Một mô hình có thể có nhiều tầng. Ví dụ, yếu tố nghiệp vụ `delivery_weight_class` được ánh xạ sang giá trị cụ thể `0.99 kg`, `1.00 kg` hoặc `1.01 kg` trong test case thực thi.

## 5. Không gộp những giá trị có kết quả khác nhau

Một lớp hoặc giá trị quá rộng có thể che giấu khác biệt quan trọng. Ví dụ, gộp mọi phương thức thanh toán vào một giá trị `ONLINE` có thể bỏ qua việc thẻ ngân hàng, ví điện tử và chuyển khoản có các trạng thái xử lý, thời gian xác nhận và chính sách hoàn tiền khác nhau.

Hãy tách một yếu tố khi:

- Các giá trị tạo ra nhánh hoặc kết quả nghiệp vụ khác nhau.
- Có guard hoặc quy tắc riêng.
- Có hợp đồng tích hợp khác nhau.
- Lỗi ở một giá trị có tác động hoặc cách phục hồi riêng.
- Các giá trị không thể được đại diện an toàn bởi cùng một test case.

Ngược lại, không cần tách mọi biến thể kỹ thuật nếu chúng được xử lý qua cùng một hợp đồng và không tạo rủi ro khác biệt trong phạm vi kiểm thử. Việc gom nhóm cần có căn cứ từ hành vi, không chỉ từ tên gọi gần giống nhau.

### Ví dụ về việc tách giá trị

| Mô hình quá rộng | Mô hình phù hợp hơn | Lý do |
|---|---|---|
| Thanh toán trực tuyến | Thẻ, ví điện tử, chuyển khoản | Quy trình xác nhận và hoàn tiền có thể khác |
| Người dùng hợp lệ | Tài khoản hoạt động, đã xác minh, có quyền | Mỗi điều kiện có thể làm thay đổi quyết định |
| Ngày hợp lệ | Trước hạn, đúng hạn, sau hạn | Cần kiểm tra biên thời gian |
| Sản phẩm | Có hàng, sắp hết hàng, hết hàng, ngừng bán | Tác động đến giữ hàng và đặt hàng khác nhau |

Nếu mục tiêu chỉ là xác minh một quy tắc độc lập với phương thức thanh toán, có thể dùng một phương thức đại diện. Nhưng nếu mục tiêu là tương tác giữa phương thức thanh toán và trạng thái đơn hàng, cần tách giá trị để kiểm tra những khác biệt đó.

## 6. Phân biệt yếu tố độc lập, phụ thuộc và ràng buộc

Không phải mọi kết hợp giữa các giá trị đều có thể xảy ra. Ví dụ, phương thức giao nhanh có thể không hỗ trợ ở khu vực xa; gói thành viên cao cấp có thể chỉ dành cho tài khoản đã xác minh; một trạng thái đơn hàng chỉ xuất hiện sau một sự kiện nhất định.

Hãy phân loại quan hệ giữa các yếu tố:

- **Độc lập:** mỗi yếu tố có thể nhận các giá trị đã chọn mà không giới hạn yếu tố khác.
- **Phụ thuộc:** giá trị của yếu tố này làm thay đổi miền giá trị hợp lệ hoặc cách hiểu của yếu tố khác.
- **Loại trừ:** một số giá trị không thể cùng xuất hiện.
- **Điều kiện kích hoạt:** một yếu tố chỉ có ý nghĩa khi yếu tố khác ở một giá trị nhất định.
- **Giá trị dẫn xuất:** giá trị được tính từ các yếu tố khác, không phải đầu vào độc lập.

Ví dụ, tổng phí có thể được tính từ khu vực, khối lượng và tốc độ giao. `shipping_fee` là kết quả dẫn xuất, không nên coi nó là một yếu tố đầu vào độc lập nếu test đang xác minh công thức tính phí. Nếu đưa cả các yếu tố đầu vào và kết quả dẫn xuất vào mô hình như những biến độc lập, có thể tạo tổ hợp mâu thuẫn.

### Ghi ràng buộc một cách rõ ràng

Ví dụ cho dịch vụ giao hàng:

- `EXPRESS` chỉ hỗ trợ ở khu vực `URBAN`.
- Khối lượng trên 5 kg không hỗ trợ `EXPRESS`.
- Khu vực `UNSUPPORTED` không có phương thức giao nào hợp lệ.

Có thể mô tả bằng điều kiện:

```text
IF delivery_mode = EXPRESS THEN region = URBAN
IF delivery_mode = EXPRESS THEN weight_class != OVER_5KG
IF region = UNSUPPORTED THEN delivery_mode is not selectable
```

Tổ hợp vi phạm ràng buộc không phải là một ca kiểm thử hợp lệ của luồng tính phí. Tuy nhiên, nếu API có thể nhận trực tiếp tổ hợp đó, cần có test xác thực riêng để chứng minh hệ thống từ chối đúng. Phải phân biệt “không thể tạo trong giao diện” với “không thể gửi tới API”.

### Ràng buộc không được dùng để che giấu lỗi

Không nên đánh dấu một tổ hợp là không hợp lệ chỉ vì hệ thống hiện tại không hỗ trợ nó, nếu yêu cầu thực tế nói rằng tổ hợp đó phải được hỗ trợ. Ràng buộc phải đến từ quy tắc nghiệp vụ, hợp đồng hoặc giới hạn đã được xác nhận. Nếu chưa rõ, ghi câu hỏi cần quyết định thay vì tự loại tổ hợp khỏi phạm vi.

## 7. Tính số tổ hợp và hiểu sự bùng nổ kết hợp

Nếu có (k) yếu tố và yếu tố thứ (i) có (v_i) giá trị, số tổ hợp toàn phần trước khi áp dụng ràng buộc là:

\[
N = \prod_{i=1}^{k} v_i
\]

Ví dụ, 5 yếu tố có lần lượt 3, 4, 2, 3 và 2 giá trị tạo ra:

\[
3 \times 4 \times 2 \times 3 \times 2 = 144
\]

144 tổ hợp có thể chưa quá lớn, nhưng nếu thêm nhiều yếu tố, số lượng tăng rất nhanh. Với 10 yếu tố nhị phân, đã có 1.024 tổ hợp toàn phần.

Ràng buộc có thể làm giảm số tổ hợp hợp lệ, nhưng cũng có thể làm việc sinh tổ hợp khó hơn. Không nên chỉ nhìn tổng số mà quyết định bỏ bớt yếu tố. Hãy xem yếu tố nào thực sự ảnh hưởng đến hành vi và mức bao phủ nào cần thiết.

## 8. Chọn mức bao phủ tổ hợp

Mức bao phủ cần được chọn theo giả thuyết về nơi lỗi có thể xuất hiện và mức rủi ro của chức năng.

### Bao phủ từng giá trị (*all-values coverage*)

Đảm bảo mỗi giá trị đã chọn của từng yếu tố xuất hiện ít nhất một lần. Mức này hữu ích để xác nhận mọi lớp có được thực thi, nhưng không bảo đảm mọi cặp giá trị đã kết hợp.

### Bao phủ cặp (*pairwise coverage*)

Đảm bảo với mọi cặp yếu tố, mọi cặp giá trị hợp lệ giữa chúng xuất hiện ít nhất một lần trong tập test. Kỹ thuật này dựa trên giả định rằng nhiều lỗi tương tác được kích hoạt bởi một hoặc hai yếu tố.

Ví dụ có ba yếu tố nhị phân:

- Ngôn ngữ: `VI`, `EN`.
- Sắp xếp: `RELEVANCE`, `PRICE`.
- Kích thước trang: `10`, `50`.

Toàn bộ có (2^3 = 8) tổ hợp. Một tập 4 trường hợp dưới đây bao phủ mọi cặp giá trị giữa từng cặp yếu tố:

| Test | Ngôn ngữ | Sắp xếp | Kích thước trang |
|---|---|---|---:|
| P-01 | VI | RELEVANCE | 10 |
| P-02 | VI | PRICE | 50 |
| P-03 | EN | RELEVANCE | 50 |
| P-04 | EN | PRICE | 10 |

Ví dụ này minh họa bao phủ cặp cho ba yếu tố độc lập có hai giá trị. Nó không chứng minh mọi lỗi ba chiều đều được phát hiện. Nếu lỗi chỉ xuất hiện khi `EN + PRICE + 50`, tập trên không có tổ hợp đó.

### Bao phủ bậc t (*t-wise coverage*)

Bao phủ bậc (t) đảm bảo mọi tổ hợp giá trị hợp lệ của mọi nhóm gồm (t) yếu tố đều xuất hiện ít nhất một lần.

- `t = 1`: bao phủ từng giá trị.
- `t = 2`: bao phủ cặp.
- `t = 3`: bao phủ bộ ba.
- `t = k`: tương đương bao phủ toàn bộ tổ hợp của `k` yếu tố, nếu không có ràng buộc.

Tăng `t` thường làm số test tăng. Chọn `t` dựa trên mức độ tương tác có thể gây lỗi, kiến trúc, lịch sử lỗi và tác động nghiệp vụ. Không nên mặc định pairwise đủ cho mọi tính năng.

### Bao phủ toàn bộ tổ hợp (*all-combinations*)

Kiểm tra mọi tổ hợp hợp lệ phù hợp khi:

- Số yếu tố và số giá trị nhỏ.
- Mỗi tổ hợp có ý nghĩa nghiệp vụ khác nhau.
- Tác động lỗi rất cao và cần bằng chứng đầy đủ.
- Yêu cầu hoặc quy định bắt buộc bao phủ toàn bộ.

Nếu số tổ hợp quá lớn, hãy kết hợp mức bao phủ có cấu trúc với kiểm thử rủi ro, thay vì tuyên bố đã bao phủ đầy đủ khi thực tế chỉ chọn một số trường hợp.

### Kiểm thử theo rủi ro và tổ hợp bắt buộc

Ngay cả khi dùng pairwise hoặc t-wise, có thể bổ sung các tổ hợp đặc biệt:

- Các giá trị biên xuất hiện cùng nhau.
- Tổ hợp có tác động tài chính hoặc quyền truy cập.
- Tổ hợp từng gây lỗi.
- Tổ hợp đi qua nhiều hệ thống ngoài.
- Tổ hợp liên quan đến trạng thái hiếm hoặc dữ liệu không thể khôi phục.
- Tổ hợp có điều kiện tương tác phức tạp.

Tập kiểm thử thực tế thường gồm các trường hợp theo tiêu chí bao phủ đã chọn cộng với các trường hợp rủi ro bắt buộc. Cần ghi rõ phần nào đến từ pairwise, phần nào được thêm theo rủi ro và phần nào bị loại vì ràng buộc.

## 9. Chọn yếu tố và giá trị qua ví dụ tính phí giao hàng

Giả sử dịch vụ báo giá giao hàng có quy tắc đã được xác nhận:

- Khu vực `URBAN` và `SUBURBAN` được hỗ trợ; `UNSUPPORTED` không được giao.
- Khối lượng được chia thành `LIGHT` (đến 1 kg), `MEDIUM` (trên 1 đến 5 kg) và `HEAVY` (trên 5 đến 20 kg).
- `STANDARD` được hỗ trợ cho mọi khối lượng trong khu vực được hỗ trợ.
- `EXPRESS` chỉ hỗ trợ tại `URBAN` và khối lượng không quá 5 kg.
- Thành viên `MEMBER` được giảm phí theo chính sách; `REGULAR` không có giảm phí thành viên.

Đây là các quy tắc giả định cho ví dụ. Mức phí, ngưỡng và cách làm tròn thực tế phải lấy từ yêu cầu đã phê duyệt.

### Chọn yếu tố

| Yếu tố | Giá trị được chọn | Vì sao cần có |
|---|---|---|
| Khu vực | `URBAN`, `SUBURBAN`, `UNSUPPORTED` | Thay đổi khả năng phục vụ và phí |
| Nhóm khối lượng | `LIGHT`, `MEDIUM`, `HEAVY`, ngoài giới hạn | Thay đổi bậc phí và điều kiện giao nhanh |
| Tốc độ giao | `STANDARD`, `EXPRESS` | Có điều kiện hỗ trợ và phụ phí khác nhau |
| Hạng khách hàng | `REGULAR`, `MEMBER` | Có thể thay đổi giảm phí |

Không đưa `shipping_fee` vào làm yếu tố vì đó là kết quả cần kiểm tra. `order_id` cũng không phải yếu tố nghiệp vụ nếu chỉ dùng để truy vết.

### Chọn giá trị đại diện và biên

| Yếu tố | Lớp / giá trị | Dữ liệu cụ thể gợi ý |
|---|---|---|
| Khu vực | `URBAN` | Mã khu vực đô thị được hỗ trợ |
| Khu vực | `SUBURBAN` | Mã khu vực ngoại thành được hỗ trợ |
| Khu vực | `UNSUPPORTED` | Mã khu vực không phục vụ |
| Khối lượng | `LIGHT` | 0,5 kg; thêm 1,00 kg để kiểm tra biên |
| Khối lượng | `MEDIUM` | 3 kg; thêm 1,01 kg và 5,00 kg quanh biên |
| Khối lượng | `HEAVY` | 10 kg; thêm 5,01 kg và 20,00 kg |
| Khối lượng | Ngoài giới hạn | 0 kg, số âm hoặc trên 20 kg theo hợp đồng |
| Tốc độ giao | `STANDARD` | Giá trị enum `STANDARD` |
| Tốc độ giao | `EXPRESS` | Giá trị enum `EXPRESS` |
| Hạng khách hàng | `REGULAR` | Tài khoản thông thường |
| Hạng khách hàng | `MEMBER` | Tài khoản thành viên đang hiệu lực |

Các giá trị lớp là mức trừu tượng cho mô hình tổ hợp. Dữ liệu thực thi sẽ chọn các số cụ thể, tài khoản và mã khu vực. Có thể cần thêm test riêng cho ngày hết hạn thành viên hoặc biên khối lượng nếu chúng ảnh hưởng trực tiếp đến kết quả.

### Ghi ràng buộc

```text
IF region = UNSUPPORTED THEN no delivery_mode is valid
IF delivery_mode = EXPRESS THEN region = URBAN
IF delivery_mode = EXPRESS THEN weight_class IN {LIGHT, MEDIUM}
IF weight > 20 kg THEN quote is rejected
```

Những tổ hợp vi phạm ràng buộc cần được xử lý rõ. Nếu API nhận trực tiếp `EXPRESS + SUBURBAN`, tạo test xác thực từ chối. Nếu giao diện không cho chọn tổ hợp đó, kiểm thử giao diện có thể xác nhận lựa chọn bị vô hiệu hóa; hai test này kiểm tra các hợp đồng khác nhau.

### Chọn tập kiểm thử

Trước tiên, tạo các test bắt buộc cho quy tắc quan trọng:

| ID | Khu vực | Khối lượng | Tốc độ giao | Hạng khách | Mục tiêu |
|---|---|---:|---|---|---|
| SHIP-01 | URBAN | 1,00 kg | STANDARD | REGULAR | Biên trên lớp LIGHT |
| SHIP-02 | URBAN | 1,01 kg | STANDARD | MEMBER | Biên dưới lớp MEDIUM và giảm phí thành viên |
| SHIP-03 | URBAN | 5,00 kg | EXPRESS | REGULAR | Biên trên EXPRESS được hỗ trợ |
| SHIP-04 | URBAN | 5,01 kg | EXPRESS | MEMBER | Từ chối EXPRESS vượt giới hạn khối lượng |
| SHIP-05 | SUBURBAN | 3,00 kg | EXPRESS | REGULAR | Từ chối EXPRESS ở khu vực không hỗ trợ |
| SHIP-06 | UNSUPPORTED | 0,50 kg | STANDARD | MEMBER | Từ chối khu vực không hỗ trợ |
| SHIP-07 | URBAN | 10,00 kg | STANDARD | MEMBER | Kiểm tra lớp HEAVY và giảm phí |

Sau đó, tạo thêm tập pairwise hoặc t-wise cho các tổ hợp hợp lệ còn lại, nếu mục tiêu rủi ro yêu cầu. Không nên gọi bảy dòng trên là pairwise nếu chưa chứng minh mọi cặp giá trị đều xuất hiện. Đây là các trường hợp bắt buộc theo quy tắc và biên.

## 10. Khi nào nên dùng bảng quyết định thay cho tổ hợp tham số?

Combinatorial testing và bảng quyết định có liên quan nhưng không thay thế nhau.

- **Bảng quyết định** phù hợp khi cần diễn đạt chính xác các điều kiện và hành động nghiệp vụ, nhất là khi thứ tự ưu tiên hoặc tổ hợp điều kiện quyết định kết quả.
- **Kiểm thử kết hợp tham số** phù hợp khi có nhiều yếu tố và cần chọn một tập dữ liệu có mức bao phủ tương tác xác định.

Nếu chỉ có ba điều kiện boolean và mọi tổ hợp đều làm thay đổi hành động, bảng quyết định có thể là mô hình rõ nhất. Nếu có nhiều tham số như trình duyệt, locale, vai trò, kích thước trang và cấu hình, pairwise có thể giảm số lượng trường hợp trong khi vẫn bao phủ tương tác giữa các cặp.

Một quy trình thực tế có thể dùng bảng quyết định để xác định quy tắc, sau đó dùng mô hình tổ hợp để chọn dữ liệu đại diện cho các yếu tố có nhiều giá trị. Khi có ràng buộc hoặc tổ hợp không thể xảy ra, bảng quyết định giúp giải thích lý do loại bỏ.

## 11. Kiểm soát mức trừu tượng và số lượng yếu tố

### Không quá chi tiết

Nếu mỗi giá trị thô đều thành một level riêng, số tổ hợp tăng nhanh. Ví dụ, trường `country_code` có hàng trăm giá trị nhưng nghiệp vụ chỉ có ba chính sách: hỗ trợ tiêu chuẩn, hỗ trợ hạn chế và không hỗ trợ. Có thể dùng ba lớp nghiệp vụ cho mô hình tổ hợp, sau đó bổ sung test riêng cho các quốc gia đặc biệt có quy tắc khác.

### Không quá tổng quát

Nếu gộp mọi quốc gia thành `SUPPORTED`, có thể bỏ sót khác biệt về thuế, tiền tệ, kiểm soát dữ liệu hoặc nhà vận chuyển. Mức trừu tượng phải giữ lại mọi khác biệt có ảnh hưởng đến hành vi hoặc rủi ro.

### Tách mô hình lớn thành mô hình có mục tiêu

Không nhất thiết kết hợp mọi tham số của toàn hệ thống vào một bảng. Có thể tạo các mô hình nhỏ hơn:

- Mô hình tính phí: khu vực, khối lượng, tốc độ giao, hạng khách.
- Mô hình thanh toán: phương thức, trạng thái giao dịch, tiền tệ, số tiền.
- Mô hình quyền: vai trò, trạng thái tài khoản, quyền sở hữu đối tượng.

Sau đó chọn một số test tích hợp để xác minh tương tác giữa các mô hình. Cách này giữ rõ mục tiêu và giảm số tổ hợp không liên quan.

### Phân biệt tham số đầu vào với trạng thái nền

Một yếu tố có thể là dữ liệu gửi trong request, nhưng cũng có thể là trạng thái nền cần chuẩn bị, ví dụ tài khoản đang hoạt động hoặc tồn kho còn chỗ. Cả hai đều có thể ảnh hưởng đến kết quả. Hãy ghi rõ cách tạo hoặc thiết lập chúng; đừng giả định rằng mọi yếu tố đều có thể truyền trực tiếp trong API.

## 12. Sinh và rà soát tổ hợp

Sau khi chọn yếu tố, giá trị, ràng buộc và mức bao phủ, có thể dùng công cụ sinh tổ hợp (*covering array generator*) hoặc tạo bảng thủ công khi mô hình nhỏ.

Quy trình:

1. Nhập danh sách yếu tố và các giá trị.
2. Khai báo ràng buộc giữa các yếu tố.
3. Chọn mức bao phủ như pairwise hoặc 3-wise.
4. Sinh các tổ hợp hợp lệ.
5. Kiểm tra mỗi giá trị có xuất hiện theo yêu cầu.
6. Kiểm tra từng cặp hoặc bộ ba có được bao phủ theo tiêu chí đã chọn.
7. Bổ sung test biên và test theo rủi ro.
8. Ánh xạ từng tổ hợp sang dữ liệu thực thi và expected result.

Không nên tin kết quả công cụ mà không rà soát. Một cấu hình sai hoặc ràng buộc thiếu có thể tạo ra tập test trông nhỏ gọn nhưng bỏ sót các tương tác quan trọng.

### Những điều cần kiểm tra sau khi sinh

- Mọi giá trị bắt buộc đã xuất hiện chưa?
- Các cặp hoặc bộ ba giá trị hợp lệ có được bao phủ chưa?
- Ràng buộc có được áp dụng đúng không?
- Có tổ hợp trùng lặp không bổ sung độ bao phủ không?
- Có test case nào không thể chuẩn bị dữ liệu hoặc không có oracle không?
- Những tổ hợp rủi ro cao có bị loại do ràng buộc hoặc tối ưu hóa nhầm không?
- Có cần thêm test biên, sự kiện lặp hoặc trạng thái đặc biệt không?

## 13. Chuyển tổ hợp thành test case cụ thể

Một tổ hợp mới chỉ xác định giá trị các yếu tố. Để trở thành test case, cần bổ sung tiền điều kiện, hành động, kết quả và bằng chứng.

Ví dụ tổ hợp:

```text
region = URBAN
weight_class = MEDIUM
delivery_mode = STANDARD
customer_tier = MEMBER
```

Test case cụ thể cần thêm:

- Mã khách hàng thành viên đang hiệu lực.
- Địa chỉ thuộc khu vực đô thị hỗ trợ.
- Kiện hàng có khối lượng cụ thể, ví dụ 3 kg.
- Cấu hình bảng phí có phiên bản xác định.
- Hành động yêu cầu báo giá.
- Kết quả mong đợi về khả năng phục vụ, phí cơ bản, giảm phí và tổng phí.
- Nguồn oracle là quy tắc tính phí hoặc bộ dữ liệu chuẩn đã phê duyệt.

Không nên chỉ ghi “kết quả đúng” hoặc “báo giá thành công”. Expected result phải có giá trị hoặc điều kiện có thể so sánh. Nếu mức phí thay đổi theo cấu hình, ghi rõ phiên bản hoặc fixture dùng làm cơ sở.

### Mẫu mô hình yếu tố

| Trường | Nội dung |
|---|---|
| Factor ID / tên | Mã và ý nghĩa của yếu tố |
| Nguồn yêu cầu | Quy tắc hoặc hợp đồng làm yếu tố có ý nghĩa |
| Giá trị / level | Các lớp hoặc giá trị đại diện |
| Cách chọn | Phân lớp tương đương, biên, trạng thái hoặc rủi ro |
| Mức trừu tượng | Nghiệp vụ, dữ liệu, hợp đồng hoặc triển khai |
| Ràng buộc | Điều kiện phụ thuộc, loại trừ hoặc kích hoạt |
| Rủi ro | Tác động nếu tương tác bị xử lý sai |
| Oracle | Nguồn xác định kết quả mong đợi |

### Mẫu test case cho một tổ hợp

| Trường | Nội dung |
|---|---|
| Test case ID | Mã duy nhất của tổ hợp thực thi |
| Combination ID | Mã tổ hợp sinh từ mô hình |
| Factor values | Giá trị cụ thể của từng yếu tố |
| Tiền điều kiện | Trạng thái và dữ liệu nền |
| Môi trường/cấu hình | Phiên bản, locale, feature flag hoặc cấu hình liên quan |
| Thao tác | Hành động hoặc request cần thực hiện |
| Kết quả mong đợi | Phản hồi, trạng thái, dữ liệu và tác động phụ |
| Coverage tag | All-values, pairwise, t-wise, boundary hoặc risk-based |
| Truy vết | Yêu cầu, quy tắc và nguồn oracle |
| Bằng chứng | Request, response, log, ID giao dịch và dữ liệu sau xử lý |

## 14. Sai lầm thường gặp

- **Chọn yếu tố theo danh sách trường thay vì theo hành vi.** Mô hình có thể lớn nhưng không tăng độ bao phủ có ý nghĩa.
- **Bỏ sót yếu tố trạng thái nền.** Kết quả có thể phụ thuộc tài khoản, tồn kho hoặc lịch sử trước đó dù chúng không nằm trong request.
- **Chọn giá trị ngẫu nhiên.** Có thể bỏ qua lớp tương đương, giá trị biên hoặc nhánh nghiệp vụ quan trọng.
- **Gộp các giá trị có hành vi khác nhau.** Một level quá rộng che giấu lỗi riêng của từng phương thức hoặc trạng thái.
- **Chia quá chi tiết.** Mỗi giá trị thô thành một level làm số tổ hợp tăng không cần thiết.
- **Không ghi ràng buộc.** Công cụ sinh ra tổ hợp không thể xảy ra hoặc bỏ sót tổ hợp hợp lệ.
- **Dùng ràng buộc để loại lỗi cần kiểm tra.** Tổ hợp không hợp lệ với nghiệp vụ vẫn có thể cần test xác thực ở API.
- **Coi pairwise là bao phủ toàn bộ.** Lỗi tương tác ba chiều hoặc nhiều chiều có thể không được phát hiện.
- **Chỉ sinh tổ hợp mà không xác định expected result.** Test không thể kết luận đạt hay không đạt.
- **Không bổ sung giá trị biên.** Một tập pairwise không tự bảo đảm kiểm tra sát ngưỡng số hoặc thời gian.
- **Đưa kết quả dẫn xuất thành yếu tố độc lập.** Có thể tạo tổ hợp mâu thuẫn giữa đầu vào và kết quả.
- **Không lưu tiêu chí bao phủ và nguồn truy vết.** Khó giải thích vì sao chọn tập test và đánh giá khoảng trống.

## 15. Quy trình chọn yếu tố, giá trị và mức trừu tượng

1. **Xác định mục tiêu kiểm thử.** Nêu rõ quy tắc, chức năng hoặc rủi ro cần kiểm tra.
2. **Thu thập ứng viên yếu tố.** Lấy từ yêu cầu, bảng quyết định, mô hình trạng thái, hợp đồng và lịch sử lỗi.
3. **Đánh giá tác động và tương tác.** Giữ những yếu tố có thể làm thay đổi hành vi hoặc rủi ro.
4. **Chọn mức trừu tượng.** Mô tả ở mức nghiệp vụ, dữ liệu, hợp đồng hoặc triển khai theo câu hỏi kiểm thử.
5. **Phân lớp giá trị.** Dùng lớp tương đương, giá trị biên, trạng thái và giá trị đặc biệt.
6. **Tách các giá trị có hành vi khác nhau.** Không gộp các phương thức, trạng thái hoặc miền có kết quả riêng.
7. **Xác định quan hệ và ràng buộc.** Ghi điều kiện phụ thuộc, loại trừ, giá trị dẫn xuất và tổ hợp không thể xảy ra.
8. **Ước lượng số tổ hợp.** Tính toàn phần và số hợp lệ sau ràng buộc.
9. **Chọn tiêu chí bao phủ.** All-values, pairwise, t-wise, toàn bộ hoặc kết hợp theo rủi ro.
10. **Sinh và rà soát tổ hợp.** Kiểm tra giá trị, cặp/bộ ba, ràng buộc và các tổ hợp rủi ro.
11. **Tạo test case cụ thể.** Bổ sung tiền điều kiện, dữ liệu, thao tác, oracle, expected result và bằng chứng.
12. **Thiết lập truy vết và duy trì.** Liên kết yếu tố/tổ hợp với yêu cầu và cập nhật khi quy tắc thay đổi.

## 16. Tự rà soát trước khi thực thi

Trước khi chốt một tập test kết hợp tham số, hãy xác nhận:

- Mục tiêu kiểm thử và hành vi cần phát hiện đã rõ.
- Mỗi yếu tố có căn cứ từ yêu cầu, quy tắc, tương tác hoặc rủi ro.
- Các giá trị đại diện dựa trên lớp tương đương, giá trị biên hoặc trạng thái có ý nghĩa.
- Mức trừu tượng giữ được khác biệt nghiệp vụ quan trọng nhưng không tạo chi tiết thừa.
- Các yếu tố độc lập, phụ thuộc và giá trị dẫn xuất được phân biệt.
- Ràng buộc hợp lệ có nguồn xác nhận và không loại bỏ nhầm tình huống cần kiểm tra.
- Tiêu chí bao phủ được nêu rõ; không gọi pairwise là bao phủ toàn phần.
- Tập sinh ra thực sự đạt tiêu chí bao phủ và có thêm trường hợp rủi ro cần thiết.
- Mỗi tổ hợp có thể chuẩn bị, thực thi và có expected result rõ ràng.
- Test case có ID, coverage tag, oracle, bằng chứng và liên kết truy vết.
- Khi thêm hoặc sửa yếu tố, nhóm có thể đánh giá tác động tới toàn bộ tập test.

Chọn yếu tố, giá trị và mức trừu tượng là quyết định thiết kế quan trọng nhất trong kiểm thử kết hợp. Khi mô hình phản ánh đúng quy tắc và rủi ro, nhóm có thể giảm số test mà vẫn kiểm tra được những tương tác đáng quan tâm. Khi mô hình sai, một tập tổ hợp nhỏ hoặc được sinh tự động vẫn có thể tạo cảm giác bao phủ trong khi bỏ sót hành vi quan trọng.
