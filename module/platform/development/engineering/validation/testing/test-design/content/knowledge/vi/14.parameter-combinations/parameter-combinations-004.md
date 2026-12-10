# T-way testing cho tương tác bậc cao hơn

Một chức năng có thể phụ thuộc đồng thời vào vai trò người dùng, trạng thái phiên, cấu hình, loại dữ liệu, nền tảng thiết bị và trạng thái nghiệp vụ. Kiểm thử toàn bộ tổ hợp thường tốn kém vì số trường hợp tăng rất nhanh. Kiểm thử từng tham số riêng lẻ cũng chưa đủ: từng giá trị có thể hoạt động đúng khi đứng một mình nhưng một tổ hợp cụ thể lại tạo ra lỗi.

**T-way testing** là kỹ thuật thiết kế bộ kiểm thử sao cho mọi tổ hợp giá trị hợp lệ của mọi nhóm gồm *t* tham số đều xuất hiện ít nhất một lần. Khi *t = 2*, kỹ thuật thường được gọi là pairwise testing. Khi *t = 3*, mọi tổ hợp ba tham số được bao phủ; các mức cao hơn kiểm tra tương tác giữa nhiều tham số hơn.

T-way testing giúp giảm số test so với kiểm thử toàn bộ tổ hợp trong khi vẫn kiểm tra có hệ thống các tương tác. Kỹ thuật này không bảo đảm phát hiện mọi lỗi. Nó chỉ bảo đảm mức bao phủ tổ hợp đã chọn; các lỗi phụ thuộc vào nhiều hơn *t* tham số, giá trị biên, thứ tự trạng thái hoặc hành vi xuyên dịch vụ vẫn có thể cần những test riêng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích tham số, giá trị, tổ hợp và strength trong T-way testing.
- Phân biệt pairwise, 3-way và kiểm thử toàn bộ tổ hợp.
- Nhận diện lỗi có thể chỉ xuất hiện khi nhiều tham số tương tác.
- Xây dựng mô hình tham số với miền giá trị và ràng buộc hợp lệ.
- Chọn strength theo rủi ro, lịch sử lỗi và mức độ phụ thuộc.
- Đọc và đánh giá covering array, kể cả ví dụ 3-way.
- Kiểm tra độ bao phủ tổ hợp hợp lệ và các tổ hợp bị ràng buộc.
- Kết hợp T-way với phân lớp tương đương, giá trị biên, bảng quyết định và kiểm thử trạng thái.
- Duy trì bộ tổ hợp khi tham số, miền giá trị hoặc chính sách thay đổi.

## 1. Vì sao cần kiểm thử tương tác nhiều tham số?

Một tham số có thể hoạt động đúng trong mọi giá trị được thử riêng, nhưng kết hợp với tham số khác lại tạo ra hành vi sai. Ví dụ:

- Một lỗi chỉ xuất hiện khi người dùng có vai trò giảng viên, phiên đăng nhập đã hết hạn và khóa học đang đóng.
- Một lỗi thanh toán chỉ xuất hiện với phương thức chuyển khoản, tiền tệ ngoại tệ và đơn hàng có mã giảm giá.
- Một lỗi giao diện chỉ xuất hiện trên thiết bị di động, ở chế độ trợ năng và khi danh sách có nhiều trang.
- Một lỗi phân quyền chỉ xuất hiện khi tài khoản thuộc nhóm đặc biệt, tài nguyên ở trạng thái lưu trữ và yêu cầu được gửi qua API cũ.

Nếu kiểm tra từng tham số riêng, nhóm có thể bỏ qua các tương tác này. Nếu kiểm tra pairwise, nhóm sẽ bao phủ mọi cặp giá trị nhưng vẫn có thể bỏ sót một lỗi chỉ xuất hiện khi cả ba hoặc nhiều điều kiện cùng kết hợp.

### 1.1. Số lượng tổ hợp tăng nhanh

Giả sử có bốn tham số, mỗi tham số có hai giá trị. Kiểm thử toàn bộ cần:

\[
2 \times 2 \times 2 \times 2 = 16 \text{ trường hợp}
\]

Nếu có tám tham số, mỗi tham số có ba giá trị, số trường hợp toàn bộ là:

\[
3^8 = 6.561 \text{ trường hợp}
\]

Khi tham số hoặc giá trị tăng, chi phí thiết lập dữ liệu, thực thi và phân tích kết quả tăng nhanh. T-way testing chọn một tập nhỏ hơn nhưng vẫn bảo đảm các tổ hợp ở mức *t* được xuất hiện.

### 1.2. Lỗi tương tác bậc cao

*Bậc tương tác* cho biết số tham số cần kết hợp để tạo ra một điều kiện có ý nghĩa. Lỗi bậc hai phụ thuộc vào một cặp tham số; lỗi bậc ba cần một tổ hợp gồm ba tham số; lỗi bậc bốn cần bốn tham số cùng xuất hiện.

Ví dụ, lỗi có thể chỉ xuất hiện khi đồng thời:

1. Vai trò là giảng viên.
2. Phiên đăng nhập đã hết hạn.
3. Khóa học đã đóng đăng ký.

