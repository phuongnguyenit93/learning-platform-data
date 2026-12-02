# Bloom filter và kiểm tra một phần tử có thể đã tồn tại

Khi hệ thống có hàng triệu hoặc hàng tỷ khóa, việc lưu một tập hợp chính xác chỉ để trả lời câu hỏi “phần tử này có tồn tại không?” có thể tốn nhiều bộ nhớ. **Bloom filter** là cấu trúc dữ liệu xác suất giúp trả lời câu hỏi thành viên với bộ nhớ nhỏ: nó có thể khẳng định một phần tử chắc chắn chưa được thêm, hoặc cho biết phần tử có thể đã được thêm. Kết quả “có thể” đôi khi là dương tính giả, vì vậy Bloom filter phù hợp làm lớp kiểm tra nhanh trước khi truy vấn cấu trúc lưu trữ chính xác.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để chọn cấu trúc phù hợp. Bloom filter kết hợp một mảng bit với các hàm băm để đổi một phần độ chính xác lấy mức sử dụng bộ nhớ thấp và thao tác nhanh.

## 1. Bài toán kiểm tra thành viên

Giả sử một dịch vụ cần kiểm tra một mã người dùng, URL hoặc khóa bản ghi có nằm trong tập dữ liệu đã biết hay chưa. Với một tập hợp chính xác như bảng băm, kết quả có hai trạng thái:

- Có: phần tử đã tồn tại.
- Không: phần tử chưa tồn tại.

Bloom filter đưa ra hai trạng thái có ý nghĩa khác:

- **Chắc chắn không tồn tại:** có thể bỏ qua bước tra cứu dữ liệu chính.
- **Có thể tồn tại:** cần kiểm tra lại trong nguồn dữ liệu chính xác nếu hệ thống cần kết luận chắc chắn.

Bloom filter có thể trả lời sai theo hướng dương tính giả: nó báo “có thể tồn tại” dù phần tử chưa từng được thêm. Với Bloom filter chuẩn, không hỗ trợ xóa và được cập nhật đúng cách, nó không tạo âm tính giả: phần tử đã thêm sẽ không bị báo “chắc chắn không tồn tại”.

Sự khác biệt này quyết định cách sử dụng. Nếu kết quả âm tính giúp tránh một lần đọc đĩa hoặc truy vấn mạng, Bloom filter có thể tiết kiệm đáng kể chi phí. Nếu kết quả dương tính được dùng làm bằng chứng duy nhất rằng một người dùng, giao dịch hoặc bản ghi tồn tại, cấu trúc này không đủ chính xác.

## 2. Cấu tạo của Bloom filter

Bloom filter chuẩn gồm:

1. Một mảng bit có **m** vị trí, ban đầu tất cả bằng 0.
2. **k** hàm băm, mỗi hàm ánh xạ một phần tử vào một vị trí trong khoảng từ 0 đến **m - 1**.
3. Một quy tắc dùng cùng các hàm băm khi thêm và kiểm tra phần tử.

Mỗi phần tử được ánh xạ tới k vị trí bit. Các hàm băm nên phân bố vị trí tương đối đều và đủ độc lập theo mô hình phân tích. Trong triển khai thực tế, có thể tạo nhiều vị trí từ hai giá trị băm cơ sở bằng kỹ thuật băm kép, miễn là kết quả được phân bố tốt và không thay đổi giữa lúc thêm với lúc truy vấn.

### 2.1. Thêm một phần tử

Để thêm phần tử **x**:

1. Tính k vị trí băm của x.
2. Đặt tất cả các bit tại những vị trí đó thành 1.
3. Giữ nguyên các bit khác.

Nhiều phần tử có thể cùng ánh xạ vào một bit. Việc đặt bit đã bằng 1 thành 1 không làm thay đổi trạng thái mảng. Vì vậy, Bloom filter không lưu được số lần một bit được dùng hoặc danh sách phần tử tạo ra bit đó.

### 2.2. Kiểm tra một phần tử

Để kiểm tra x:

1. Tính lại đúng k vị trí băm đã dùng khi thêm.
2. Nếu có ít nhất một bit tại các vị trí đó bằng 0, x chắc chắn chưa được thêm vào filter.
3. Nếu tất cả k bit đều bằng 1, x có thể đã được thêm; cần tra cứu nguồn chính xác nếu yêu cầu nghiệp vụ cần xác nhận.

