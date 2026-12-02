# Thanh ghi, cache, RAM và lưu trữ trong tháp phân cấp bộ nhớ

## 1. Vì sao máy tính cần nhiều tầng bộ nhớ?

CPU có thể thực hiện phép toán rất nhanh, nhưng dữ liệu cần cho phép toán phải được đưa đến nơi CPU có thể đọc. Nếu mọi lần đọc đều phải chờ thiết bị lưu trữ, phần lớn thời gian CPU sẽ bị lãng phí để đợi dữ liệu. Ngược lại, dùng một loại bộ nhớ vừa cực nhanh, vừa có dung lượng rất lớn, vừa rẻ và giữ dữ liệu khi mất điện là điều không thực tế.

Máy tính giải quyết sự đánh đổi đó bằng **phân cấp bộ nhớ**: đặt một lượng nhỏ bộ nhớ rất nhanh gần CPU, các tầng lớn hơn và chậm hơn ở phía dưới, rồi dùng thiết bị lưu trữ bền vững cho dữ liệu dài hạn. Dữ liệu thường được sao chép giữa các tầng khi cần. Những gì được dùng thường xuyên hoặc vừa được dùng có cơ hội nằm ở tầng nhanh hơn.

Một hình dung khái quát:

~~~mermaid
flowchart TB
    CPU["CPU"]
    REG["Thanh ghi<br/>rất nhỏ · nhanh nhất"]
    L1["Cache L1"]
    L2["Cache L2"]
    L3["Cache L3"]
    RAM["RAM / bộ nhớ chính"]
    SSD["SSD"]
    HDD["HDD và lưu trữ dung lượng lớn"]

    CPU --> REG --> L1 --> L2 --> L3 --> RAM --> SSD --> HDD
~~~

Sơ đồ biểu diễn xu hướng chung, không phải sơ đồ bắt buộc của mọi máy tính. Một số CPU không có cache L3; cache có thể được chia sẻ giữa các lõi hoặc tổ chức theo cách khác; hệ thống có thể dùng nhiều loại thiết bị lưu trữ. Khi đi từ trên xuống, dung lượng thường tăng, thời gian truy cập thường dài hơn và chi phí trên mỗi bit thường giảm.

Phân cấp bộ nhớ là một chủ đề trung tâm của môn **Computer Science System Foundations**. Nó kết nối cách CPU thực thi lệnh với cách chương trình, hệ điều hành và thiết bị lưu trữ phối hợp để đạt hiệu năng và độ tin cậy.

## 2. Nhìn toàn cảnh các tầng

Các con số dưới đây chỉ là khoảng tham khảo để hiểu chênh lệch về quy mô. Chúng thay đổi theo kiến trúc CPU, xung nhịp, loại RAM, thiết bị lưu trữ, tải hệ thống và cách đo. Không nên dùng chúng làm thông số cam kết cho một máy cụ thể.

| Tầng | Dung lượng thường gặp | Đặc điểm truy cập | Vai trò chính |
|---|---:|---|---|
| Thanh ghi CPU | Hàng chục thanh ghi kiến trúc, tùy tập lệnh; CPU có thể có nhiều thanh ghi vật lý hơn | Thường chỉ vài chu kỳ CPU hoặc ít hơn | Giữ toán hạng, địa chỉ và kết quả trung gian đang được CPU xử lý |
| Cache L1 | Vài chục KB mỗi lõi, thường tách cache lệnh và dữ liệu | Vài chu kỳ CPU | Phục vụ những truy cập gần CPU nhất |
| Cache L2 | Vài trăm KB đến vài MB mỗi lõi hoặc cụm lõi | Nhiều chu kỳ hơn L1 | Giữ tập dữ liệu lớn hơn L1 |
| Cache L3 hoặc cache mức cuối | Vài MB đến hàng chục MB, thường được nhiều lõi chia sẻ | Chậm hơn L2 nhưng thường nhanh hơn RAM | Giảm số lần phải truy cập RAM |
| RAM | Vài GB đến hàng trăm GB hoặc hơn | Thường ở mức hàng chục đến hơn một trăm nano giây | Chứa mã và dữ liệu của các tiến trình đang hoạt động |
| SSD | Hàng trăm GB đến nhiều TB | Thường ở mức micro giây cho truy cập khối, tùy thiết bị và tải | Lưu hệ điều hành, ứng dụng và tệp lâu dài |
| HDD | Hàng trăm GB đến nhiều TB | Truy cập ngẫu nhiên thường ở mức mili giây | Lưu trữ dung lượng lớn với chi phí thấp hơn |

