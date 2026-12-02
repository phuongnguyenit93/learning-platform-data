# Chuyển mạch gói, chuyển mạch kênh và chia sẻ tài nguyên

Khi nhiều người dùng cùng gọi điện, truy cập web, xem video hoặc truyền tệp qua một hạ tầng mạng, các thiết bị mạng phải quyết định dữ liệu đi theo đường nào và tài nguyên đường truyền được phân chia ra sao. Một liên kết vật lý có dung lượng hữu hạn; nhiều luồng dữ liệu có thể cùng muốn sử dụng liên kết đó tại cùng thời điểm. Cách mạng tổ chức việc kết nối và chia sẻ dung lượng ảnh hưởng trực tiếp đến độ trễ, thông lượng, khả năng đáp ứng khi tải tăng và chi phí vận hành.

Hai mô hình chuyển mạch kinh điển là **chuyển mạch kênh** (*circuit switching*) và **chuyển mạch gói** (*packet switching*). Chuyển mạch kênh thiết lập một kênh logic dành riêng cho phiên liên lạc trong suốt thời gian phiên tồn tại. Chuyển mạch gói chia dữ liệu thành các gói nhỏ, rồi chuyển tiếp từng gói qua các nút mạng; nhiều luồng có thể dùng chung liên kết theo cách ghép kênh thống kê. Mạng thực tế còn kết hợp nhiều cơ chế, nhưng phân biệt hai mô hình này giúp hiểu nền tảng của mạng điện thoại truyền thống, Internet và các dịch vụ truyền thông hiện đại.

Trong kiến thức nền tảng về hệ thống máy tính, chủ đề này kết nối nguyên lý mạng với hàng đợi, lập lịch, quản lý bộ nhớ đệm, điều khiển tắc nghẽn và chất lượng dịch vụ. Những nguyên lý đó cũng xuất hiện trong hệ điều hành và hệ phân tán: nhiều tác vụ cùng tranh chấp một tài nguyên có giới hạn và hệ thống phải quyết định cách phục vụ chúng.

## 1. Vì sao mạng cần chuyển mạch?

Hai thiết bị ở hai đầu mạng thường không nối trực tiếp với nhau bằng một đường truyền vật lý riêng. Dữ liệu đi qua nhiều liên kết và thiết bị trung gian như switch, router hoặc nút chuyển mạch của nhà cung cấp. Các thiết bị trung gian nhận dữ liệu ở một cổng, xác định cổng hoặc đường đi tiếp theo, rồi chuyển dữ liệu đến nút kế tiếp.

**Chuyển mạch** (*switching*) là quá trình lựa chọn và sử dụng đường đi qua mạng để chuyển thông tin từ nguồn đến đích. Một mạng chuyển mạch có thể phục vụ nhiều cặp nguồn–đích bằng cách dùng chung các liên kết và thiết bị trung gian.

Một mạng cần giải quyết ít nhất bốn vấn đề:

- **Đường đi:** dữ liệu cần đi qua những nút và liên kết nào để đến đích?
- **Phân chia tài nguyên:** khi nhiều phiên cùng cần một liên kết, mỗi phiên được cấp dung lượng như thế nào?
- **Điều phối:** khi dữ liệu đến nhanh hơn khả năng truyền đi, thiết bị sẽ xếp hàng, loại bỏ hay ưu tiên gói nào?
- **Chất lượng:** mạng cần đáp ứng mục tiêu nào về thông lượng, độ trễ, biến thiên độ trễ và tỷ lệ mất dữ liệu?

Một liên kết có tốc độ danh nghĩa 100 Mbit/s không thể truyền vô hạn dữ liệu. Nếu nhiều luồng cùng gửi dữ liệu, tổng tốc độ đến có thể vượt quá dung lượng liên kết. Khi đó, mạng phải điều phối việc sử dụng tài nguyên. Chuyển mạch kênh và chuyển mạch gói đưa ra hai cách tổ chức việc điều phối khác nhau.

## 2. Chuyển mạch kênh

**Chuyển mạch kênh** thiết lập một kênh liên lạc logic giữa hai đầu trước khi truyền dữ liệu. Trong thời gian kết nối tồn tại, tài nguyên trên đường đi được dành cho kết nối đó theo một quy tắc đã xác định. Khi kết thúc, kênh được giải phóng để phục vụ kết nối khác.

Mạng điện thoại cố định truyền thống là ví dụ điển hình. Khi người gọi quay số, hệ thống thiết lập đường nối qua các tổng đài. Sau khi kết nối thành công, hai bên có thể trao đổi liên tục; dung lượng đã dành cho cuộc gọi tồn tại ngay cả khi một bên đang im lặng.

### Ba giai đoạn của một kết nối kênh

~~~mermaid
flowchart LR
    A["Yêu cầu kết nối"] --> B["Thiết lập kênh"]
    B --> C["Dành tài nguyên trên đường đi"]
    C --> D["Truyền dữ liệu liên tục"]
    D --> E["Kết thúc phiên"]
    E --> F["Giải phóng tài nguyên"]
~~~

1. **Thiết lập (setup):** mạng xác định đường đi từ nguồn đến đích, kiểm tra khả năng đáp ứng và cấu hình các nút chuyển mạch trên đường đó.
2. **Truyền dữ liệu (data transfer):** sau khi kênh được thiết lập, dữ liệu được truyền qua tài nguyên đã dành cho kết nối. Các nút trung gian không cần quyết định lại toàn bộ đường đi cho từng đơn vị dữ liệu.
3. **Giải phóng (teardown):** khi phiên kết thúc, mạng thu hồi các khe thời gian, tần số hoặc tài nguyên logic đã dành riêng.