Lý do kết luận âm tính là chắc chắn: nếu x từng được thêm, thao tác thêm đã đặt tất cả các bit tương ứng thành 1. Những lần thêm sau chỉ đặt bit thành 1, không đặt chúng trở lại 0. Do đó, khi một bit cần thiết vẫn bằng 0, ít nhất một thao tác thêm x đã không diễn ra trên filter hiện tại hoặc filter đã bị thay đổi ngoài quy tắc.

### 2.3. Giả mã

~~~text
add(x):
    for i from 0 to k - 1:
        position = hash_i(x) mod m
        bits[position] = 1

might_contain(x):
    for i from 0 to k - 1:
        position = hash_i(x) mod m
        if bits[position] == 0:
            return DEFINITELY_ABSENT

    return POSSIBLY_PRESENT
~~~

Mỗi thao tác cần tính k vị trí băm, nên chi phí tăng theo số hàm băm đã chọn. Việc đọc hoặc đặt một bit là thao tác hằng số trong mô hình thông thường.

## 3. Vì sao xuất hiện dương tính giả?

Giả sử phần tử A được thêm và đặt các bit ở vị trí 2, 5 và 8 thành 1. Sau đó, phần tử B được thêm, có thể đặt các bit ở vị trí 1, 5 và 9. Một phần tử C chưa từng được thêm có thể băm tới các vị trí 1, 5 và 8. Cả ba bit đều đã bằng 1 do các phần tử khác đặt lên, nên Bloom filter báo C có thể tồn tại.

Không có thông tin nào trong mảng bit cho biết bit 1 do B đặt, bit 5 do cả A và B đặt, hay bit 8 do A đặt. Đây là nguyên nhân Bloom filter không thể phân biệt mọi phần tử chưa được thêm với các phần tử đã thêm.

**Minh họa ý tưởng:** các phần tử khác nhau có thể dùng chung vị trí bit. Khi tất cả vị trí mà một phần tử chưa thêm cần kiểm tra đã được bật, filter tạo ra dương tính giả.

Dương tính giả không phải lỗi ngẫu nhiên trong thao tác; đó là đặc tính được chấp nhận của cấu trúc. Ta có thể làm xác suất này nhỏ bằng cách tăng số bit cho mỗi phần tử, chọn số hàm băm phù hợp và kiểm soát số lượng phần tử được thêm.

## 4. Xác suất dương tính giả và cách chọn tham số

Ký hiệu:

- **m:** số bit trong mảng.
- **n:** số phần tử dự kiến được thêm.
- **k:** số hàm băm cho mỗi phần tử.
- **p:** xác suất dương tính giả mục tiêu.

### 4.1. Xác suất một bit vẫn bằng 0

Một lần băm chọn một vị trí trong m vị trí. Với giả định phân bố đều, xác suất một lần băm không chọn một bit cụ thể là **1 - 1/m**. Sau **kn** lần băm, xác suất bit đó chưa từng được chọn xấp xỉ:

~~~text
P(bit = 0) = (1 - 1/m)^(kn)
           ≈ e^(-kn/m)
~~~

Vì thế, tỷ lệ bit bằng 1 xấp xỉ:

~~~text
q = 1 - e^(-kn/m)
~~~

### 4.2. Xác suất dương tính giả

Một phần tử chưa được thêm sẽ bị báo “có thể tồn tại” nếu cả k vị trí băm của nó đều đang bằng 1. Với giả định các vị trí được phân bố đủ độc lập, xác suất gần đúng là:

~~~text
p ≈ q^k
  ≈ (1 - e^(-kn/m))^k
~~~

Đây là công thức xấp xỉ để thiết kế filter, không phải bảo đảm chính xác cho mọi tập dữ liệu hay mọi hàm băm. Phân bố băm kém, dữ liệu đầu vào có cấu trúc đặc biệt hoặc số phần tử thực tế vượt dự kiến đều có thể làm xác suất quan sát khác đi.

### 4.3. Chọn số hàm băm tối ưu

Với m và n đã cố định, xác suất dương tính giả thường nhỏ nhất khi số hàm băm xấp xỉ:

~~~text
k_opt = (m / n) × ln(2)
~~~