Một bộ pairwise có thể chứa cả ba cặp giá trị cần thiết ở các hàng khác nhau mà không chứa tổ hợp ba điều kiện này trong cùng một hàng. Bộ 3-way được thiết kế đúng sẽ bao phủ tổ hợp đó nếu nó hợp lệ trong mô hình.

Không nên mặc định mọi lỗi đều có bậc thấp. Lỗi phân quyền, tài chính, cấu hình phức tạp hoặc tích hợp có thể phụ thuộc vào ba hay nhiều điều kiện cùng lúc.

## 2. Khái niệm tham số, giá trị và tổ hợp

Trong T-way testing, một **tham số (parameter/factor)** là một yếu tố đầu vào hoặc trạng thái có thể ảnh hưởng đến kết quả của chức năng. Mỗi tham số có một miền giá trị hữu hạn được dùng trong mô hình kiểm thử.

Ví dụ cho yêu cầu ghi danh:

| Tham số | Giá trị đại diện |
|---|---|
| Vai trò | Người học, giảng viên |
| Phiên đăng nhập | Còn hiệu lực, hết hạn |
| Đăng ký khóa học | Đang mở, đã đóng |
| Sức chứa | Còn chỗ, đã đầy |

Một **tổ hợp** là lựa chọn một giá trị cho từng tham số trong một tập tham số. Một **test configuration** là một hàng dữ liệu hoàn chỉnh, có một giá trị cho mỗi tham số được mô hình hóa.

Trong ví dụ trên, một cấu hình có thể là: người học, phiên còn hiệu lực, đăng ký đang mở, khóa học còn chỗ. Cấu hình đó là dữ liệu đầu vào cho một test case; kết quả mong đợi vẫn phải được xác định từ quy tắc nghiệp vụ.

### 2.1. Strength của bộ kiểm thử

Strength *t* là số tham số trong mỗi nhóm tổ hợp cần được bao phủ:

| Strength | Tên thường dùng | Cam kết bao phủ |
|---:|---|---|
| 1 | 1-way | Mọi giá trị của từng tham số xuất hiện ít nhất một lần |
| 2 | Pairwise | Mọi cặp giá trị hợp lệ của mọi cặp tham số xuất hiện ít nhất một lần |
| 3 | 3-way | Mọi bộ ba giá trị hợp lệ của mọi nhóm ba tham số xuất hiện ít nhất một lần |
| 4 | 4-way | Mọi bộ bốn giá trị hợp lệ của mọi nhóm bốn tham số xuất hiện ít nhất một lần |
| t | T-way | Mọi tổ hợp hợp lệ của mọi nhóm gồm t tham số được bao phủ |

Strength càng cao thì cam kết về tương tác càng mạnh, nhưng số test thường cũng tăng. Mức tăng thực tế phụ thuộc số tham số, số giá trị, ràng buộc và thuật toán tạo covering array.

### 2.2. T-way không phải là kiểm thử mọi tổ hợp

Kiểm thử toàn bộ tổ hợp (full factorial) thực hiện mọi cấu hình có thể có. T-way chỉ yêu cầu mọi tổ hợp của *t* tham số được xuất hiện ít nhất một lần trong một test configuration.

Ví dụ, với bốn tham số nhị phân:

- Full factorial: 16 cấu hình.
- 3-way: có thể dùng 8 cấu hình để bao phủ mọi tổ hợp ba tham số.
- Pairwise: có thể dùng ít cấu hình hơn nữa.

Số hàng tối thiểu không cố định cho mọi mô hình. Cần dùng thuật toán hoặc công cụ sinh covering array, sau đó xác minh độ bao phủ của kết quả.

## 3. Covering array

**Covering array** là bảng các test configuration được thiết kế để đáp ứng một strength nhất định. Mỗi hàng là một cấu hình kiểm thử; mỗi cột là một tham số; mỗi ô là một giá trị của tham số.

Một covering array strength *t* phải thỏa mãn:

- Chọn bất kỳ nhóm *t* cột nào.
- Xét các tổ hợp giá trị hợp lệ của nhóm cột đó.
- Mỗi tổ hợp phải xuất hiện trong ít nhất một hàng của bảng.

Với mô hình không có ràng buộc và các tham số có cùng số giá trị, covering array cân bằng có thể được ký hiệu CA(N; t, k, v), trong đó:

- N: số hàng hoặc số test configuration.
- t: strength.
- k: số tham số.
- v: số giá trị của mỗi tham số.

Khi các tham số có số giá trị khác nhau, dùng covering array hỗn hợp (mixed-level covering array). Khi có ràng buộc, dùng covering array có ràng buộc (constrained covering array).

### 3.1. Ví dụ 3-way với bốn tham số nhị phân

Giả sử cần kiểm tra một API ghi danh theo bốn tham số:

| Ký hiệu | Tham số | Giá trị 0 | Giá trị 1 |
|---|---|---|---|
| P1 | Vai trò | Người học | Giảng viên |
| P2 | Phiên đăng nhập | Còn hiệu lực | Hết hạn |
| P3 | Trạng thái đăng ký | Đang mở | Đã đóng |
| P4 | Sức chứa | Còn chỗ | Đã đầy |