### Dành riêng tài nguyên có nghĩa là gì?

Kênh dành riêng không nhất thiết là một sợi cáp vật lý nối thẳng hai người dùng. Một hệ thống có thể chia sẻ môi trường vật lý bằng cách chia tài nguyên thành các phần logic rồi dành một phần cho từng kết nối.

| Kỹ thuật | Cách chia tài nguyên | Ví dụ khái niệm |
|---|---|---|
| Ghép kênh phân chia theo tần số (FDM) | Chia băng thông thành các dải tần khác nhau. | Mỗi kênh sử dụng một dải tần riêng. |
| Ghép kênh phân chia theo thời gian (TDM) | Chia thời gian thành các khe lặp lại; mỗi kênh được cấp khe của mình. | Kênh A dùng khe 1, kênh B dùng khe 2 trong mỗi chu kỳ. |
| Ghép kênh phân chia theo bước sóng (WDM) | Dùng các bước sóng ánh sáng khác nhau trên cùng sợi quang. | Nhiều kênh quang cùng truyền trên một sợi. |

Với TDM đồng bộ, khe của một kênh có thể vẫn được dành theo chu kỳ dù kênh đó tạm thời không có dữ liệu. Điều này tạo ra khả năng dự đoán về dung lượng và thời điểm truyền, nhưng có thể lãng phí tài nguyên khi lưu lượng không liên tục.

### Ưu điểm và hạn chế

**Ưu điểm:**

- Sau khi thiết lập thành công, tài nguyên đã dành cho kết nối nên mức dung lượng có thể dự đoán được.
- Không phải cạnh tranh với lưu lượng khác trên phần tài nguyên đã cấp cho kênh.
- Độ trễ và biến thiên độ trễ có thể ổn định hơn khi hệ thống được thiết kế và tải nằm trong giới hạn dự kiến.
- Phù hợp với mô hình liên lạc liên tục, có tốc độ tương đối ổn định.

**Hạn chế:**

- Có thời gian thiết lập trước khi bắt đầu truyền dữ liệu.
- Kết nối có thể bị từ chối nếu không còn tài nguyên để dành, dù các kênh khác đang tạm thời ít sử dụng.
- Tài nguyên đã cấp có thể bị lãng phí khi người dùng im lặng hoặc không truyền dữ liệu.
- Việc dành tài nguyên cho từng kết nối có thể kém linh hoạt khi số lượng người dùng và lưu lượng thay đổi mạnh.

Một cuộc gọi có thể bị chặn ở giai đoạn thiết lập nếu không còn kênh trống. Đây là hiện tượng **chặn cuộc gọi** (*call blocking*) trong mạng chuyển mạch kênh; tỷ lệ cuộc gọi bị chặn phụ thuộc vào tải và số kênh khả dụng. Sau khi kênh đã được thiết lập, cuộc gọi thường giữ phần tài nguyên được cấp cho đến khi kết thúc, theo chính sách của mạng.

## 3. Chuyển mạch gói

**Chuyển mạch gói** chia thông điệp thành những đơn vị nhỏ gọi là **gói** (*packet*). Mỗi gói mang một phần dữ liệu cùng thông tin điều khiển trong header, chẳng hạn địa chỉ nguồn, địa chỉ đích, loại giao thức, số thứ tự hoặc thông tin phục vụ chuyển tiếp tùy giao thức.

Router hoặc switch nhận đơn vị dữ liệu tương ứng (packet ở lớp mạng hoặc frame ở lớp liên kết), đọc thông tin cần thiết, chọn cổng ra và chuyển tiếp. Nhiều luồng có thể dùng chung một liên kết. Thiết bị thường lưu đơn vị dữ liệu trong bộ đệm đầu ra khi liên kết đang bận rồi truyền chúng theo thứ tự hoặc chính sách lập lịch.

~~~mermaid
flowchart LR
    A["Máy gửi A"] --> R1["Router 1"]
    B["Máy gửi B"] --> R1
    R1 --> Q["Hàng đợi đầu ra"]
    Q --> L["Liên kết dùng chung"]
    L --> R2["Router 2"]
    R2 --> D["Máy nhận"]
    R1 -.-> N["Gói của nhiều luồng được xen kẽ"]
    N -.-> Q
~~~

### Cách một gói đi qua mạng

1. Ứng dụng tạo dữ liệu cần gửi.
2. Các lớp giao thức đóng gói dữ liệu; tầng mạng tạo packet với địa chỉ cần thiết.
3. Thiết bị gửi truyền gói đến nút kế tiếp.
4. Router đọc header, tra bảng chuyển tiếp và chọn cổng ra.
5. Nếu cổng ra đang bận, gói có thể phải chờ trong hàng đợi.
6. Nút kế tiếp lặp lại việc chuyển tiếp cho đến khi gói đến mạng đích.
7. Giao thức ở máy nhận xử lý gói và có thể sắp xếp lại, phát hiện mất dữ liệu hoặc yêu cầu truyền lại nếu giao thức cung cấp cơ chế đó.