Tại điểm tối ưu, khoảng một nửa số bit được bật. Dùng quá ít hàm băm làm nhiều vị trí chưa được kiểm tra, còn dùng quá nhiều hàm băm khiến phần lớn bit nhanh chóng bị bật và làm tăng dương tính giả.

### 4.4. Tính số bit theo xác suất mục tiêu

Nếu biết số phần tử dự kiến n và xác suất dương tính giả mong muốn p, số bit cần dùng có thể ước tính bằng:

~~~text
m = -(n × ln(p)) / (ln(2)^2)
k = (m / n) × ln(2)
~~~

Kết quả m phải được làm tròn lên thành số bit có thể cấp phát; k được làm tròn về số nguyên phù hợp. Sau khi làm tròn, nên tính lại xác suất ước lượng với đúng tham số thực tế.

### 4.5. Ví dụ thiết kế

Một dịch vụ dự kiến lưu 10.000 khóa và chấp nhận xác suất dương tính giả khoảng 1%:

- **n = 10.000**
- **p = 0,01**
- Công thức cho m xấp xỉ 95.851 bit.
- Số hàm băm tối ưu xấp xỉ 6,64, có thể chọn **k = 7**.
- Dung lượng mảng bit vào khoảng 11,7 KiB, chưa tính phần quản lý cấu trúc và bộ nhớ phụ của triển khai.

Với cùng 10.000 phần tử, một tập hợp chính xác thường cần lưu khóa và cấu trúc quản lý chúng, nên chi phí bộ nhớ phụ thuộc kích thước khóa, cách cấp phát và hệ thống lưu trữ. Bloom filter chỉ lưu các bit, nhưng đổi lại không thể trả về khóa gốc hoặc xác nhận chính xác một kết quả dương tính.

## 5. Theo dõi sức chứa và xác suất sai

Bloom filter được thiết kế theo sức chứa dự kiến. Khi số phần tử thêm vào tăng, nhiều bit chuyển sang 1 và xác suất dương tính giả tăng. Nếu tiếp tục thêm dữ liệu mà không điều chỉnh kích thước, filter có thể trở nên kém hữu ích vì hầu hết truy vấn đều trả về “có thể tồn tại”.

Hệ thống nên theo dõi ít nhất:

- Số phần tử ước tính đã thêm.
- Tỷ lệ bit đang bật.
- Số hàm băm và kích thước mảng hiện tại.
- Tỷ lệ dương tính giả quan sát được nếu có nguồn dữ liệu để xác minh.

Tỷ lệ bit bật có thể dùng để ước lượng số phần tử và mức bão hòa, nhưng đó vẫn là ước lượng dựa trên giả định phân bố băm. Khi dự kiến vượt sức chứa, có thể tạo filter lớn hơn và nạp lại dữ liệu, hoặc dùng scalable Bloom filter gồm nhiều filter với sức chứa và ngân sách sai được phân bổ theo thiết kế. Việc chuyển đổi cần bảo đảm mọi phần tử hiện có đều được phản ánh trong filter mới trước khi dùng kết quả âm tính để bỏ qua truy vấn.

## 6. Độ phức tạp thời gian và bộ nhớ

Với m bit và k hàm băm:

| Thao tác | Chi phí điển hình | Giải thích |
|---|---:|---|
| Khởi tạo | **O(m)** | Đặt toàn bộ m bit về 0; có thể phụ thuộc cách cấp phát và khởi tạo bộ nhớ |
| Thêm một phần tử | **O(k)** | Tính k vị trí và bật k bit |
| Kiểm tra một phần tử | **O(k)** | Tính vị trí và đọc bit; có thể dừng sớm khi gặp bit 0 |
| Bộ nhớ | **O(m) bit** | Không tăng theo kích thước khóa đã lưu vì filter không giữ khóa gốc |

Trong thiết kế thực tế, k thường được chọn nhỏ theo công thức tối ưu, vì vậy thao tác thêm và kiểm tra có chi phí gần hằng số khi tham số cấu hình cố định. Tuy nhiên, tính toán hàm băm vẫn có chi phí và cần được tính vào thời gian thực thi.

So sánh với bảng băm:

| Tiêu chí | Bloom filter | Hash set / bảng băm chính xác |
|---|---|---|
| Kết quả âm tính | Chắc chắn không tồn tại nếu filter đồng bộ và không bị xóa bit sai | Không tồn tại |
| Kết quả dương tính | Có thể tồn tại; có thể là dương tính giả | Tồn tại chính xác |
| Bộ nhớ | Theo số bit đã cấu hình | Theo số phần tử và dữ liệu khóa |
| Lưu khóa gốc | Không | Có |
| Liệt kê phần tử | Không thể | Có thể nếu cấu trúc hỗ trợ duyệt |
| Xóa phần tử | Không hỗ trợ trực tiếp ở dạng chuẩn | Thường hỗ trợ |
| Mục đích phù hợp | Bộ lọc trước khi tra cứu chính xác | Lưu trữ và kiểm tra thành viên chính xác |

Bloom filter thường đứng trước một cấu trúc chính xác. Khi filter trả lời âm tính, hệ thống bỏ qua lần tra cứu tốn kém. Khi filter trả lời dương tính, hệ thống tiếp tục kiểm tra bảng băm, cơ sở dữ liệu hoặc nguồn có thẩm quyền.

## 7. Ví dụ sử dụng trong hệ thống

### 7.1. Giảm truy vấn cơ sở dữ liệu

Một dịch vụ lưu hàng triệu URL trong cơ sở dữ liệu. Khi nhận URL mới, dịch vụ kiểm tra Bloom filter trước:

1. Nếu filter trả lời chắc chắn không tồn tại, dịch vụ có thể bỏ qua bước kiểm tra trùng trong cơ sở dữ liệu khi quy trình nghiệp vụ cho phép.
2. Nếu filter trả lời có thể tồn tại, dịch vụ truy vấn cơ sở dữ liệu để xác nhận.
3. Khi URL được ghi thành công, dịch vụ thêm URL vào filter.

Lợi ích xuất hiện khi phần lớn truy vấn là âm tính và một lần đọc cơ sở dữ liệu có chi phí đáng kể. Nếu phần lớn truy vấn đều dương tính, Bloom filter có thể không tiết kiệm nhiều vì hệ thống vẫn phải xác nhận các kết quả đó.

### 7.2. Kiểm tra cache

Một cache có thể dùng Bloom filter để tránh truy cập tầng lưu trữ sâu cho những khóa chắc chắn chưa từng được nạp. Nếu filter báo có thể tồn tại, ứng dụng tiếp tục kiểm tra cache hoặc nguồn dữ liệu. Bloom filter không thay thế cache và cũng không lưu giá trị gắn với khóa.

### 7.3. Crawler và hệ thống phân tán

Crawler có thể dùng Bloom filter để giảm số lần kiểm tra URL đã gặp. Trong hệ thống phân tán, một filter có thể được chia sẻ hoặc truyền giữa các nút để sàng lọc yêu cầu. Tuy nhiên, phải xác định rõ thời điểm cập nhật, phiên bản filter và cách đồng bộ. Nếu một nút bỏ lỡ thao tác thêm, nó có thể trả âm tính cho phần tử đã tồn tại ở hệ thống khác.

## 8. Xóa phần tử và các biến thể

### 8.1. Vì sao Bloom filter chuẩn không xóa trực tiếp được?

Trong filter chuẩn, bit bằng 1 có thể do nhiều phần tử cùng đặt. Nếu xóa một phần tử bằng cách đặt các bit của nó về 0, ta có thể vô tình làm mất dấu một phần tử khác đang dùng chung các bit đó. Phần tử còn tồn tại khi ấy có thể bị báo chắc chắn không tồn tại, tạo ra âm tính giả.

### 8.2. Counting Bloom filter

Counting Bloom filter thay mỗi bit bằng một bộ đếm nhỏ. Khi thêm phần tử, tăng các bộ đếm tại k vị trí; khi xóa một phần tử đã thêm, giảm các bộ đếm tương ứng. Một vị trí được xem là chưa bật khi bộ đếm bằng 0.

Biến thể này hỗ trợ xóa, nhưng cần nhiều bộ nhớ hơn vì mỗi vị trí dùng nhiều bit. Cần tránh giảm bộ đếm cho phần tử chưa từng được thêm, xử lý bộ đếm tràn và bảo đảm các thao tác thêm/xóa được đồng bộ. Xóa sai có thể làm xuất hiện âm tính giả.

### 8.3. Scalable Bloom filter