Một nano giây bằng một phần tỷ giây; một micro giây bằng một phần triệu giây; một mili giây bằng một phần nghìn giây. Vì vậy, truy cập lưu trữ có thể chậm hơn RAM nhiều bậc độ lớn. Các tầng này cũng khác nhau về cách truy cập: thanh ghi được CPU chỉ định trực tiếp trong lệnh, cache và RAM hỗ trợ truy cập theo địa chỉ bộ nhớ, còn SSD và HDD thường được hệ điều hành quản lý thông qua hệ thống tệp và các yêu cầu vào/ra.

## 3. Thanh ghi: nơi CPU làm việc trực tiếp

**Thanh ghi (register)** là vùng lưu trữ dung lượng rất nhỏ nằm bên trong CPU. Lệnh máy có thể chỉ rõ thanh ghi nguồn và thanh ghi đích để CPU lấy toán hạng, thực hiện phép toán rồi ghi kết quả. Ví dụ, một lệnh cộng có thể cộng giá trị trong hai thanh ghi và đặt kết quả vào một thanh ghi khác.

Thanh ghi thường giữ:

- Số nguyên, số dấu phẩy động và dữ liệu vector mà lệnh đang xử lý.
- Địa chỉ dùng để truy cập dữ liệu hoặc chuyển điều khiển.
- Trạng thái thực thi như bộ đếm chương trình, con trỏ ngăn xếp và cờ điều kiện, tùy kiến trúc.
- Các giá trị trung gian của một phép tính.

Kiến trúc tập lệnh quy định tập **thanh ghi kiến trúc** mà chương trình máy có thể quan sát và sử dụng. Một số CPU còn có nhiều thanh ghi vật lý hơn số thanh ghi kiến trúc và ánh xạ chúng bằng kỹ thuật đổi tên thanh ghi (register renaming). Cách này giúp CPU thực hiện nhiều lệnh độc lập cùng lúc mà vẫn giữ đúng kết quả theo kiến trúc.

Thanh ghi không phải là nơi chứa toàn bộ dữ liệu của chương trình. Khi dữ liệu không còn nằm trong thanh ghi, CPU có thể phải lấy nó từ cache hoặc RAM. Trình biên dịch và CPU đều góp phần quyết định giá trị nào được giữ trong thanh ghi tại một thời điểm.

## 4. Cache: giữ bản sao dữ liệu gần CPU

**Cache** là bộ nhớ tốc độ cao giữ bản sao của một phần dữ liệu hoặc lệnh ở tầng thấp hơn. Khi CPU cần một địa chỉ, phần cứng cache kiểm tra xem dữ liệu tương ứng đã có trong cache chưa:

- **Cache hit**: dữ liệu đã có ở tầng đang kiểm tra; CPU có thể lấy dữ liệu mà không cần đi xuống tầng thấp hơn.
- **Cache miss**: dữ liệu chưa có; hệ thống phải tìm ở tầng tiếp theo và có thể đưa một khối dữ liệu mới vào cache.

Cache khai thác hai dạng **tính cục bộ (locality)**:

1. **Cục bộ theo thời gian (temporal locality):** dữ liệu vừa được dùng có khả năng sớm được dùng lại. Ví dụ, biến đếm trong một vòng lặp thường được đọc và cập nhật nhiều lần.
2. **Cục bộ theo không gian (spatial locality):** khi một địa chỉ được dùng, các địa chỉ gần nó có khả năng cũng sớm được dùng. Ví dụ, chương trình duyệt tuần tự các phần tử liên tiếp của một mảng.

Cache thường di chuyển dữ liệu theo **cache line** (dòng cache), tức một khối gồm nhiều byte liên tiếp, thay vì chỉ lấy đúng một byte mà lệnh yêu cầu. Kích thước dòng cache phụ thuộc kiến trúc; 64 byte là giá trị phổ biến trên nhiều CPU hiện đại nhưng không phải quy tắc chung. Việc lấy cả khối giúp tận dụng cục bộ theo không gian.