Full factorial cần 16 cấu hình. Bộ 3-way dưới đây dùng 8 cấu hình:

| Test | P1: Vai trò | P2: Phiên | P3: Đăng ký | P4: Sức chứa |
|---|---|---|---|---|
| T01 | Người học | Còn hiệu lực | Đang mở | Còn chỗ |
| T02 | Người học | Còn hiệu lực | Đã đóng | Đã đầy |
| T03 | Người học | Hết hạn | Đang mở | Đã đầy |
| T04 | Người học | Hết hạn | Đã đóng | Còn chỗ |
| T05 | Giảng viên | Còn hiệu lực | Đang mở | Đã đầy |
| T06 | Giảng viên | Còn hiệu lực | Đã đóng | Còn chỗ |
| T07 | Giảng viên | Hết hạn | Đang mở | Còn chỗ |
| T08 | Giảng viên | Hết hạn | Đã đóng | Đã đầy |

Trong mô hình bốn tham số này có bốn nhóm gồm ba tham số:

- P1, P2, P3
- P1, P2, P4
- P1, P3, P4
- P2, P3, P4

Mỗi nhóm có 2^3 = 8 tổ hợp. Bảng trên bao phủ đủ tám tổ hợp cho từng nhóm ba cột; do đó mọi tổ hợp 3-way đều xuất hiện ít nhất một lần. Bảng không kiểm tra mọi cấu hình bốn tham số, vì vậy vẫn có thể bỏ sót lỗi chỉ phụ thuộc vào cả bốn tham số cùng lúc.

Các hàng trong bảng chỉ minh họa dữ liệu cấu hình. Kết quả mong đợi của từng test phải được xác định từ chính sách: vai trò nào được ghi danh, phiên hết hạn được xử lý thế nào, thời điểm kiểm tra đăng ký và sức chứa có thứ tự ra sao. Không dùng covering array thay cho oracle nghiệp vụ.

### 3.2. Cách xác minh bảng 3-way

Để kiểm tra bảng có thực sự đạt strength 3:

1. Liệt kê mọi nhóm gồm ba tham số.
2. Với mỗi nhóm, liệt kê mọi tổ hợp giá trị hợp lệ.
3. Quét các hàng để tìm từng tổ hợp.
4. Ghi nhận tổ hợp đã có, còn thiếu hoặc không hợp lệ.
5. Chỉ kết luận đạt khi không còn tổ hợp hợp lệ nào bị thiếu.

Với ví dụ bốn tham số nhị phân, có bốn nhóm ba cột và mỗi nhóm có tám tổ hợp. Tổng cộng có 32 bộ ba theo nhóm cột cần được bao phủ. Mỗi hàng chứa bốn bộ ba khác nhau, nên tám hàng cung cấp 32 lần xuất hiện. Việc kiểm tra từng nhóm cột xác nhận mỗi bộ ba xuất hiện đúng một lần trong ví dụ này.

## 4. Pairwise có thể bỏ sót lỗi bậc cao như thế nào?

Pairwise bảo đảm mọi cặp giá trị của mọi cặp tham số được kiểm tra. Tuy nhiên, điều đó không bảo đảm một bộ ba cụ thể xuất hiện trong cùng một test.

Giả sử một lỗi chỉ xảy ra khi:

- Vai trò = Giảng viên.
- Phiên = Hết hạn.
- Đăng ký = Đã đóng.

Một bộ pairwise có thể kiểm tra:

- Giảng viên + phiên hết hạn ở một hàng.
- Giảng viên + đăng ký đã đóng ở hàng khác.
- Phiên hết hạn + đăng ký đã đóng ở hàng thứ ba.

Ba cặp đều được bao phủ, nhưng nếu không có hàng chứa cả ba giá trị cùng lúc thì lỗi bậc ba vẫn chưa được kiểm tra.

T-way giải quyết khoảng trống này bằng cách yêu cầu mọi tổ hợp ba tham số xuất hiện cùng nhau. Khi có bằng chứng lỗi chỉ xảy ra với bốn tham số, cần strength 4 hoặc test nhắm mục tiêu trực tiếp vào tổ hợp bốn tham số đó.

## 5. Xây dựng mô hình tham số

Chất lượng covering array phụ thuộc vào mô hình tham số. Nếu tham số bị bỏ sót, miền giá trị không đại diện cho hành vi hoặc ràng buộc sai, kết quả sinh ra dù đạt strength vẫn có thể không hữu ích.

### 5.1. Chọn tham số có ảnh hưởng đến hành vi

Nguồn tìm tham số có thể gồm:

- Yêu cầu nghiệp vụ và tiêu chí chấp nhận.
- Điều kiện trong bảng quyết định.
- Trạng thái và chuyển trạng thái.
- Cấu hình triển khai hoặc feature flag.
- Vai trò, quyền và nhóm người dùng.
- Loại thiết bị, trình duyệt hoặc hệ điều hành khi liên quan.
- Phương thức thanh toán, tiền tệ hoặc quốc gia.
- Dữ liệu và trạng thái được tạo bởi hệ thống ngoài.
- Lịch sử lỗi và vùng mã có nhiều nhánh điều kiện.