Trong mạng chuyển mạch gói kiểu datagram như IP, mỗi gói được chuyển tiếp dựa trên địa chỉ đích và trạng thái định tuyến tại thời điểm xử lý. Các gói thuộc cùng một luồng thường đi cùng tuyến nhưng không có bảo đảm tuyệt đối rằng mọi gói phải đi cùng một đường. Khi định tuyến thay đổi hoặc có nhiều đường khả dụng, các gói có thể đi qua các đường khác nhau và đến đích không đúng thứ tự gửi.

### Lưu trữ và chuyển tiếp

Một mô hình phổ biến là **store-and-forward** (*lưu trữ rồi chuyển tiếp*). Nút mạng nhận đủ gói, kiểm tra phần cần thiết, lưu gói trong bộ đệm rồi mới chuyển tiếp ra cổng tiếp theo. Cách này giúp nút có thể kiểm tra gói và điều phối cổng ra, nhưng tạo thêm độ trễ truyền và có thể thêm độ trễ hàng đợi.

Một số thiết bị có thể dùng cơ chế chuyển tiếp sớm hoặc cut-through trong những điều kiện nhất định. Tuy nhiên, mô hình store-and-forward hữu ích để phân tích cơ bản vì nó làm rõ việc gói phải chiếm thời gian trên từng liên kết và có thể chờ tại từng nút.

### Hai kiểu tổ chức chuyển mạch gói

| Kiểu | Cách hoạt động | Đặc điểm |
|---|---|---|
| Datagram | Mỗi gói được định tuyến độc lập theo địa chỉ đích. | Không cần thiết lập một đường logic cố định trước; gói có thể đi các tuyến khác nhau. IP là ví dụ điển hình. |
| Virtual circuit / đường ảo | Mạng thiết lập trạng thái hoặc nhãn cho một đường logic; các gói đi theo đường đã xác định. | Có giai đoạn thiết lập logic, nhưng dữ liệu vẫn được truyền thành gói. Không đồng nghĩa với một kênh vật lý dành riêng. |

Đường ảo trong mạng gói không tự động có nghĩa là băng thông được dành riêng. Một số công nghệ có thể kết hợp đường ảo với kiểm soát tài nguyên hoặc QoS, nhưng bản thân việc có định danh đường logic không biến nó thành chuyển mạch kênh truyền thống.

### Ưu điểm và hạn chế

**Ưu điểm:**

- Dung lượng liên kết được chia sẻ linh hoạt giữa nhiều luồng.
- Các luồng chỉ chiếm liên kết khi có gói cần truyền; lưu lượng ngắt quãng có thể tận dụng dung lượng còn trống của luồng khác.
- Dễ mở rộng cho nhiều loại ứng dụng và mô hình giao tiếp khác nhau.
- Mạng có thể định tuyến lại khi một liên kết hoặc nút gặp sự cố nếu có tuyến thay thế và giao thức hội tụ phù hợp.

**Hạn chế:**

- Gói có thể phải chờ trong hàng đợi khi nhiều luồng cùng sử dụng một cổng ra.
- Độ trễ, jitter và tỷ lệ mất gói có thể thay đổi theo tải.
- Gói có thể đến sai thứ tự hoặc không đến; tầng giao thức cao hơn có thể phải phát hiện và xử lý.
- Header của từng gói tạo overhead; các thiết bị phải xử lý và chuyển tiếp số lượng gói lớn.
- Khi lưu lượng vượt quá dung lượng trong thời gian dài, hàng đợi tăng, gói bị loại bỏ và hiệu năng giảm.

## 4. Chia sẻ tài nguyên và ghép kênh thống kê

Một liên kết mạng có tốc độ hữu hạn, ví dụ 1 Gbit/s. Nếu chỉ một luồng sử dụng liên kết, luồng đó có thể dùng gần hết dung lượng sau khi trừ overhead. Khi nhiều luồng cùng hoạt động, chúng phải chia sẻ dung lượng này.

Trong chuyển mạch gói, mạng thường dùng **ghép kênh thống kê** (*statistical multiplexing*). Các gói của nhiều luồng được đưa vào cùng một hàng đợi hoặc các hàng đợi được lập lịch trên cùng cổng ra. Khi một luồng tạm dừng, luồng khác có thể sử dụng phần dung lượng đang trống.

Điểm mạnh của cách chia sẻ này xuất phát từ đặc tính lưu lượng dữ liệu: nhiều ứng dụng không gửi dữ liệu liên tục ở tốc độ cực đại. Một người đọc trang web có thể tạo ra một đợt yêu cầu rồi chờ phản hồi; một máy khác có thể tải tệp trong lúc đó. Mạng tận dụng các khoảng thời gian nhàn rỗi thay vì giữ sẵn một phần dung lượng cho từng phiên.

### Ví dụ về ghép kênh thống kê

Giả sử một liên kết có dung lượng 10 Mbit/s và có ba luồng. Tốc độ trung bình và tốc độ trong đợt tăng tải của từng luồng như sau:

- Luồng A: trung bình 2 Mbit/s, có đợt tăng lên 6 Mbit/s.
- Luồng B: trung bình 1 Mbit/s, có đợt tăng lên 5 Mbit/s.
- Luồng C: trung bình 2 Mbit/s, có đợt tăng lên 4 Mbit/s.

Tốc độ trung bình của ba luồng là 5 Mbit/s, thấp hơn dung lượng liên kết 10 Mbit/s. Nếu các đợt tăng tốc không trùng nhau thường xuyên, nhiều thời điểm tổng lưu lượng vẫn nằm trong giới hạn. Ghép kênh thống kê cho phép các luồng tận dụng dung lượng của nhau.