### 4.1. Các mức cache

- **L1** nằm gần lõi CPU nhất và thường được chia thành cache lệnh (L1I) và cache dữ liệu (L1D). Dung lượng nhỏ giúp nó có độ trễ thấp.
- **L2** thường lớn hơn L1 và có thể riêng cho từng lõi hoặc được tổ chức theo cụm.
- **L3** thường lớn hơn nữa và thường được nhiều lõi chia sẻ. Một số kiến trúc gọi tầng này là cache mức cuối (LLC); cũng có CPU không có L3.

Khi L1 không tìm thấy dữ liệu, yêu cầu có thể được chuyển đến L2, rồi L3, sau đó mới đến RAM. Tên gọi và cách chia sẻ các tầng không hoàn toàn giống nhau giữa các nhà sản xuất.

### 4.2. Cache xử lý việc ghi như thế nào?

Hai chính sách ghi thường gặp là:

- **Write-through:** khi CPU ghi dữ liệu, cache đồng thời chuyển cập nhật xuống tầng dưới theo chính sách của hệ thống. Cách này giúp dữ liệu ở các tầng dễ đồng bộ hơn nhưng có thể tạo thêm lưu lượng ghi.
- **Write-back:** CPU cập nhật dòng cache trước; dòng được đánh dấu là đã sửa (dirty) và chỉ ghi xuống tầng dưới khi cần thay thế hoặc theo một cơ chế đồng bộ khác. Cách này giảm lưu lượng ghi nhưng đòi hỏi theo dõi trạng thái dòng cache.

Khi cache miss xảy ra lúc ghi, phần cứng còn có thể chọn **write-allocate** (đưa dòng dữ liệu vào cache rồi ghi) hoặc **no-write-allocate** (ghi xuống tầng dưới mà không đưa dòng đó vào cache). Các lựa chọn này ảnh hưởng đến hiệu năng của những kiểu truy cập khác nhau.

### 4.3. Cache trong hệ thống nhiều lõi

Nếu nhiều lõi có cache riêng, cùng một vùng dữ liệu có thể xuất hiện trong nhiều cache. Phần cứng cần một giao thức nhất quán cache (cache coherence) để các lõi không tiếp tục sử dụng những bản sao đã lỗi thời sau khi một lõi ghi dữ liệu. Các giao thức như MESI là ví dụ về cách theo dõi trạng thái của dòng cache; chi tiết triển khai tùy CPU.

Một vấn đề liên quan là **false sharing**. Hai luồng có thể cập nhật hai biến độc lập nhưng hai biến lại nằm trên cùng một dòng cache. Khi đó, cơ chế nhất quán có thể khiến dòng cache liên tục chuyển quyền sở hữu giữa các lõi, làm giảm hiệu năng dù các luồng không sửa cùng một biến. Căn chỉnh dữ liệu, thay đổi bố trí cấu trúc hoặc gom dữ liệu theo luồng có thể giảm vấn đề này khi phép đo cho thấy nó thực sự xảy ra.

## 5. RAM: bộ nhớ chính của chương trình đang chạy

**RAM (Random Access Memory)** là bộ nhớ chính mà CPU và hệ điều hành dùng để chứa mã lệnh, dữ liệu và cấu trúc quản lý của các tiến trình đang hoạt động. “Truy cập ngẫu nhiên” ở đây nghĩa là có thể truy cập một vị trí theo địa chỉ mà không phải đọc tuần tự tất cả vị trí đứng trước nó.

RAM phổ biến trong máy tính là **DRAM (Dynamic RAM)**. Mỗi bit được lưu bằng trạng thái điện tích trong mạch nhớ và cần được làm tươi định kỳ. DRAM có mật độ lưu trữ cao và chi phí trên mỗi bit phù hợp cho bộ nhớ chính, nhưng chậm hơn cache SRAM. Cache thường được xây dựng bằng **SRAM (Static RAM)**, loại bộ nhớ nhanh hơn và không cần làm tươi theo cách của DRAM, song chiếm diện tích chip và có chi phí trên mỗi bit cao hơn.