Khi không biết trước số phần tử cuối cùng hoặc dữ liệu tăng theo thời gian, scalable Bloom filter có thể thêm các filter mới thay vì mở rộng mảng bit hiện có. Mỗi filter mới được cấu hình với sức chứa và xác suất sai riêng. Khi truy vấn, hệ thống kiểm tra các filter đã tạo; chỉ khi tất cả đều trả lời chắc chắn không tồn tại thì mới kết luận vắng mặt. Tổng xác suất dương tính giả cần được kiểm soát theo ngân sách chung của toàn bộ chuỗi filter.

## 9. Các điều kiện để kết quả âm tính đáng tin cậy

Tính chất không có âm tính giả phụ thuộc vào cách vận hành:

- Mọi phần tử cần nhận diện phải được thêm vào đúng filter trước khi dùng filter để loại bỏ truy vấn.
- Thao tác thêm và kiểm tra phải dùng cùng kích thước mảng, số hàm băm, thuật toán, khóa hoặc seed băm và quy ước chuẩn hóa dữ liệu.
- Không được đặt bit về 0 trong Bloom filter chuẩn.
- Filter phải được lưu và truyền nguyên vẹn; lỗi bộ nhớ hoặc đọc sai phiên bản có thể làm thay đổi bit.
- Với hệ thống phân tán, phải xác định mức nhất quán và thời điểm một bản cập nhật trở nên nhìn thấy ở filter được truy vấn.

Nếu dữ liệu có phân biệt chữ hoa chữ thường, chuẩn hóa Unicode, khoảng trắng hoặc định dạng URL, quy tắc chuẩn hóa phải thống nhất trước khi băm. Nếu cùng một giá trị được chuẩn hóa khác nhau ở bước thêm và bước truy vấn, filter có thể trả về âm tính dù hệ thống xem chúng là cùng một khóa.

Ngoài ra, đầu vào do người dùng kiểm soát có thể được tạo nhằm làm tăng va chạm hoặc làm filter nhanh bão hòa. Với môi trường có đối thủ chủ động, cần chọn hàm băm và seed phù hợp, giới hạn tốc độ thêm dữ liệu, giám sát mức bão hòa và không xem xác suất sai lý thuyết là bảo đảm chống tấn công.

## 10. Khi nào nên dùng Bloom filter?

Bloom filter phù hợp khi:

- Số lượng phần tử lớn và bộ nhớ dành cho kiểm tra thành viên bị giới hạn.
- Truy vấn âm tính có giá trị cao vì giúp tránh một thao tác đọc hoặc gọi dịch vụ tốn kém.
- Hệ thống chấp nhận dương tính giả và có nguồn dữ liệu chính xác để xác nhận.
- Số lượng phần tử dự kiến và ngân sách xác suất sai có thể ước lượng.

Không nên dùng Bloom filter làm nguồn kết luận duy nhất khi cần độ chính xác tuyệt đối, cần liệt kê hoặc lấy dữ liệu gốc, cần xóa tùy ý bằng cấu trúc chuẩn, hoặc không thể chấp nhận dương tính giả. Khi cần hỗ trợ xóa, hãy cân nhắc counting Bloom filter và đánh giá chi phí bộ nhớ cũng như quy tắc cập nhật.

Trước khi triển khai, hãy xác định số phần tử dự kiến, xác suất dương tính giả chấp nhận được, chi phí của một lần xác nhận chính xác và cách đồng bộ filter với nguồn dữ liệu. Các thông số đó quyết định kích thước mảng, số hàm băm và việc Bloom filter có thực sự giúp hệ thống tiết kiệm tài nguyên hay không.

## 11. Ghi nhớ

Bloom filter là cấu trúc xác suất cho bài toán kiểm tra thành viên. Nó dùng mảng bit và nhiều hàm băm để trả lời nhanh với bộ nhớ nhỏ. Một bit cần thiết bằng 0 cho biết phần tử chắc chắn chưa được thêm; tất cả bit cần thiết bằng 1 chỉ cho biết phần tử có thể đã được thêm. Dương tính giả là sự đánh đổi có chủ đích, có thể kiểm soát bằng kích thước mảng, số hàm băm và sức chứa dự kiến.

Khi đặt Bloom filter trước bảng băm hoặc cơ sở dữ liệu, hãy dùng nó để sàng lọc truy vấn và giữ nguồn chính xác làm nơi xác nhận. Luôn duy trì cùng quy tắc băm và cập nhật để kết quả âm tính tiếp tục đáng tin cậy.