Tuy nhiên, nếu cả ba luồng cùng tăng tốc trong một khoảng thời gian, tổng lưu lượng có thể lên đến 15 Mbit/s. Khi đó, dữ liệu đến hàng đợi nhanh hơn tốc độ liên kết có thể phục vụ. Hàng đợi tăng cho đến khi lưu lượng giảm hoặc bộ đệm đầy; khi bộ đệm đầy, một số gói bị loại bỏ.

Điều này cho thấy **lưu lượng trung bình thấp hơn dung lượng không đảm bảo không có tắc nghẽn**. Sự trùng hợp của các đợt gửi, kích thước bộ đệm và chính sách lập lịch cũng ảnh hưởng đến trải nghiệm.

### Dung lượng, thông lượng và mức sử dụng

Các khái niệm sau không nên dùng thay thế cho nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| Bandwidth / link capacity | Tốc độ bit tối đa mà liên kết có thể truyền theo đặc tính kỹ thuật. |
| Offered load | Tổng tốc độ dữ liệu được đưa đến tài nguyên cần sử dụng. |
| Throughput | Tốc độ dữ liệu thực tế được chuyển thành công qua một điểm hoặc toàn đường truyền. |
| Goodput | Tốc độ dữ liệu hữu ích của ứng dụng, không tính header, retransmission và overhead giao thức. |
| Utilization | Tỷ lệ thời gian hoặc dung lượng tài nguyên đang được sử dụng. |

Nếu offered load liên tục vượt quá link capacity, không thể duy trì tất cả dữ liệu đầu vào. Mạng phải loại bỏ, trì hoãn hoặc điều tiết lưu lượng. Throughput hữu ích không thể tăng vô hạn chỉ bằng cách gửi thêm dữ liệu vào liên kết đã bão hòa.

### Overhead của gói

Mỗi gói thường có header ở nhiều lớp. Nếu ứng dụng gửi một lượng dữ liệu nhỏ, phần header có thể chiếm tỷ lệ đáng kể so với payload. Ví dụ, một gói Ethernet mang packet IP và segment TCP/UDP có nhiều trường điều khiển ở các lớp khác nhau. Các header cần thiết để chuyển tiếp và xử lý dữ liệu, nhưng chúng tiêu thụ băng thông và tài nguyên xử lý.

Chia dữ liệu thành gói nhỏ giúp chia sẻ đường truyền linh hoạt và giảm thời gian một gói lớn chiếm liên kết. Đổi lại, số lượng gói tăng có thể làm tăng chi phí xử lý header, tra cứu bảng và ngắt hoặc sự kiện xử lý tại thiết bị.

## 5. Độ trễ trong mạng chuyển mạch gói

Thời gian một gói đi từ nguồn đến đích thường gồm nhiều thành phần. Mô hình cơ bản chia độ trễ tại mỗi chặng thành bốn phần:

1. **Độ trễ xử lý (processing delay):** thời gian thiết bị kiểm tra header, tra bảng chuyển tiếp và thực hiện thao tác cần thiết.
2. **Độ trễ hàng đợi (queuing delay):** thời gian gói chờ các gói trước được truyền.
3. **Độ trễ truyền (transmission delay):** thời gian đưa toàn bộ bit của gói lên liên kết.
4. **Độ trễ lan truyền (propagation delay):** thời gian tín hiệu truyền qua môi trường vật lý từ đầu này đến đầu kia.

Độ trễ truyền được tính gần đúng:

\[
d_{\text{trans}} = \frac{L}{R}
\]

Trong đó:

- \(L\) là độ dài gói tính bằng bit.
- \(R\) là tốc độ liên kết tính bằng bit/giây.

Độ trễ lan truyền được tính:

\[
d_{\text{prop}} = \frac{d}{v}
\]

Trong đó \(d\) là chiều dài đường truyền và \(v\) là tốc độ lan truyền tín hiệu trong môi trường đó. Tốc độ lan truyền phụ thuộc môi trường vật lý; nó không đồng nhất với tốc độ bit của liên kết.

Độ trễ đầu-cuối có thể mô hình hóa bằng tổng độ trễ ở các nút và liên kết:

\[
D_{\text{end-to-end}} \approx
\sum_i \left(d_{\text{proc},i} + d_{\text{queue},i}
+ d_{\text{trans},i} + d_{\text{prop},i}\right)
\]

Đây là mô hình đơn giản để phân tích. Giao thức, đường đi, cơ chế chuyển tiếp, tải mạng và việc truyền lại có thể làm thời gian thực tế phức tạp hơn.

### Ví dụ tính độ trễ truyền

Một gói có kích thước 1.500 byte được gửi qua liên kết 10 Mbit/s. Bỏ qua overhead ngoài kích thước gói đã cho:

\[
L = 1.500 \times 8 = 12.000\ \text{bit}
\]

\[
d_{\text{trans}} = \frac{12.000}{10.000.000}
= 0,0012\ \text{s} = 1,2\ \text{ms}
\]

Nghĩa là cần khoảng 1,2 ms để đưa toàn bộ gói lên liên kết 10 Mbit/s. Con số này không phải tổng thời gian gói đến đích. Gói còn có thể chịu độ trễ lan truyền, xử lý và chờ hàng đợi tại các nút.

### Jitter và mất gói