RAM thông thường là **bộ nhớ khả biến (volatile)**: dữ liệu mất đi khi mất nguồn điện. Vì vậy, hệ điều hành và ứng dụng cần ghi dữ liệu cần giữ lâu dài xuống SSD, HDD hoặc một thiết bị lưu trữ bền vững khác.

Dung lượng RAM ảnh hưởng đến lượng dữ liệu và số tiến trình có thể cùng nằm trong bộ nhớ vật lý mà không phải thường xuyên lấy dữ liệu từ lưu trữ. Tuy nhiên, dung lượng lớn hơn không tự động làm mọi chương trình chạy nhanh hơn. Nếu tập dữ liệu đang hoạt động đã vừa với RAM và hệ thống không thiếu bộ nhớ, tăng thêm RAM có thể ít thay đổi thời gian chạy. Độ trễ, băng thông, số kênh bộ nhớ, cách truy cập và đặc tính của CPU cũng quan trọng.

## 6. SSD và HDD: lưu trữ bền vững

Thiết bị lưu trữ giữ dữ liệu qua lần khởi động lại và khi mất điện. Hệ điều hành thường tổ chức dữ liệu trên chúng thành tệp và thư mục thông qua **hệ thống tệp (file system)**.

**SSD (Solid-State Drive)** dùng bộ nhớ flash, không có đĩa quay hay đầu đọc cơ học. SSD thường có độ trễ truy cập ngẫu nhiên thấp hơn HDD, chịu va đập tốt hơn trong nhiều tình huống và phù hợp cho hệ điều hành, ứng dụng cùng dữ liệu cần truy cập thường xuyên. SSD có giới hạn ghi của ô nhớ flash; bộ điều khiển dùng các kỹ thuật như wear leveling và garbage collection để quản lý thiết bị.

**HDD (Hard Disk Drive)** lưu dữ liệu trên các đĩa từ quay và dùng đầu đọc/ghi cơ học. Thời gian định vị đầu đọc và chờ đĩa quay làm truy cập ngẫu nhiên chậm hơn nhiều so với SSD. HDD vẫn hữu ích khi cần dung lượng lớn với chi phí trên mỗi byte thấp.

SSD và HDD thường truyền dữ liệu theo khối hoặc yêu cầu vào/ra. Chúng không thay thế RAM trong đường truy cập thông thường của một lệnh tải dữ liệu. Khi CPU cần một giá trị đang ở trong tệp trên SSD, hệ điều hành phải đưa dữ liệu cần thiết vào bộ nhớ chính; sau đó CPU mới có thể truy cập qua các tầng cache và RAM.

## 7. Điều gì xảy ra khi chương trình đọc một địa chỉ?

Một lệnh tải dữ liệu (load) minh họa cách các tầng phối hợp:

1. Lệnh tạo ra một địa chỉ ảo trong không gian địa chỉ của tiến trình.
2. CPU tra **TLB (Translation Lookaside Buffer)**, một cache nhỏ lưu các kết quả dịch địa chỉ ảo sang địa chỉ vật lý. Nếu TLB miss, phần cứng có thể phải đi qua cấu trúc bảng trang (page table) để tìm bản dịch.
3. Với địa chỉ vật lý, CPU kiểm tra cache dữ liệu L1, rồi các tầng cache tiếp theo theo thiết kế của bộ xử lý.
4. Nếu mọi tầng cache đều miss, dữ liệu được lấy từ RAM và thường được nạp vào một hoặc nhiều tầng cache.
5. Nếu trang nhớ của địa chỉ ảo chưa được ánh xạ vào RAM theo cách cần thiết, CPU phát sinh **page fault** để hệ điều hành xử lý. Hệ điều hành có thể cấp trang, ánh xạ trang đã có, hoặc đọc dữ liệu từ tệp hay vùng swap trên thiết bị lưu trữ. Sau khi xử lý xong, lệnh có thể được tiếp tục.