Không đưa mọi trường dữ liệu vào mô hình chỉ vì chúng tồn tại. Tham số nên được chọn vì có thể làm thay đổi hành vi, kết quả hoặc rủi ro của chức năng.

### 5.2. Chọn giá trị đại diện

Mỗi tham số có thể có nhiều giá trị thực tế. Hãy dùng phân lớp tương đương để chọn đại diện cho các nhóm có hành vi tương tự. Với tham số số hoặc thời gian, bổ sung giá trị biên khi có ngưỡng.

Ví dụ, thay vì dùng hàng trăm quốc gia trong mô hình:

- Quốc gia được hỗ trợ.
- Quốc gia không được hỗ trợ.
- Quốc gia có chính sách đặc biệt.

Nếu một quốc gia cụ thể có quy tắc riêng, giữ nó thành giá trị riêng thay vì gộp vào lớp chung. Tương tự, với phiên đăng nhập có thể chọn Còn hiệu lực, Sắp hết hạn, Hết hạn và Bị thu hồi nếu mỗi trạng thái có hành vi khác nhau.

Không gộp các giá trị chỉ vì chúng có cùng kiểu dữ liệu. Hai trạng thái cùng là chuỗi vẫn có thể kích hoạt nhánh nghiệp vụ khác nhau.

### 5.3. Tránh mô hình quá rộng hoặc quá chi tiết

Mô hình quá rộng có thể bỏ sót khác biệt quan trọng. Mô hình quá chi tiết có thể làm số tổ hợp tăng lớn mà không tăng giá trị kiểm thử.

Trước khi thêm tham số, hãy hỏi:

- Tham số này có thể thay đổi kết quả hoặc tác dụng phụ không?
- Nó có tương tác với tham số nào khác?
- Có bằng chứng lỗi hoặc yêu cầu nào cần kiểm tra nó không?
- Giá trị của nó có thể được gom thành các lớp tương đương không?
- Nó có thuộc phạm vi của test đang thiết kế không?

Nếu hai tham số luôn thay đổi cùng nhau hoặc một tham số được suy ra từ tham số khác, cần xem xét mô hình hóa chúng thành một tham số kết hợp hoặc dùng ràng buộc để loại cấu hình không hợp lệ.

## 6. Ràng buộc giữa các tham số

Không phải mọi tổ hợp giá trị đều hợp lệ. Một covering array có ràng buộc chỉ cần bao phủ các tổ hợp có thể xuất hiện trong phạm vi theo mô hình đã xác nhận.

Ví dụ:

- Nếu phương thức thanh toán là Chuyển khoản, quốc gia phải thuộc nhóm hỗ trợ chuyển khoản.
- Nếu tài khoản là Khách, quyền dùng thẻ đã lưu không khả dụng.
- Nếu khóa học đã đóng, không thể tạo reservation mới.
- Nếu phiên đã bị thu hồi, trạng thái phiên không thể đồng thời là Còn hiệu lực.

### 6.1. Phân biệt ràng buộc thật và giả định tiện lợi

Chỉ loại một tổ hợp khi có căn cứ:

- Quy tắc nghiệp vụ hoặc chính sách.
- Hợp đồng API hoặc schema.
- Bất biến dữ liệu.
- Mô hình trạng thái.
- Giới hạn kỹ thuật đã được xác nhận.

Không loại một tổ hợp chỉ vì hiện tại khó tạo dữ liệu, hiếm xuất hiện hoặc công cụ sinh test không hỗ trợ. Việc loại quá rộng có thể che giấu lỗi ở đúng các tình huống bất thường.

### 6.2. Ví dụ ràng buộc

Giả sử mô hình có ba tham số:

| Tham số | Giá trị |
|---|---|
| Vai trò | Người học, Khách |
| Phiên | Còn hiệu lực, Hết hạn |
| Phương thức thanh toán | Thẻ đã lưu, Thanh toán công khai |

Ràng buộc: Khách không có phương thức Thẻ đã lưu. Vì vậy, tổ hợp Vai trò=Khách và Phương thức=Thẻ đã lưu không hợp lệ. Các tổ hợp hợp lệ còn lại vẫn cần được bao phủ theo strength đã chọn.

Một test riêng vẫn cần xác minh API xử lý an toàn khi người dùng cố gửi tổ hợp không hợp lệ này. Tổ hợp bị loại khỏi covering array hợp lệ không có nghĩa là không cần kiểm thử dữ liệu đầu vào bị cấm. Cần phân biệt:

- **Mô hình cấu hình hợp lệ:** chỉ sinh các tổ hợp thỏa ràng buộc.
- **Kiểm thử từ chối đầu vào không hợp lệ:** chủ động gửi tổ hợp vi phạm để xác minh hệ thống từ chối hoặc xử lý theo hợp đồng.

### 6.3. Tổ hợp không thể mở rộng