**Jitter** là sự biến thiên độ trễ giữa các gói hoặc giữa các lần nhận dữ liệu. Một gói có thể đến sau 20 ms, gói kế tiếp sau 35 ms rồi gói tiếp theo sau 22 ms. Với truyền tệp, bộ đệm và cơ chế sắp xếp lại dữ liệu có thể che bớt biến thiên thời điểm đến; cơ chế truyền lại giúp khôi phục dữ liệu bị mất nhưng có thể kéo dài thời gian hoàn thành. Với thoại hoặc video thời gian thực, jitter lớn có thể làm âm thanh giật hoặc hình ảnh không đều nếu bộ đệm phát không bù được.

**Mất gói** xảy ra khi gói không đến đích hoặc bị loại bỏ trên đường đi. Nguyên nhân có thể là bộ đệm đầy, lỗi đường truyền, thiết bị hỏng, chính sách lọc hoặc thay đổi tuyến. UDP không tự bảo đảm truyền lại; TCP có cơ chế phát hiện mất dữ liệu và truyền lại theo quy tắc của giao thức.

### Vì sao gói có thể đến sai thứ tự?

Trong mạng datagram, các gói có thể gặp mức hàng đợi khác nhau hoặc đi qua các tuyến khác nhau. Một gói gửi sau có thể đến trước gói gửi trước. Giao thức vận chuyển như TCP dùng số thứ tự để sắp xếp lại dữ liệu theo luồng byte và xử lý việc truyền lại. Ứng dụng dùng UDP nếu cần thứ tự phải tự định nghĩa cơ chế phù hợp hoặc sử dụng giao thức cấp cao hơn cung cấp tính năng đó.

## 6. Tắc nghẽn và điều phối hàng đợi

**Tắc nghẽn** (*congestion*) xuất hiện khi tổng nhu cầu sử dụng tài nguyên vượt quá khả năng phục vụ của một hay nhiều nút hoặc liên kết. Tắc nghẽn có thể xảy ra ở cổng ra router, liên kết truy cập, bộ xử lý gói, bảng trạng thái hoặc một dịch vụ mạng có giới hạn khác.

Khi gói đến hàng đợi nhanh hơn tốc độ phục vụ, chiều dài hàng đợi tăng. Hàng đợi dài làm tăng độ trễ; nếu bộ đệm đầy, gói mới hoặc gói đã xếp hàng có thể bị loại bỏ tùy chính sách. Mất gói có thể khiến giao thức vận chuyển gửi lại dữ liệu, làm tải tăng thêm nếu không có cơ chế điều khiển phù hợp.

### FIFO

FIFO (*First In, First Out*) phục vụ gói theo thứ tự đến: gói vào trước được gửi trước. Đây là cách đơn giản, dễ triển khai và phù hợp với nhiều trường hợp. Tuy nhiên, một luồng gửi nhiều gói hoặc gói lớn có thể chiếm phần lớn thời gian phục vụ, khiến các luồng khác phải chờ.

### Hàng đợi ưu tiên

Hàng đợi ưu tiên phân loại lưu lượng thành các lớp rồi phục vụ lớp ưu tiên cao trước. Cách này giúp gói thoại hoặc điều khiển nhạy độ trễ được xử lý sớm hơn. Nếu lớp ưu tiên cao chiếm tài nguyên liên tục và không bị giới hạn, các lớp ưu tiên thấp có thể bị đói tài nguyên (*starvation*).

### Lập lịch công bằng

Các thuật toán lập lịch như Round Robin hoặc Weighted Fair Queuing (WFQ) chia cơ hội truyền giữa các hàng đợi hoặc luồng. Với lập lịch có trọng số, một lớp có thể được cấp tỷ lệ dung lượng lớn hơn lớp khác theo chính sách. Mục tiêu là kiểm soát việc chia sẻ và tránh một luồng chiếm toàn bộ tài nguyên.

### Quản lý bộ đệm và loại bỏ gói

Nếu chỉ loại bỏ gói khi bộ đệm đầy, nhiều luồng TCP có thể cùng phản ứng với mất gói và giảm tốc độ gần như đồng thời. Các kỹ thuật quản lý hàng đợi chủ động có thể đánh dấu hoặc loại bỏ gói trước khi bộ đệm đạt giới hạn để báo hiệu tắc nghẽn sớm hơn. Một ví dụ kinh điển là RED (*Random Early Detection*); các hệ thống hiện đại có nhiều thuật toán quản lý hàng đợi khác.

### Điều khiển luồng và điều khiển tắc nghẽn

Hai cơ chế này giải quyết hai vấn đề khác nhau:

- **Điều khiển luồng (flow control):** ngăn bên gửi làm bên nhận quá tải. Cơ chế thường dựa trên khả năng tiếp nhận hoặc dung lượng bộ đệm của bên nhận.
- **Điều khiển tắc nghẽn (congestion control):** điều chỉnh tốc độ gửi để giảm nguy cơ làm quá tải mạng trên đường truyền.

TCP có cả cơ chế điều khiển luồng, thường thông qua cửa sổ nhận, và cơ chế điều khiển tắc nghẽn, điều chỉnh cửa sổ tắc nghẽn theo tín hiệu mạng. Một bên nhận còn nhiều bộ nhớ không có nghĩa là mạng giữa hai đầu còn đủ dung lượng.

## 7. Chất lượng dịch vụ và bảo đảm tài nguyên