Page fault không phải lúc nào cũng đồng nghĩa với đọc SSD. Một số page fault có thể được xử lý ngay trong RAM, chẳng hạn khi hệ điều hành cấp một trang mới hoặc thiết lập ánh xạ. Trường hợp phải chờ đọc dữ liệu từ thiết bị lưu trữ thường đắt hơn nhiều.

~~~mermaid
flowchart TD
    A["Lệnh load dùng địa chỉ ảo"] --> B["Tra TLB"]
    B -->|Có bản dịch| C["Có địa chỉ vật lý"]
    B -->|TLB miss| D["Tra bảng trang"]
    D -->|Trang hợp lệ và có thể dùng| C
    D -->|Cần hệ điều hành xử lý| E["Page fault"]
    E --> F["Cấp trang, ánh xạ hoặc đọc từ lưu trữ"]
    F --> C
    C --> G["Cache L1"]
    G -->|Hit| H["Trả dữ liệu cho CPU"]
    G -->|Miss| I["Cache L2 rồi L3"]
    I -->|Hit| H
    I -->|Miss| J["Đọc RAM và nạp cache"]
    J --> H
~~~

Đường đi thực tế có thể khác về chi tiết do CPU thực hiện nhiều yêu cầu song song, dự đoán, tải trước dữ liệu (prefetching) và các tối ưu khác. Sơ đồ nhấn mạnh các lớp cần phân biệt: dịch địa chỉ, tìm dữ liệu trong cache, truy cập RAM và xử lý page fault.

## 8. Đo chi phí cache miss bằng AMAT

Một cách đơn giản để mô tả ảnh hưởng của cache là **thời gian truy cập bộ nhớ trung bình** (Average Memory Access Time, AMAT). Với một tầng cache:

**AMAT = thời gian hit + tỷ lệ miss × hình phạt miss**

Với nhiều tầng cache, có thể viết dạng lồng nhau:

**AMAT = T_L1 + MR_L1 × (T_L2 + MR_L2 × T_RAM)**

Trong biểu thức minh họa này, T_L1 là thời gian truy cập L1, MR_L1 là tỷ lệ miss của L1, T_L2 là thời gian truy cập L2 và MR_L2 là tỷ lệ miss cục bộ của L2; T_RAM là thời gian truy cập RAM sau khi L2 miss. Khi có L3, tiếp tục lồng thêm thời gian và tỷ lệ miss của L3. Cần phân biệt tỷ lệ miss cục bộ ở một tầng với tỷ lệ miss tổng thể tính trên mọi yêu cầu ban đầu.

Ví dụ đơn giản: giả sử L1 mất 1 ns khi hit, tỷ lệ miss L1 là 5%; L2 mất 4 ns và có tỷ lệ miss cục bộ 20%; RAM mất 80 ns. Khi đó:

**AMAT = 1 + 0,05 × (4 + 0,20 × 80) = 2 ns**

Các con số chỉ nhằm minh họa cách tính. Hệ thống thật còn có thể chồng lấp nhiều yêu cầu, phục vụ dữ liệu từ cache của lõi khác, chịu tranh chấp băng thông hoặc có các chi phí khác. AMAT giúp hiểu vì sao giảm tỷ lệ miss có thể quan trọng ngang với giảm thời gian hit.

## 9. Tính cục bộ thể hiện trong cách viết chương trình

Cách tổ chức và duyệt dữ liệu ảnh hưởng trực tiếp đến số lần cache hit. Với mảng hai chiều trong C, phần tử được lưu theo thứ tự hàng (row-major). Duyệt các cột bên trong một hàng sẽ đọc những địa chỉ liên tiếp:

~~~c
#define N 1024
int a[N][N];
long long sum = 0;

/* Truy cập tuần tự theo hàng: thường thân thiện với cache. */
for (int i = 0; i < N; ++i) {
    for (int j = 0; j < N; ++j) {
        sum += a[i][j];
    }
}
~~~

Nếu đổi thứ tự hai vòng lặp, chương trình nhảy giữa các hàng khi truy cập cùng một cột. Khoảng cách giữa hai phần tử liên tiếp được đọc khi đó lớn hơn, nên có thể sử dụng cache kém hiệu quả hơn:

~~~c
long long sum = 0;