Một bộ giá trị của *t* tham số có thể trông hợp lệ cục bộ nhưng không thể kết hợp với các tham số còn lại thành một cấu hình đầy đủ. Công cụ có ràng buộc cần phân biệt bộ *t*-tuple có thể mở rộng thành ít nhất một cấu hình hợp lệ với bộ không thể mở rộng.

Khi tính độ bao phủ, chỉ tính những tổ hợp có thể mở rộng thành một cấu hình hợp lệ theo mô hình. Nếu một bộ ba không thể tồn tại do ràng buộc, không yêu cầu covering array tạo ra nó. Tuy nhiên, cần lưu ràng buộc và căn cứ để người rà soát hiểu vì sao nó bị loại.

## 7. Chọn strength theo rủi ro

Không có một strength phù hợp cho mọi chức năng. Chọn mức *t* dựa trên khả năng lỗi tương tác, hậu quả và chi phí.

| Mức | Khi phù hợp | Hạn chế cần nhớ |
|---|---|---|
| 1-way | Kiểm tra mọi giá trị riêng lẻ; chức năng đơn giản hoặc giai đoạn khám phá ban đầu | Không kiểm tra tương tác giữa các tham số |
| 2-way | Nhiều tham số độc lập tương đối; cần bao phủ cặp với chi phí thấp | Có thể bỏ sót lỗi cần ba tham số trở lên |
| 3-way | Có tương tác nghiệp vụ phức tạp, phân quyền, cấu hình hoặc lịch sử lỗi ba yếu tố | Số test tăng so với pairwise; vẫn không bảo đảm lỗi bậc bốn |
| 4-way trở lên | Rủi ro cao, phụ thuộc nhiều điều kiện, lỗi trước đây cần nhiều tham số hoặc quy tắc phức tạp | Chi phí thiết lập và thực thi có thể lớn |

### 7.1. Dấu hiệu nên tăng strength

Cân nhắc strength cao hơn khi:

- Lỗi trước đây chỉ tái hiện với ba hoặc nhiều tham số cùng lúc.
- Các điều kiện phân quyền, trạng thái và cấu hình phụ thuộc lẫn nhau.
- Nhiều feature flag hoặc chính sách có thể cùng thay đổi kết quả.
- Tác động sai có hậu quả lớn về tiền, dữ liệu, quyền truy cập hoặc tuân thủ.
- Nhiều nhánh có thứ tự ưu tiên hoặc điều kiện loại trừ phức tạp.
- Các dịch vụ tích hợp có hành vi khác nhau theo nhiều thuộc tính đầu vào.

### 7.2. Không tăng strength một cách máy móc

Strength cao không thay thế việc hiểu quy tắc. Nếu hai tham số không thể tương tác, việc tăng strength có thể chỉ tạo thêm test mà không tăng khả năng phát hiện lỗi. Ngược lại, một tổ hợp bậc cao có hậu quả nghiêm trọng nên được kiểm tra trực tiếp ngay cả khi strength chung của bộ test thấp hơn.

Có thể dùng bộ pairwise cho phần lớn cấu hình, rồi bổ sung:

- 3-way cho nhóm tham số có tương tác đã biết.
- 4-way cho vùng rủi ro cao.
- Test trực tiếp cho các tổ hợp nghiệp vụ quan trọng.
- Test giá trị biên, trạng thái và lỗi riêng.

Đây là cách phân bổ chi phí theo rủi ro thay vì áp dụng cùng một mức cho mọi tham số.

## 8. Quy trình thiết kế T-way testing

Một quy trình thực hành:

1. **Xác định chức năng và phạm vi.** Nêu mục tiêu, tác nhân, đầu vào và kết quả cần kiểm tra.
2. **Liệt kê tham số ảnh hưởng.** Dùng yêu cầu, bảng quyết định, mô hình trạng thái, cấu hình và lịch sử lỗi.
3. **Xác định miền giá trị.** Chọn các lớp đại diện và giữ riêng giá trị có hành vi khác biệt.
4. **Xác định ràng buộc.** Ghi rõ tổ hợp hợp lệ, không hợp lệ và căn cứ loại trừ.
5. **Chọn strength.** Dựa trên rủi ro, bằng chứng tương tác và ngân sách kiểm thử.
6. **Sinh covering array.** Dùng thuật toán hoặc công cụ phù hợp với mô hình nhiều mức và ràng buộc.
7. **Xác minh độ bao phủ.** Kiểm tra mọi tổ hợp hợp lệ ở mức *t*; không chỉ tin vào nhãn của công cụ.
8. **Gắn oracle.** Xác định kết quả mong đợi cho từng cấu hình theo quy tắc nghiệp vụ.
9. **Bổ sung test có chủ đích.** Thêm giá trị biên, tổ hợp rủi ro cao, đầu vào bị cấm và đường đi trạng thái.
10. **Thực thi và lưu bằng chứng.** Ghi kết quả, cấu hình, phiên bản mô hình và lỗi phát hiện.
11. **Cập nhật khi mô hình đổi.** Sinh lại hoặc rà soát lại bộ test khi tham số, giá trị hoặc ràng buộc thay đổi.