**Chất lượng dịch vụ** (*Quality of Service — QoS*) là tập hợp cơ chế để phân loại, ưu tiên, điều tiết hoặc dành tài nguyên cho các loại lưu lượng theo yêu cầu. Những ứng dụng khác nhau quan tâm đến các thuộc tính khác nhau:

| Ứng dụng | Thuộc tính thường quan trọng |
|---|---|
| Thoại và hội nghị video thời gian thực | Độ trễ thấp, jitter thấp, mất gói thấp. |
| Truyền tệp lớn | Thông lượng cao, độ tin cậy và khả năng truyền lại. |
| Truy vấn tương tác | Thời gian phản hồi ổn định và ngắn. |
| Sao lưu nền | Thông lượng tốt nhưng có thể chấp nhận độ trễ cao hơn. |
| Gói điều khiển mạng | Độ tin cậy và khả năng được xử lý kịp thời. |

QoS có thể dùng phân loại gói, đánh dấu lớp dịch vụ, hàng đợi ưu tiên, lập lịch có trọng số, shaping, policing và admission control.

### Shaping và policing

- **Traffic shaping:** làm mượt lưu lượng bằng cách giữ lại và phát dữ liệu theo tốc độ hoặc mẫu đã định. Shaping có thể làm giảm burst nhưng thường thêm thời gian chờ.
- **Traffic policing:** đo lưu lượng so với chính sách; gói vượt ngưỡng có thể bị loại bỏ hoặc đánh dấu lại.

Hai cơ chế đều giúp thực thi chính sách lưu lượng, nhưng cách phản ứng khác nhau. Shaping trì hoãn gói để điều chỉnh tốc độ; policing thường không giữ gói để chờ truyền sau.

### Admission control

Admission control quyết định có chấp nhận một luồng hoặc phiên mới hay không dựa trên tài nguyên và cam kết dịch vụ. Nếu hệ thống đã gần giới hạn, từ chối một phiên mới có thể giúp giữ chất lượng cho các phiên đã được chấp nhận. Đây là ý tưởng có liên hệ với việc từ chối cuộc gọi khi không còn kênh trong chuyển mạch kênh.

### QoS không tự tạo thêm dung lượng

Ưu tiên chỉ quyết định gói nào được phục vụ trước khi tài nguyên bị tranh chấp. Nó không làm tăng tốc độ vật lý của liên kết. Nếu mọi lớp đều gửi nhiều hơn khả năng phục vụ, ít nhất một lớp sẽ phải chịu trễ, mất gói hoặc bị điều tiết. Muốn có cam kết chất lượng, cần kết hợp QoS với kiểm soát tải, dung lượng dự phòng, admission control và cấu hình nhất quán trên toàn đường đi.

## 8. So sánh chuyển mạch kênh và chuyển mạch gói

| Tiêu chí | Chuyển mạch kênh | Chuyển mạch gói |
|---|---|---|
| Thiết lập | Thường phải thiết lập kênh trước khi truyền. | Mạng datagram có thể gửi gói mà không thiết lập đường riêng trước. |
| Tài nguyên | Dành một phần tài nguyên cho kết nối trong thời gian phiên. | Chia sẻ liên kết giữa các luồng theo nhu cầu và chính sách. |
| Đơn vị truyền | Luồng bit liên tục qua kênh đã thiết lập. | Các gói có header và payload. |
| Sử dụng dung lượng | Có thể lãng phí khi kênh dành riêng không có dữ liệu. | Tận dụng khoảng trống giữa các đợt gửi của nhiều luồng. |
| Độ trễ | Có thời gian thiết lập; sau đó có thể dự đoán hơn khi tài nguyên được dành ổn định. | Không cần thiết lập kênh riêng trong datagram, nhưng có thể phát sinh chờ hàng đợi và jitter. |
| Khi tải cao | Có thể từ chối kết nối mới khi hết kênh. | Hàng đợi tăng, độ trễ tăng và có thể mất gói khi quá tải. |
| Khả năng định tuyến | Đường logic thường được giữ trong phiên. | Đường datagram có thể thay đổi theo định tuyến và trạng thái mạng. |
| Ví dụ điển hình | Mạng điện thoại chuyển mạch kênh truyền thống. | Internet dựa trên IP. |

Không nên hiểu bảng này như một ranh giới tuyệt đối giữa mọi công nghệ. Mạng hiện đại có thể dùng gói ở lớp này và dành trước tài nguyên ở lớp khác. Một mạng gói có thể cung cấp QoS hoặc đường ảo; một hệ thống quang có thể dùng ghép kênh bước sóng để tạo các kênh logic. Điều quan trọng là xác định **ở lớp nào tài nguyên được dành riêng, ở lớp nào các gói cạnh tranh dùng chung liên kết, và cam kết nào thực sự được thực thi**.

## 9. Ví dụ thực tế: cuộc gọi thoại và tải tệp

Hãy so sánh hai ứng dụng cùng đi qua một liên kết truy cập:

- Một cuộc gọi thoại cần gửi các mẫu âm thanh đều đặn. Nếu gói đến quá muộn, ứng dụng có thể không kịp phát dù dữ liệu cuối cùng vẫn đến.
- Một lượt tải tệp cần chuyển đủ dữ liệu và có thể chấp nhận thời gian truyền dài hơn. Giao thức tin cậy có thể truyền lại phần bị mất.

### Nếu dùng chuyển mạch kênh