/* Truy cập theo cột: bước nhảy lớn trong bố trí row-major. */
for (int j = 0; j < N; ++j) {
    for (int i = 0; i < N; ++i) {
        sum += a[i][j];
    }
}
~~~

Hai đoạn mã tính cùng tổng nhưng hiệu năng có thể khác đáng kể khi mảng đủ lớn. Kết quả còn phụ thuộc kích thước cache, trình biên dịch, CPU và cách đo. Đây là lý do tối ưu hiệu năng thường bắt đầu từ việc hiểu bố trí dữ liệu và đo hành vi thực tế, thay vì chỉ đếm số phép toán.

Một số nguyên tắc tận dụng phân cấp bộ nhớ:

- Duyệt dữ liệu liên tiếp khi có thể để khai thác cục bộ theo không gian.
- Tái sử dụng dữ liệu trong một khoảng thời gian ngắn để khai thác cục bộ theo thời gian.
- Chọn cấu trúc dữ liệu phù hợp với mẫu truy cập; cấu trúc liên kết con trỏ có thể gây nhiều truy cập rời rạc.
- Xử lý dữ liệu theo khối (blocking/tiling) khi thuật toán làm việc trên ma trận hoặc tập dữ liệu lớn.
- Giảm sao chép và cấp phát không cần thiết, nhưng chỉ sau khi đã đo và xác định nút thắt.
- Với chương trình đa luồng, chú ý tranh chấp cache, false sharing và đồng bộ dữ liệu dùng chung.

## 10. Phân biệt độ trễ, băng thông và dung lượng

Ba đại lượng thường bị nhầm lẫn:

- **Độ trễ (latency):** thời gian từ lúc gửi yêu cầu đến khi có dữ liệu cần thiết. Nó đặc biệt quan trọng với các truy cập nhỏ và phụ thuộc lẫn nhau.
- **Băng thông (bandwidth):** lượng dữ liệu có thể truyền trong một đơn vị thời gian. Nó quan trọng khi chương trình đọc hoặc ghi các khối dữ liệu lớn.
- **Dung lượng (capacity):** tổng lượng dữ liệu một tầng có thể giữ.

Một thiết bị có băng thông cao vẫn có thể có độ trễ cho một yêu cầu đơn lẻ tương đối lớn. Tương tự, tăng dung lượng RAM không nhất thiết giảm độ trễ của một lần truy cập. Khi phân tích hiệu năng, cần xác định chương trình đang bị giới hạn bởi độ trễ, băng thông, dung lượng hay năng lực tính toán của CPU.

## 11. Các hiểu lầm thường gặp

**“RAM và cache đều là bộ nhớ nên có thể thay thế nhau.”** Chúng có vai trò, dung lượng, độ trễ và cách quản lý khác nhau. Cache giữ bản sao tự động để tăng tốc truy cập; RAM là bộ nhớ chính mà hệ điều hành phân bổ cho tiến trình.

**“SSD nhanh thì có thể dùng SSD thay RAM.”** SSD có độ trễ cao hơn RAM nhiều bậc độ lớn và được truy cập qua đường vào/ra. Hệ điều hành có thể dùng swap hoặc paging để quản lý áp lực bộ nhớ, nhưng điều đó không làm SSD có tốc độ tương đương RAM.

**“Cache miss nghĩa là chương trình phải đọc ổ đĩa.”** Phần lớn cache miss thông thường chỉ khiến yêu cầu đi xuống cache thấp hơn hoặc RAM. Đọc thiết bị lưu trữ thường liên quan đến page fault cần nạp dữ liệu hoặc thao tác vào/ra tệp.

**“Có nhiều RAM hơn thì mọi chương trình đều nhanh hơn.”** RAM bổ sung có ích khi hệ thống thiếu bộ nhớ, phải thu hồi trang hoặc trao đổi dữ liệu với lưu trữ. Nếu chương trình đã chạy trong giới hạn bộ nhớ thoải mái, nút thắt có thể nằm ở CPU, cache, băng thông hoặc thuật toán.

**“Cache càng lớn thì luôn càng tốt.”** Cache lớn có thể giữ được nhiều dữ liệu hơn, nhưng thiết kế còn phải cân bằng độ trễ, diện tích chip, điện năng, tính chia sẻ và độ phức tạp. Hiệu quả phụ thuộc mẫu truy cập của chương trình.