### 8.1. Mô hình đầu vào cần lưu

Một mô hình T-way nên lưu tối thiểu:

- Tên và mục đích của chức năng.
- Danh sách tham số và mô tả.
- Miền giá trị của từng tham số.
- Ràng buộc và lý do.
- Strength được chọn.
- Phiên bản yêu cầu hoặc chính sách.
- Công cụ/thuật toán và cấu hình sinh test nếu có.
- Các test được thêm thủ công và lý do.

Lưu mô hình giúp bộ test có thể được tái tạo và giải thích khi yêu cầu thay đổi.

### 8.2. Công cụ sinh covering array

Với mô hình nhỏ, có thể tạo bảng thủ công và kiểm tra từng nhóm tham số. Với mô hình lớn hoặc có nhiều ràng buộc, nên dùng công cụ sinh covering array để tránh bỏ sót tổ hợp.

Một số công cụ phổ biến trong lĩnh vực này gồm Microsoft PICT và NIST ACTS. Khi chọn công cụ, cần kiểm tra khả năng hỗ trợ:

- Tham số có số giá trị khác nhau.
- Ràng buộc giữa tham số.
- Strength tùy chọn.
- Xuất dữ liệu ở định dạng phù hợp với framework test.
- Báo cáo hoặc xác minh độ bao phủ.
- Tái tạo kết quả theo phiên bản và cấu hình.

Tên công cụ không thay thế việc kiểm tra đầu ra. Cần xác minh bộ test sinh ra đáp ứng đúng mô hình và strength, đặc biệt sau khi thêm ràng buộc hoặc chỉnh sửa thủ công.

## 9. Đánh giá độ bao phủ T-way

Độ bao phủ T-way được đánh giá bằng số tổ hợp hợp lệ ở mức *t* đã xuất hiện so với tổng số tổ hợp hợp lệ cần bao phủ.

\[
\text{T-way coverage} =
\frac{\text{Số tổ hợp t-way hợp lệ đã được bao phủ}}
{\text{Tổng số tổ hợp t-way hợp lệ}}
\times 100\%
\]

Đối với mô hình không có ràng buộc, tổng số tổ hợp mức *t* có thể tính bằng cách xét từng nhóm *t* tham số và nhân số giá trị của các tham số trong nhóm. Đối với mô hình có ràng buộc, chỉ tính các tổ hợp có thể mở rộng thành cấu hình hợp lệ.

### 9.1. Độ bao phủ không đồng nghĩa với test đã đạt

Một tổ hợp có thể đã được thực thi nhưng test vẫn thất bại. Vì vậy, cần báo cáo riêng:

- Độ bao phủ tổ hợp: các tổ hợp đã xuất hiện hay chưa.
- Kết quả thực thi: PASS, FAIL, BLOCKED hoặc NOT RUN.
- Tổ hợp chưa thể kiểm tra và lý do.
- Lỗi đã phát hiện và mức độ ảnh hưởng.

Một bộ test có 100% 3-way coverage nhưng tất cả test đều có oracle sai vẫn không chứng minh hệ thống đúng. T-way đo độ bao phủ dữ liệu kết hợp; oracle mới xác định hành vi có đúng hay không.

### 9.2. Kiểm tra tổ hợp bị thiếu

Khi công cụ báo thiếu một tổ hợp:

1. Xác định nhóm tham số và giá trị bị thiếu.
2. Kiểm tra tổ hợp đó có hợp lệ theo ràng buộc không.
3. Nếu hợp lệ, bổ sung test hoặc sửa mô hình sinh.
4. Nếu không hợp lệ, xác nhận ràng buộc và lưu lý do.
5. Sinh lại hoặc chạy kiểm tra độ bao phủ để xác nhận.

Không đánh dấu tổ hợp là không hợp lệ chỉ để đạt 100% coverage. Ràng buộc phải có căn cứ nghiệp vụ hoặc kỹ thuật.

## 10. Kết hợp T-way với các kỹ thuật thiết kế test khác

T-way tập trung vào tương tác giữa các tham số. Nó nên được kết hợp với các kỹ thuật khác để bao phủ những chiều mà covering array không giải quyết.

| Kỹ thuật | Mục tiêu | Cách kết hợp |
|---|---|---|
| Phân lớp tương đương | Giảm số giá trị bằng các lớp có hành vi tương tự | Chọn đại diện cho mỗi lớp trước khi sinh T-way |
| Phân tích giá trị biên | Kiểm tra ngay dưới, tại và ngay trên ngưỡng | Thêm test biên cho tham số số, ngày giờ và giới hạn |
| Bảng quyết định | Bao phủ tổ hợp điều kiện và hành động nghiệp vụ | Dùng quy tắc để xác định tham số, ràng buộc và oracle |
| Kiểm thử chuyển trạng thái | Kiểm tra trạng thái và thứ tự sự kiện | Bổ sung đường đi và chuyển đổi quan trọng ngoài tổ hợp đầu vào |
| Kiểm thử theo rủi ro | Ưu tiên tình huống có hậu quả lớn | Tăng strength hoặc thêm test có chủ đích cho vùng rủi ro |
| Kiểm thử dựa trên đặc tả bằng ví dụ | Làm rõ kỳ vọng qua tình huống cụ thể | Liên kết mỗi cấu hình với ví dụ và quy tắc nguồn |