Mạng thiết lập một kênh với tài nguyên dành riêng cho cuộc gọi. Khi người nói im lặng, phần tài nguyên đã cấp có thể vẫn bị giữ. Nếu không còn kênh trống, cuộc gọi mới có thể bị từ chối ngay từ đầu. Đổi lại, cuộc gọi đang hoạt động có dung lượng được dự đoán theo cấu hình kênh.

### Nếu dùng chuyển mạch gói

Gói thoại và gói tải tệp có thể cùng đi qua một liên kết. Khi tải tệp gửi nhiều gói liên tục, gói thoại có thể phải chờ trong hàng đợi. Nếu hàng đợi quá dài, thoại bị tăng trễ và jitter. Mạng có thể phân loại gói thoại vào hàng đợi ưu tiên hoặc cấp trọng số phù hợp, đồng thời giới hạn lưu lượng nền để bảo vệ trải nghiệm.

Ví dụ này cho thấy chuyển mạch gói linh hoạt trong chia sẻ tài nguyên, nhưng chất lượng của ứng dụng nhạy thời gian phụ thuộc vào cơ chế quản lý hàng đợi, QoS và điều khiển tắc nghẽn. Chỉ đánh dấu gói là “ưu tiên cao” ở một router không đủ nếu các nút khác trên đường đi không áp dụng chính sách tương thích.

## 10. Bài toán dung lượng và hàng đợi

Giả sử một liên kết có dung lượng 10 Mbit/s. Trong một khoảng thời gian ngắn, hai luồng cùng gửi dữ liệu với tốc độ:

- Luồng A: 8 Mbit/s.
- Luồng B: 6 Mbit/s.

Tổng tốc độ đến là 14 Mbit/s, cao hơn dung lượng 10 Mbit/s. Nếu tình trạng này kéo dài, hàng đợi tăng với tốc độ xấp xỉ 4 Mbit/s trước khi xét overhead và chính sách loại bỏ. Bộ đệm hữu hạn sẽ đầy nếu không có điều tiết hoặc giảm tải.

Nếu lưu lượng trung bình của A và B lần lượt là 3 Mbit/s và 2 Mbit/s, tổng trung bình chỉ 5 Mbit/s. Khi hai luồng không thường xuyên bùng phát cùng lúc, liên kết có thể phục vụ chúng hiệu quả. Tuy vậy, những đợt burst trùng nhau vẫn có thể tạo hàng đợi tạm thời.

Một cách mô hình hóa hàng đợi đơn giản:

~~~text
Tốc độ thay đổi hàng đợi
    = tốc độ dữ liệu đến - tốc độ dữ liệu được phục vụ
~~~

Nếu tốc độ đến nhỏ hơn tốc độ phục vụ, hàng đợi có xu hướng giảm. Nếu tốc độ đến lớn hơn tốc độ phục vụ, hàng đợi tăng cho đến khi lưu lượng thay đổi hoặc bộ đệm đầy. Trong thực tế, gói có kích thước khác nhau, nhiều hàng đợi và chính sách lập lịch có thể làm diễn biến phức tạp hơn.

### Một phép tính thời gian truyền

Giả sử ứng dụng cần gửi 8 MB dữ liệu qua liên kết 10 Mbit/s. Nếu dùng quy ước 1 MB = 1.000.000 byte và bỏ qua mọi overhead, thời gian lý tưởng là:

\[
T = \frac{8 \times 8.000.000}{10.000.000}
= 6,4\ \text{s}
\]

Thời gian thực tế thường dài hơn do header, xác nhận, truyền lại, giới hạn tốc độ ở các chặng khác, thời gian chờ hàng đợi và các tác vụ xử lý. Nếu 10 Mbit/s là dung lượng của một liên kết dùng chung, tốc độ mà một ứng dụng nhận được còn phụ thuộc các luồng khác và chính sách chia sẻ.

## 11. Các công nghệ thực tế kết hợp nhiều cơ chế

Hai mô hình chuyển mạch giúp giải thích nguyên lý, nhưng mạng thực tế thường phân lớp và kết hợp nhiều kỹ thuật.

- **Ethernet:** switch Ethernet chuyển tiếp frame dựa trên địa chỉ MAC trong miền lớp liên kết. Nhiều luồng có thể cùng tranh chấp dung lượng của một cổng ra hoặc liên kết dùng chung; switch có thể có hàng đợi và chính sách QoS.
- **IP:** router chuyển tiếp packet dựa trên địa chỉ IP và bảng định tuyến. Mô hình IP datagram không yêu cầu thiết lập một kênh dành riêng cho từng luồng trước khi gửi.
- **TCP và UDP:** là các giao thức vận chuyển cung cấp cách giao tiếp khác nhau trên mạng gói. TCP cung cấp luồng byte tin cậy, có thứ tự và điều khiển tắc nghẽn; UDP cung cấp dịch vụ datagram đơn giản, để ứng dụng quyết định cơ chế bổ sung nếu cần.
- **MPLS:** dùng nhãn để chuyển tiếp gói theo các đường chuyển mạch nhãn. Đường nhãn có thể hỗ trợ kỹ thuật lưu lượng và QoS; việc có đường nhãn không tự động đồng nghĩa với băng thông được dành riêng.
- **Mạng quang:** có thể dùng WDM để mang nhiều kênh bước sóng trên cùng sợi quang, đồng thời các lớp cao hơn vẫn truyền dữ liệu dạng gói.
- **Mạng di động:** có thể dùng tài nguyên vô tuyến được lập lịch theo thời gian, tần số và các đơn vị tài nguyên; các luồng gói được phân bổ động theo điều kiện vô tuyến và chính sách QoS.