## 12. Cách phân tích một vấn đề hiệu năng liên quan đến bộ nhớ

Khi một chương trình chạy chậm, hãy lần lượt đặt câu hỏi:

1. **Tập dữ liệu hoạt động lớn đến đâu?** Nó có vừa RAM không? Có dấu hiệu hệ thống thiếu bộ nhớ hoặc phải paging nhiều không?
2. **Chương trình truy cập dữ liệu theo cách nào?** Tuần tự, theo khối hay rải rác? Có tận dụng cục bộ theo thời gian và không gian không?
3. **Nút thắt là gì?** Độ trễ truy cập, băng thông, cache miss, tranh chấp giữa các lõi, thao tác vào/ra hay thời gian tính toán?
4. **Có bằng chứng đo lường nào?** Dùng bộ đo hiệu năng (profiler), bộ đếm phần cứng (performance counters), công cụ theo dõi bộ nhớ và công cụ quan sát I/O phù hợp với hệ điều hành.
5. **Thay đổi có cải thiện đúng chỉ số không?** So sánh trên cùng dữ liệu và điều kiện chạy, lặp lại phép đo và kiểm tra cả độ đúng của kết quả.

Không nên tối ưu chỉ dựa trên phỏng đoán. Một thay đổi làm tăng cache hit có thể không giúp ích nếu chương trình đang chờ I/O hoặc bị giới hạn bởi tính toán. Ngược lại, cải thiện bố trí dữ liệu có thể giảm thời gian chạy mà không cần thay đổi thuật toán ở mức cao.

## 13. Kết nối với hệ điều hành và toàn bộ hệ thống

Phân cấp bộ nhớ không chỉ là chi tiết phần cứng. Hệ điều hành quản lý không gian địa chỉ ảo, ánh xạ trang, quyền truy cập, cấp phát RAM và dữ liệu trao đổi với thiết bị lưu trữ. Trình biên dịch quyết định cách biểu diễn biến, bố trí cấu trúc và phát sinh lệnh tải/ghi; CPU thực thi lệnh và vận hành cache; chương trình đa luồng phải phối hợp truy cập dữ liệu dùng chung bằng các cơ chế đồng bộ thích hợp.

Cùng một nguyên lý còn xuất hiện ở các tầng cao hơn. Hệ điều hành dùng cache trang (page cache) để giữ dữ liệu tệp trong RAM; ứng dụng và cơ sở dữ liệu có thể duy trì cache riêng; hệ thống phân tán có thể sao lưu dữ liệu gần nơi sử dụng để giảm độ trễ mạng. Các tầng cache này có quy tắc nhất quán và phạm vi quản lý khác với cache phần cứng, nhưng đều tận dụng việc dữ liệu có xu hướng được dùng lại.

Khi hiểu thanh ghi, cache, RAM và lưu trữ như một hệ thống liên kết, người học có thể giải thích vì sao hai chương trình có cùng số phép toán vẫn có thời gian chạy khác nhau, vì sao thiếu RAM gây ra hiện tượng chậm rõ rệt, và vì sao đồng bộ dữ liệu giữa nhiều lõi hoặc nhiều máy ảnh hưởng đến hiệu năng và độ tin cậy.

## 14. Ghi nhớ

- Thanh ghi giữ toán hạng và trạng thái mà CPU đang xử lý trực tiếp.
- Cache giữ bản sao của dữ liệu gần CPU, tận dụng cục bộ theo thời gian và không gian.
- RAM là bộ nhớ chính khả biến, chứa mã và dữ liệu của các tiến trình đang hoạt động.
- SSD và HDD lưu dữ liệu bền vững; hệ điều hành đưa dữ liệu cần thiết vào RAM trước khi CPU sử dụng theo đường truy cập thông thường.
- Từ tầng trên xuống tầng dưới, dung lượng thường tăng và độ trễ thường lớn hơn.
- Hiệu năng phụ thuộc đồng thời vào độ trễ, băng thông, dung lượng, mẫu truy cập và sự phối hợp giữa phần cứng, trình biên dịch, chương trình và hệ điều hành.