### 10.1. Vì sao T-way không thay thế kiểm thử giá trị biên?

Giả sử tham số số lượng có các giá trị đại diện 1, 5 và 10. Covering array có thể bao phủ các cặp giá trị giữa số lượng và vai trò, nhưng không tự bảo đảm kiểm tra 0, 1, 2 hoặc giá trị ngay trên giới hạn 10.

Nếu ngưỡng 10 có ý nghĩa nghiệp vụ, hãy tạo test riêng cho 9, 10 và 11 (hoặc các giá trị liền kề theo độ chính xác). Có thể đưa các giá trị biên thành các mức riêng trong mô hình T-way nếu tương tác với tham số khác cần được bao phủ.

### 10.2. Vì sao T-way không thay thế kiểm thử trạng thái?

Covering array thường mô tả một cấu hình tham số tại một lần thực thi. Nó không tự bảo đảm thứ tự chuyển trạng thái như Chờ xử lý → Thành công → Hoàn tiền, hoặc rằng một sự kiện lặp không làm tác dụng phụ xảy ra lần hai.

Hãy dùng mô hình trạng thái để tạo các đường đi cần thiết, sau đó dùng T-way cho tham số ảnh hưởng đến từng đường đi nếu có giá trị.

## 11. Ví dụ áp dụng: tổ hợp cấu hình API ghi danh

Giả sử nhóm muốn kiểm tra API ghi danh với các tham số:

| Tham số | Giá trị |
|---|---|
| Vai trò | Người học, Giảng viên |
| Trạng thái phiên | Còn hiệu lực, Hết hạn |
| Trạng thái khóa học | Đang mở, Đã đóng |
| Sức chứa | Còn chỗ, Đã đầy |
| Kênh gửi yêu cầu | Web, Mobile |

Mô hình có năm tham số nhị phân, nên full factorial cần:

\[
2^5 = 32 \text{ cấu hình}
\]

Nhóm chọn strength 3 vì lịch sử lỗi cho thấy có tương tác giữa vai trò, phiên và trạng thái khóa học; đồng thời muốn kiểm tra các tổ hợp ba tham số khác trong cùng bộ. Bộ 3-way có thể dùng ít hơn 32 cấu hình, nhưng số hàng cụ thể phụ thuộc thuật toán và ràng buộc.

### 11.1. Xác định ràng buộc và giả định

Trước khi sinh test, nhóm phải xác nhận:

- Giảng viên có được gọi API ghi danh hay không; nếu không, đây vẫn là đầu vào hợp lệ để kiểm tra từ chối.
- Phiên hết hạn có được phép gửi yêu cầu đến API hay bị chặn ở lớp gateway.
- Kênh Web và Mobile có cùng hợp đồng nghiệp vụ hay có khác biệt.
- Trạng thái khóa học và sức chứa có thể kết hợp độc lập không.
- Dữ liệu nào được đọc tại thời điểm gửi yêu cầu.

Không loại tổ hợp Giảng viên + Hết hạn + Đã đóng chỉ vì kết quả chắc chắn là từ chối. Tổ hợp đó vẫn là đầu vào hợp lệ để kiểm tra thứ tự ưu tiên và hành động bị cấm, trừ khi hệ thống hoặc mô hình nghiệp vụ xác nhận nó không thể xuất hiện trong phạm vi.

### 11.2. Gắn oracle theo quy tắc

Giả sử chính sách đã xác nhận:

1. Phiên hết hạn bị từ chối xác thực trước khi xử lý nghiệp vụ.
2. Người không có quyền ghi danh bị từ chối phân quyền.
3. Khóa học đã đóng bị từ chối.
4. Khóa học đang mở nhưng hết chỗ bị từ chối hoặc chuyển danh sách chờ theo cấu hình.
5. Chỉ người học có phiên hợp lệ và khóa học đủ điều kiện mới được ghi danh.

Mỗi hàng trong covering array cần được ánh xạ đến kết quả mong đợi theo thứ tự quy tắc này. Test không chỉ kiểm tra HTTP status mà còn xác minh không tạo reservation, ghi danh hoặc sự kiện thành công khi bị từ chối.

### 11.3. Bổ sung trường hợp ngoài covering array

Sau khi sinh bộ 3-way, nhóm vẫn bổ sung:

- Số chỗ bằng 0, bằng 1 và giá trị ngay trên ngưỡng nếu có giới hạn.
- Yêu cầu lặp cùng idempotency key.
- Hai người học cùng tranh chỗ cuối.
- Callback thanh toán lặp nếu luồng có thanh toán.
- Chuyển trạng thái khóa học từ Đang mở sang Đã đóng trong lúc yêu cầu đang xử lý.

Những trường hợp này kiểm tra biên, thứ tự, tính đồng thời hoặc chuyển trạng thái. Không giả định chúng đã được bao phủ chỉ vì từng tham số xuất hiện trong covering array.