Vì vậy, khi phân tích một dịch vụ, cần xem xét từng lớp: ứng dụng tạo dữ liệu gì, tầng vận chuyển có bảo đảm gì, tầng mạng định tuyến ra sao, tầng liên kết chia sẻ môi trường như thế nào và lớp vật lý cung cấp dung lượng gì.

## 12. Những nhầm lẫn thường gặp

- **Cho rằng chuyển mạch kênh luôn có một dây riêng:** tài nguyên có thể được chia thành khe thời gian, dải tần hoặc bước sóng; kênh là phần tài nguyên logic được dành cho phiên.
- **Cho rằng chuyển mạch gói không có thiết lập:** mạng datagram IP không cần thiết lập đường riêng cho từng luồng, nhưng các giao thức khác có thể thiết lập trạng thái hoặc đường logic.
- **Đồng nhất đường ảo với chuyển mạch kênh:** virtual circuit vẫn truyền các gói và không mặc nhiên dành riêng dung lượng vật lý.
- **Cho rằng thông lượng trung bình thấp hơn dung lượng thì không thể tắc nghẽn:** các đợt burst có thể trùng nhau và làm hàng đợi đầy trong thời gian ngắn.
- **Nhầm độ trễ truyền với độ trễ lan truyền:** độ trễ truyền phụ thuộc kích thước gói và tốc độ bit; độ trễ lan truyền phụ thuộc khoảng cách và môi trường.
- **Cho rằng QoS làm tăng băng thông:** QoS phân loại và điều phối cách dùng dung lượng sẵn có; nó không làm tăng dung lượng vật lý.
- **Nhầm điều khiển luồng với điều khiển tắc nghẽn:** điều khiển luồng bảo vệ bên nhận; điều khiển tắc nghẽn bảo vệ mạng trên đường truyền.
- **Cho rằng TCP loại bỏ hoàn toàn mất gói:** TCP có thể phát hiện và truyền lại dữ liệu mất, nhưng việc đó tiêu tốn thời gian và tài nguyên; ứng dụng vẫn chịu ảnh hưởng bởi độ trễ.

## 13. Tự kiểm tra mức độ hiểu

Hãy thử giải thích hoặc tính toán các tình huống sau:

1. Vì sao mạng chuyển mạch kênh cần giai đoạn thiết lập trước khi truyền dữ liệu?
2. Nếu một kênh TDM được dành cho cuộc gọi nhưng người dùng im lặng, tài nguyên có thể được sử dụng như thế nào?
3. Vì sao ghép kênh thống kê giúp tận dụng dung lượng tốt khi lưu lượng của nhiều ứng dụng có tính ngắt quãng?
4. Một router có cổng ra 20 Mbit/s nhận tổng lưu lượng 25 Mbit/s trong vài giây. Hàng đợi có xu hướng thay đổi thế nào?
5. Một gói 2.000 byte đi qua liên kết 8 Mbit/s. Thời gian truyền gói xấp xỉ bao nhiêu nếu bỏ qua overhead?
6. Vì sao gói thoại có thể cần ưu tiên hàng đợi hơn gói tải tệp?
7. Phân biệt điều khiển luồng và điều khiển tắc nghẽn bằng một ví dụ.
8. Một đường ảo trong mạng gói có nhất thiết bảo đảm dung lượng không? Vì sao?
9. Tại sao việc chỉ cấu hình QoS ở router đầu tiên chưa chắc bảo đảm chất lượng đầu-cuối?
10. Trong mạng thực tế, Ethernet, IP, TCP/UDP và mạng quang đóng vai trò ở những lớp nào?

Nếu có thể giải thích được cách tài nguyên được dành riêng hoặc chia sẻ, dự đoán được điều gì xảy ra khi tải vượt dung lượng, và phân biệt các loại độ trễ, bạn đã nắm được những nguyên lý chính của hai mô hình chuyển mạch.

## Kết luận

Chuyển mạch kênh thiết lập một kênh logic và dành tài nguyên cho phiên liên lạc trong thời gian kết nối. Cách này giúp dự đoán dung lượng và chất lượng sau khi kết nối được chấp nhận, nhưng có thể lãng phí tài nguyên khi lưu lượng không liên tục và có thể từ chối phiên mới khi hết kênh.

Chuyển mạch gói chia dữ liệu thành các gói và cho nhiều luồng cùng sử dụng liên kết. Ghép kênh thống kê tận dụng các khoảng thời gian nhàn rỗi, giúp mạng linh hoạt và hiệu quả với lưu lượng biến động. Đổi lại, gói có thể phải chờ, bị mất hoặc đến sai thứ tự; mạng cần hàng đợi, lập lịch, điều khiển tắc nghẽn và QoS để quản lý việc chia sẻ.

Khi hiểu mối quan hệ giữa dung lượng, tải đến, hàng đợi, độ trễ và chính sách phục vụ, người học có thể giải thích vì sao một liên kết nhanh vẫn có thể gây trễ, vì sao cuộc gọi thời gian thực cần được điều phối khác với truyền tệp, và cách các lớp mạng phối hợp để cung cấp dịch vụ cho nhiều ứng dụng cùng lúc.