## 12. Duy trì bộ T-way khi yêu cầu thay đổi

Mô hình tham số thay đổi khi sản phẩm bổ sung vai trò, trạng thái, kênh, cấu hình hoặc ràng buộc. Mỗi thay đổi có thể làm covering array cũ không còn đủ độ bao phủ.

Khi có thay đổi:

1. Xác định tham số mới, giá trị mới hoặc ràng buộc mới.
2. Kiểm tra strength hiện tại còn phù hợp với rủi ro không.
3. Sinh lại covering array hoặc cập nhật bằng thuật toán gia tăng nếu công cụ hỗ trợ.
4. So sánh các tổ hợp cũ và mới.
5. Cập nhật oracle và dữ liệu thiết lập.
6. Chạy lại các test bị ảnh hưởng và hồi quy cần thiết.
7. Lưu phiên bản mô hình cùng kết quả sinh test.

Ví dụ, thêm vai trò Quản trị viên làm số giá trị của tham số vai trò tăng từ hai lên ba. Bộ cũ chưa bao phủ các cặp hoặc bộ ba có giá trị Quản trị viên. Cần sinh lại và xác minh độ bao phủ theo miền mới.

Nếu một giá trị bị xóa, không nên xóa test cũ ngay mà chưa kiểm tra xem nó có còn cần thiết cho tương thích ngược hoặc dữ liệu tồn tại hay không.

## 13. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Cho rằng pairwise bao phủ mọi lỗi tương tác | Bỏ sót lỗi cần ba hoặc nhiều tham số | Chọn strength theo rủi ro và lịch sử lỗi |
| Chọn strength cao mà không có lý do | Bộ test lớn, chi phí cao nhưng ít giá trị bổ sung | Tập trung strength cao vào vùng có tương tác và hậu quả lớn |
| Bỏ sót tham số cấu hình hoặc vai trò | Covering array không mô hình hóa đúng hành vi | Đối chiếu yêu cầu, bảng quyết định và lịch sử lỗi |
| Gộp các giá trị có hành vi khác nhau | Mất tổ hợp quan trọng | Dùng phân lớp tương đương có căn cứ và giữ giá trị đặc biệt |
| Loại tổ hợp khó tạo mà không có ràng buộc | Che giấu lỗi ở trường hợp bất thường | Chỉ loại tổ hợp có căn cứ; ghi lại lý do |
| Quên kiểm tra tổ hợp không hợp lệ | Không xác minh hệ thống từ chối đầu vào bị cấm | Tạo bộ negative tests riêng |
| Tin công cụ sinh test mà không xác minh | Có thể bỏ sót tổ hợp do cấu hình hoặc constraint sai | Tính và kiểm tra coverage độc lập |
| Xem coverage là kết quả PASS | Bộ test có thể bao phủ đủ nhưng oracle sai | Báo cáo coverage và kết quả thực thi riêng |
| Không cập nhật khi miền tham số đổi | Bộ test cũ không còn bảo đảm strength | Phiên bản hóa mô hình và sinh lại khi thay đổi |

## 14. Checklist thiết kế T-way

- [ ] Phạm vi chức năng và mục tiêu kiểm thử đã rõ.
- [ ] Các tham số có ảnh hưởng đến hành vi đã được xác định.
- [ ] Miền giá trị đại diện phản ánh đúng các lớp nghiệp vụ.
- [ ] Giá trị đặc biệt và ngưỡng quan trọng không bị gộp mất.
- [ ] Ràng buộc có căn cứ và được ghi lại.
- [ ] Tổ hợp không hợp lệ có bộ test từ chối riêng khi cần.
- [ ] Strength được chọn dựa trên rủi ro và bằng chứng tương tác.
- [ ] Covering array đáp ứng đúng strength đã chọn.
- [ ] Mọi tổ hợp hợp lệ ở mức *t* đã được kiểm tra.
- [ ] Mỗi cấu hình có oracle và dữ liệu có thể tái tạo.
- [ ] Giá trị biên, trạng thái và đường đi quan trọng được bổ sung.
- [ ] Coverage được báo cáo tách biệt với kết quả thực thi.
- [ ] Mô hình, ràng buộc, công cụ và phiên bản được lưu.
- [ ] Bộ test được xem xét lại khi tham số hoặc yêu cầu thay đổi.

## Kết luận

T-way testing kiểm tra tương tác giữa nhiều tham số bằng cách bảo đảm mọi tổ hợp giá trị hợp lệ của từng nhóm gồm *t* tham số xuất hiện ít nhất một lần. Pairwise phù hợp để bao phủ các cặp; 3-way hoặc strength cao hơn giúp phát hiện các lỗi cần nhiều điều kiện cùng lúc. Chất lượng bộ test phụ thuộc vào mô hình tham số, miền giá trị, ràng buộc và oracle. Khi chọn strength theo rủi ro, xác minh covering array và bổ sung kiểm thử biên, trạng thái, đầu vào không hợp lệ cùng các trường hợp quan trọng, nhóm có thể giảm số lượng test mà vẫn giữ độ bao phủ tương tác có ý nghĩa.
