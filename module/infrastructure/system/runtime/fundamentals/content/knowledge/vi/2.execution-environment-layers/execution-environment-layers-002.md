# Vai trò của CPU, thanh ghi, bộ nhớ chính và bộ nhớ đệm

## 1. Bốn thành phần cùng tham gia thực thi chương trình

Một chương trình đang chạy không chỉ là tệp thực thi trên ổ đĩa. Hệ điều hành tạo hoặc quản lý một **tiến trình (process)**, cung cấp không gian địa chỉ và tài nguyên cần thiết; các **luồng (thread)** của tiến trình được lập lịch lên các nhân CPU để thực thi lệnh máy. Trong quá trình đó, CPU liên tục làm việc với thanh ghi, bộ nhớ đệm và bộ nhớ chính.

Đây là những thành phần của **runtime của chương trình và phần mềm nói chung**: bất kể chương trình được viết bằng ngôn ngữ nào, cuối cùng những thao tác thực sự chạy trên bộ xử lý đều phải tuân theo kiến trúc máy và cơ chế bộ nhớ của hệ thống. Một ngôn ngữ có thể dùng trình biên dịch, trình thông dịch hoặc máy ảo, nhưng điều đó không thay đổi vai trò nền tảng của CPU và hệ phân cấp bộ nhớ.

| Thành phần | Vai trò chính | Đặc điểm cần nhớ |
|---|---|---|
| **CPU (Central Processing Unit)** | Lấy, giải mã và thực hiện lệnh máy; tính toán, rẽ nhánh, điều khiển luồng thực thi | CPU có thể gồm nhiều nhân; không phải mọi thời điểm đều đang tính toán vì có thể phải chờ dữ liệu hoặc sự kiện |
| **Thanh ghi (register)** | Giữ những giá trị, địa chỉ và trạng thái mà nhân CPU đang thao tác trực tiếp | Rất nhanh, số lượng và dung lượng nhỏ; một phần thanh ghi được định nghĩa bởi kiến trúc tập lệnh (ISA) |
| **Bộ nhớ đệm CPU (CPU cache)** | Giữ bản sao dữ liệu/lệnh có khả năng được dùng lại để giảm số lần phải truy cập RAM | Thường có các mức L1, L2 và L3; chủ yếu do phần cứng quản lý, dung lượng nhỏ hơn RAM |
| **Bộ nhớ chính (RAM)** | Chứa dữ liệu, mã lệnh và các trang bộ nhớ của tiến trình đang cần sử dụng | Dung lượng lớn hơn cache, độ trễ thường cao hơn; dữ liệu mất khi mất nguồn nếu không được lưu bền vững |

Nhìn theo xu hướng chung, dung lượng tăng dần từ thanh ghi → cache → RAM, còn thời gian truy cập thường tăng theo chiều ngược lại. Đó là **hệ phân cấp bộ nhớ**: đặt một lượng nhỏ dữ liệu gần nơi tính toán để giảm chi phí truy cập khối dữ liệu lớn hơn ở xa.

```mermaid
flowchart TB
    subgraph CPU["CPU — một mô hình minh họa"]
        C["Nhân xử lý: lấy, giải mã, thực hiện lệnh"]
        R["Thanh ghi của nhân"]
        L1["Cache L1: dữ liệu / lệnh"]
        L2["Cache L2"]
        L3["Cache L3 — có thể chia sẻ giữa nhiều nhân"]
        C <--> R
        C <--> L1
        L1 <--> L2
        L2 <--> L3
    end
    L3 <--> M["RAM: bộ nhớ chính"]
    M -. "Nạp trang, ghi/đọc dữ liệu qua hệ điều hành và I/O" .-> S["Thiết bị lưu trữ: SSD / HDD"]
```

Sơ đồ chỉ thể hiện quan hệ khái niệm. Cấu trúc cache cụ thể tùy CPU: có bộ nhớ đệm riêng cho lệnh và dữ liệu, có hoặc không có L3, và các mức cache không nhất thiết được truy cập tuần tự như các ô trong sơ đồ. SSD/HDD là **thiết bị lưu trữ bền vững**, không phải một mức CPU cache. Luồng I/O có thể dùng cơ chế như DMA nên không phải mọi lần chuyển dữ liệu đều do nhân CPU tự sao chép.

## 2. CPU: nơi các lệnh máy được thực thi

### 2.1. CPU làm gì khi một luồng được chạy?

Hệ điều hành lập lịch một luồng lên một **nhân CPU**. Nhân đó thực thi chuỗi lệnh máy của luồng. Có thể hình dung chu trình cơ bản như sau:

1. **Lấy lệnh (fetch):** dùng địa chỉ lệnh kế tiếp để lấy các byte lệnh, thường được phục vụ từ cache lệnh nếu chúng có sẵn.
2. **Giải mã (decode):** xác định thao tác cần làm, chẳng hạn cộng, so sánh, đọc/ghi bộ nhớ hoặc nhảy đến địa chỉ khác.
3. **Thực hiện (execute):** các đơn vị tính toán, logic, tải/lưu dữ liệu và điều khiển luồng thực hiện công việc; toán hạng thường đi qua thanh ghi.
4. **Hoàn tất và cập nhật trạng thái:** kết quả trở thành trạng thái kiến trúc quan sát được của luồng; lệnh tiếp theo tiếp tục được xử lý.

Đây là mô hình logic giúp học cách chương trình chạy. CPU hiện đại có thể **pipeline**, dự đoán nhánh và thực hiện nhiều thao tác song song hoặc ngoài thứ tự, rồi hoàn tất theo quy tắc của kiến trúc; vì vậy bốn bước trên không đồng nghĩa mỗi lệnh phải chờ lệnh trước xong hoàn toàn.

Các lệnh có thể là:

- **Tính toán:** cộng, trừ, nhân, so sánh, thao tác bit, xử lý vector.
- **Trao đổi dữ liệu:** đọc giá trị từ bộ nhớ vào thanh ghi (*load*) hoặc ghi từ thanh ghi ra bộ nhớ (*store*).
- **Điều khiển:** gọi hàm, trả về, rẽ nhánh, xử lý ngắt hoặc chuyển quyền thực thi vào nhân hệ điều hành bằng lời gọi hệ thống.

Ví dụ minh họa một phép cộng hai giá trị nằm trong bộ nhớ bằng **giả mã kiểu assembly**:

```asm
LOAD  R1, [dia_chi_a]    ; đưa giá trị a từ bộ nhớ vào R1
LOAD  R2, [dia_chi_b]    ; đưa giá trị b từ bộ nhớ vào R2
ADD   R3, R1, R2        ; tính a + b trong thanh ghi
STORE [dia_chi_c], R3   ; ghi kết quả về bộ nhớ
```

`R1`, `R2`, `R3` và cú pháp ở đây chỉ là ký hiệu minh họa, **không phải mã lệnh hợp lệ chung cho mọi CPU**. Trong máy thực, trình biên dịch hoặc hệ thống thực thi tạo lệnh phù hợp ISA, và CPU có thể tối ưu thứ tự xử lý nội bộ. Điểm chính là phép cộng diễn ra ở đơn vị xử lý, trong khi dữ liệu có thể cần được đưa đến từ hệ phân cấp bộ nhớ.

### 2.2. CPU có nhiều nhân nghĩa là gì?

Một **nhân (core)** có thể duy trì và thực thi luồng lệnh. CPU nhiều nhân có thể thực sự xử lý nhiều luồng đồng thời; một số nhân còn hỗ trợ nhiều luồng phần cứng, nhưng số luồng phần cứng không tương đương số nhân độc lập. Hệ điều hành có thể tạm dừng một luồng, lưu trạng thái cần thiết và chuyển nhân sang luồng khác (**context switch**).

Vì vậy, một tiến trình có nhiều luồng không bảo đảm mọi luồng luôn chạy song song. Hiệu năng phụ thuộc số nhân sẵn có, lịch chạy, phần việc có thể song song hóa và khả năng cấp dữ liệu. CPU có xung nhịp cao cũng không tự bảo đảm chương trình nhanh nếu phần lớn thời gian bị chặn bởi bộ nhớ hoặc I/O.

## 3. Thanh ghi: trạng thái làm việc tức thời của nhân CPU

### 3.1. Thanh ghi lưu những gì?

**Thanh ghi** là vùng lưu trữ rất nhỏ gắn với nhân xử lý, cho phép các đơn vị thực thi truy cập toán hạng và trạng thái với chi phí thấp. Tùy kiến trúc CPU, các nhóm thanh ghi quan trọng gồm:

| Nhóm thanh ghi | Nội dung/vai trò điển hình |
|---|---|
| Thanh ghi đa dụng | Giá trị nguyên, địa chỉ, tham số hàm, kết quả trung gian |
| Thanh ghi dấu phẩy động / vector | Giá trị số thực hoặc nhiều phần tử được xử lý trong cùng một lệnh SIMD |
| **Program counter / instruction pointer (PC/IP)** | Địa chỉ lệnh sẽ được thực thi theo trạng thái kiến trúc của luồng |
| **Stack pointer (SP)** | Địa chỉ vị trí hiện tại của ngăn xếp lời gọi trong không gian nhớ của luồng |
| Thanh ghi cờ / trạng thái | Trạng thái điều kiện hoặc các bit điều khiển, tùy ISA |

Chi tiết tên, số lượng và cách sử dụng khác nhau giữa các ISA như x86-64, ARM hay RISC-V. Ngoài những thanh ghi phần mềm có thể nhìn thấy theo ISA, CPU hiện đại có thể có **thanh ghi vật lý nội bộ** phục vụ đổi tên thanh ghi và thực thi ngoài thứ tự; không nên đồng nhất hai khái niệm.

Một biến trong mã nguồn **không nhất thiết** tương ứng với một thanh ghi riêng. Trình biên dịch hay máy thực thi có thể giữ giá trị trong thanh ghi, chuyển nó ra bộ nhớ (*spill*) khi thiếu thanh ghi, tối ưu bỏ biến hoặc tính toán lại khi cần. Những quyết định này phụ thuộc chương trình, mức tối ưu và môi trường thực thi.

### 3.2. Thanh ghi và ngăn xếp khác nhau thế nào?

Thanh ghi `SP` chỉ **giữ một địa chỉ**. Còn **stack/ngăn xếp** của luồng là một vùng trong **không gian địa chỉ bộ nhớ của tiến trình** để quản lý lời gọi hàm, địa chỉ trả về và dữ liệu cục bộ tùy quy ước gọi hàm. Stack không phải một loại thanh ghi hay một tầng bộ nhớ vật lý nhanh hơn RAM. Dữ liệu stack, giống dữ liệu heap, vẫn có thể đi qua cache CPU và cư trú trong các trang RAM.

Khi hệ điều hành chuyển luồng, nó cần bảo toàn trạng thái kiến trúc mà luồng phải tiếp tục nhìn thấy, bao gồm các thanh ghi cần thiết; việc lưu/khôi phục do hệ điều hành và phần cứng phối hợp. Điều đó cũng cho thấy thanh ghi là **trạng thái thực thi**, không phải nơi chứa toàn bộ dữ liệu lâu dài của tiến trình.

## 4. RAM: nơi các trang mã lệnh và dữ liệu được sử dụng

### 4.1. RAM tham gia runtime như thế nào?

Khi chương trình được khởi chạy, hệ điều hành thiết lập ánh xạ các vùng bộ nhớ cho mã thực thi, dữ liệu, thư viện và các vùng cần thiết khác. Các trang có thể được nạp khi sử dụng; không cần hiểu rằng toàn bộ tệp thực thi luôn được sao chép vào RAM ngay lập tức. Trong quá trình chạy, RAM thường chứa các trang đang hiện diện (*resident*) của:

- **Mã lệnh** của chương trình và thư viện.
- **Dữ liệu tĩnh và động**, trong đó có các đối tượng được cấp phát từ heap.
- **Ngăn xếp của luồng**, các bộ đệm I/O và cấu trúc dữ liệu được ánh xạ.
- **Trang và bộ đệm do hệ điều hành quản lý**, chẳng hạn dữ liệu tệp được cache ở cấp hệ điều hành.

Mỗi tiến trình thường làm việc với **không gian địa chỉ ảo** của riêng mình. Địa chỉ mà chương trình sử dụng được phần cứng quản lý bộ nhớ (**MMU**) và hệ điều hành phối hợp ánh xạ sang bộ nhớ vật lý, với quyền truy cập tương ứng. **TLB (Translation Lookaside Buffer)** giúp tăng tốc tra cứu bản dịch địa chỉ; TLB cache **bản dịch địa chỉ**, không phải bản sao của dữ liệu ứng dụng như cache L1/L2/L3.

Nếu một trang chưa có ánh xạ hợp lệ hoặc chưa hiện diện, truy cập có thể phát sinh **page fault**. Hệ điều hành sẽ xử lý theo tình huống: cấp trang, lấy dữ liệu từ tệp hoặc swap, thực thi cơ chế sao chép khi ghi, hay báo lỗi truy cập không hợp lệ. Vì vậy, *page fault* không đồng nghĩa lúc nào cũng là lỗi chương trình, nhưng một số page fault phải làm I/O và có chi phí rất lớn.

### 4.2. Dung lượng, tính bền vững và việc “hết RAM”

RAM cho phép lưu lượng dữ liệu lớn hơn nhiều so với thanh ghi và cache CPU, nhưng RAM thông thường là **bộ nhớ khả biến (volatile)**: mất điện thì dữ liệu không còn được bảo đảm. Muốn lưu lâu dài cần cơ chế lưu trữ như hệ thống tệp, cơ sở dữ liệu hoặc thiết bị bền vững.

Dung lượng bộ nhớ **ảo** mà tiến trình đã đặt chỗ, dung lượng đã cấp phát và dung lượng trang **đang thực sự cư trú trong RAM** không phải lúc nào cũng bằng nhau. Khi áp lực bộ nhớ tăng, hệ điều hành có thể thu hồi trang cache, chuyển một số trang sang swap nếu được cấu hình, hoặc từ chối cấp phát/đình chỉ tiến trình tùy chính sách hệ thống. Do đó, “chương trình dùng bao nhiêu RAM” phải được hiểu theo **chỉ số đo cụ thể**.

## 5. CPU cache: giảm thời gian đợi dữ liệu và lệnh

### 5.1. Tại sao không truy cập RAM cho mọi phép toán?

Nhân CPU có thể thực hiện nhiều thao tác trong khoảng thời gian một yêu cầu đến RAM chưa hoàn tất. Nếu liên tục phải chờ dữ liệu, các đơn vị tính toán sẽ không được sử dụng hiệu quả. **CPU cache** giữ những bản sao thường được truy cập gần nhân CPU, để lần truy cập tiếp theo có thể được phục vụ nhanh hơn.

Các mức cache thường gặp:

| Mức | Vị trí/tổ chức điển hình | Vai trò |
|---|---|---|
| **L1** | Nhỏ, gần từng nhân; thường chia **L1I** (lệnh) và **L1D** (dữ liệu) | Phục vụ truy cập rất nhanh của nhân |
| **L2** | Thường lớn hơn L1; có thể gắn riêng với nhân hoặc nhóm nhân | Giữ thêm dữ liệu/lệnh không còn sẵn ở L1 |
| **L3** | Thường lớn hơn L2; trên nhiều CPU được chia sẻ giữa các nhân | Giảm số lần phải đi ra RAM và hỗ trợ trao đổi dữ liệu giữa các nhân |

Thứ tự về độ trễ nhìn chung là **thanh ghi → L1 → L2 → L3 → RAM**, nhưng con số chính xác phụ thuộc kiến trúc CPU, vị trí dữ liệu, tranh chấp tài nguyên và điều kiện đo. Một số CPU có ít hoặc nhiều mức cache hơn mô hình ba mức này.

### 5.2. Cache line, cache hit và cache miss

Cache thường quản lý dữ liệu theo **khối (cache line)** thay vì từng biến độc lập. Kích thước 64 byte là ví dụ phổ biến trên nhiều hệ thống hiện đại nhưng **không phải quy luật cho tất cả CPU**.

Giả sử một mảng chứa các phần tử 8 byte, đặt liên tiếp và nằm đúng ranh giới cache line 64 byte. Khi CPU cần phần tử đầu tiên mà dữ liệu chưa có trong cache, phần cứng có thể nạp cả khối gồm **8 phần tử liên tiếp**. Các phần tử kế tiếp khi được đọc có cơ hội được phục vụ từ cache mà không cần truy cập RAM lại.

- **Cache hit:** dữ liệu yêu cầu đang có ở mức cache đang xét; việc lấy dữ liệu thường nhanh hơn.
- **Cache miss:** dữ liệu không có ở mức cache đó; phần cứng phải tìm ở mức phù hợp khác hoặc ở bộ nhớ chính, đồng thời có thể làm thay thế dòng cache cũ.
- **Temporal locality (tính cục bộ theo thời gian):** dữ liệu vừa dùng có khả năng được dùng lại sớm.
- **Spatial locality (tính cục bộ theo không gian):** sau một địa chỉ, chương trình có khả năng truy cập các địa chỉ gần nó.

Khi ghi, chính sách cache có thể là *write-back*, *write-through* hoặc biến thể khác tùy tầng và kiến trúc. Vì vậy, **lệnh store hoàn tất không có nghĩa byte vừa ghi đã lập tức được ghi đến DRAM vật lý**. Điều quan trọng với chương trình là quy tắc quan sát bộ nhớ do ISA, hệ điều hành và mô hình đồng bộ quy định; phần cứng duy trì các cơ chế cần thiết để đảm bảo những quy tắc đó.

### 5.3. Cache do ai quản lý?

L1/L2/L3 chủ yếu do **phần cứng tự động** quản lý. Mã chương trình thông thường không “đặt đối tượng X vào L1” một cách chắc chắn, và cũng không cần tự sao chép mọi phần tử giữa cache và RAM. Tuy nhiên, phần mềm có thể **ảnh hưởng đến hiệu quả cache** bằng cách chọn cấu trúc dữ liệu, cách truy cập, phân chia công việc và giảm tranh chấp. Một số nền tảng có lệnh hoặc cơ chế điều khiển cache chuyên biệt, nhưng chúng không thay đổi nguyên tắc chung.

Phân biệt ba loại “cache” dễ bị nhầm:

| Khái niệm | Cache cái gì? | Ai quản lý chủ yếu? |
|---|---|---|
| **CPU cache** | Dòng chứa lệnh/dữ liệu gần nhân CPU | Phần cứng |
| **TLB** | Ánh xạ từ địa chỉ ảo sang địa chỉ vật lý, kèm thông tin liên quan | Phần cứng phối hợp với hệ điều hành |
| **Page cache của hệ điều hành** | Nội dung tệp/khối I/O nằm trong các trang RAM | Hệ điều hành |
| **Application cache** | Kết quả tính toán, đối tượng, dữ liệu truy vấn... theo logic ứng dụng | Ứng dụng hoặc thư viện |

Tên gọi đều là “cache” vì tận dụng việc dùng lại dữ liệu, nhưng **đối tượng được lưu, tầng quản lý và cách đo** khác nhau.

## 6. Theo dấu một phép đọc, tính toán và ghi dữ liệu

Xét biểu thức trừu tượng `tong = a + b`, trong đó `a`, `b` và `tong` gắn với những vị trí lưu trữ cần thiết trong bộ nhớ. Một lần thực hiện điển hình có thể diễn ra như sau:

1. **Luồng được CPU thực thi.** Nhân lấy lệnh đã biên dịch, có thể từ cache lệnh; địa chỉ lệnh kế tiếp được quản lý bởi trạng thái CPU.
2. **Lệnh cần giá trị `a` và `b`.** Nếu toán hạng chưa ở thanh ghi, lệnh load yêu cầu đọc một địa chỉ ảo. MMU/TLB hỗ trợ dịch địa chỉ và kiểm tra quyền truy cập; khi cần, hệ điều hành xử lý page fault.
3. **Hệ thống cache phục vụ đọc.** Truy cập có thể hit ở L1, mức cache khác, hoặc miss và cần RAM. Bộ điều khiển bộ nhớ và đường truyền dữ liệu đưa nội dung đến gần nhân; cơ chế nạp trước có thể giúp giảm thời gian chờ.
4. **CPU cộng các toán hạng.** Các toán hạng đã sẵn trong thanh ghi/đơn vị thực thi, rồi kết quả được tạo ra. Nếu chương trình dùng kết quả ngay, có thể không cần ghi kết quả về RAM giữa hai phép tính.
5. **Khi cần lưu `tong`,** lệnh store cập nhật trạng thái bộ nhớ theo quy tắc của ISA. Dữ liệu có thể lưu trong cache trước khi được ghi đến RAM; một luồng khác chỉ được phép dựa vào kết quả theo cơ chế đồng bộ phù hợp.

Đường đi thực tế phụ thuộc CPU, các tối ưu hóa và dữ liệu đang nằm ở đâu; đây là **chuỗi quan hệ nhân quả**, không phải cam kết mỗi load phải lần lượt đi qua L1 rồi L2 rồi L3 rồi RAM. Một phép toán có thể dùng sẵn giá trị trong thanh ghi, bị tối ưu bỏ hoặc chồng lấp với những phép toán khác.

```mermaid
flowchart LR
    A["Lệnh của luồng"] --> B["Nhân CPU / thanh ghi"]
    B -->|"Cần load / store"| D{"Dữ liệu đã sẵn trong cache?"}
    D -->|"Hit"| E["Dữ liệu được phục vụ gần CPU"]
    D -->|"Miss"| F["Tìm ở mức cache khác hoặc RAM"]
    F --> E
    E --> G["Tính toán trên toán hạng"]
    G --> H["Giữ kết quả trong thanh ghi hoặc store"]
```

## 7. Hai ví dụ cho thấy cấu trúc truy cập bộ nhớ ảnh hưởng đến tốc độ

### 7.1. Duyệt ma trận theo cách dữ liệu được sắp xếp

Giả sử có ma trận `M` gồm `N × N` số, được **lưu liên tiếp theo từng hàng (row-major)**. Hai đoạn giả mã sau đều tính tổng `N²` phần tử và đều có độ phức tạp thuật toán `O(N²)`:

```text
# A: đi qua các phần tử liền kề trong cùng hàng
sum = 0
for row = 0 .. N-1:
    for col = 0 .. N-1:
        sum += M[row][col]

# B: nhảy giữa các hàng trước khi đọc phần tử kế bên
sum = 0
for col = 0 .. N-1:
    for row = 0 .. N-1:
        sum += M[row][col]
```

Với cách lưu row-major đã giả định, **A thường có spatial locality tốt hơn**: một cache line được lấy vào có thể cung cấp nhiều phần tử liên tiếp. **B** có bước nhảy địa chỉ lớn, nên dễ phát sinh nhiều lần nạp dòng cache và làm giảm hiệu quả cache, nhất là khi ma trận lớn hơn dung lượng cache hữu ích.

Kết quả đo vẫn phụ thuộc kích thước ma trận, kiểu dữ liệu, cache, khả năng phần cứng nạp trước và cách trình biên dịch tối ưu. Nếu cấu trúc dữ liệu lưu theo cột, kết luận về thứ tự duyệt có thể đảo ngược. Đây là bài học về **data layout và access pattern**, không phải quy tắc cú pháp cho một ngôn ngữ nhất định.

### 7.2. Nhiều luồng cập nhật dữ liệu nằm gần nhau

Giả sử hai luồng chạy trên hai nhân khác nhau. Mỗi luồng tăng một bộ đếm riêng; về logic, chúng không cần sửa cùng một biến. Nhưng nếu hai bộ đếm nằm trong **cùng một cache line**, mỗi lần ghi có thể khiến các nhân phải trao đổi quyền sở hữu dòng cache và làm mất hiệu lực bản sao cũ. Hiện tượng đó gọi là **false sharing**.

```text
Một cache line (minh họa):
+-------------------------------+
| counter_of_thread_A | counter_of_thread_B |
+-------------------------------+
         core A ghi       core B ghi
```

False sharing có thể làm giảm hiệu năng dù mỗi bộ đếm có luồng sở hữu riêng. Một số cách xử lý là gộp các lần cập nhật cục bộ, bố trí bộ đếm tách cache line khi đáng giá, hoặc giảm tần suất ghi. Cần cân nhắc chi phí tăng bộ nhớ; **không nên thêm padding tùy tiện** khi chưa xác nhận nguyên nhân bằng đo đạc.

### 7.3. Đồng bộ giữa các nhân không chỉ là “dữ liệu đã vào cache”

Các nhân CPU cần cơ chế **cache coherence** để duy trì sự nhất quán thích hợp giữa bản sao của các dòng cache. Nhưng coherence **không tự thay thế** mutex, atomic hay các quy tắc *memory ordering* mà chương trình đa luồng phải tuân thủ. Hai thao tác đọc/ghi cùng dữ liệu mà thiếu đồng bộ có thể gây lỗi tranh chấp dữ liệu theo mô hình thực thi liên quan, kể cả khi phần cứng có coherence.

Nên tách hai câu hỏi: **“Dữ liệu nằm ở đâu, đến CPU nhanh thế nào?”** thuộc hệ phân cấp bộ nhớ; **“Luồng khác được phép quan sát giá trị nào và theo thứ tự nào?”** thuộc cơ chế nhất quán và đồng bộ. Nhầm lẫn hai vấn đề thường dẫn đến các lỗi đồng thời khó tái hiện.

## 8. Liên hệ với hệ điều hành và hành vi runtime

Bốn thành phần này giải thích nhiều hiện tượng quan sát được khi phần mềm đang chạy:

| Hiện tượng | Cơ chế liên quan | Hướng phân tích |
|---|---|---|
| CPU bận tính toán liên tục | Thực thi lệnh, tài nguyên nhân CPU, số luồng | Xem thuật toán, lượng công việc, mức sử dụng nhân, khả năng chạy song song |
| CPU thường xuyên chờ dữ liệu | Cache miss, độ trễ RAM, băng thông bộ nhớ | Xem bố trí dữ liệu, thứ tự truy cập, working set và chỉ số cache miss nếu có |
| Tiến trình tăng bộ nhớ, có hiện tượng giật | Cấp phát trang, thu hồi trang, page fault, swap | Kiểm tra resident memory, áp lực RAM, số lần page fault và I/O |
| Chuyển luồng quá nhiều | Hệ điều hành phải lập lịch và bảo toàn trạng thái thực thi | Xem contention, số luồng, số lần context switch; cache/TLB cũng có thể bị ảnh hưởng |
| Nhiều nhân nhưng hiệu năng không tăng | Phần việc tuần tự, đồng bộ, tranh chấp cache/băng thông | Phân tích độ song song, khóa, false sharing và tài nguyên chung |

Phân biệt thêm ba trường hợp hay bị gom chung là “CPU chậm”:

- **CPU-bound:** tốc độ bị giới hạn chủ yếu bởi năng lực thực hiện phép tính hoặc lệnh.
- **Memory-bound:** tốc độ bị giới hạn chủ yếu bởi độ trễ/băng thông đưa dữ liệu đến bộ xử lý.
- **I/O-bound:** chương trình chờ thiết bị, mạng hoặc các thao tác I/O; tăng xung CPU chưa chắc cải thiện.

Các nhóm này là **cách chẩn đoán theo nút thắt nổi bật**, không phải nhãn bất biến của chương trình. Một ứng dụng có thể chuyển từ CPU-bound sang memory-bound khi thay kích thước dữ liệu hoặc cấu hình máy. Khi tối ưu cần đo đúng tải thực tế; việc CPU utilization thấp không tự chứng minh ứng dụng đang chờ RAM, vì nó cũng có thể chờ khóa, I/O hoặc lịch chạy.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “CPU chỉ làm tính toán, RAM tự chạy chương trình.” | CPU thực thi lệnh; RAM lưu nội dung cần truy cập, không tự thực thi mã chương trình. |
| “Một biến luôn nằm trong RAM.” | Giá trị có thể đang ở thanh ghi hoặc cache, có thể bị tối ưu hóa; dữ liệu có địa chỉ vẫn thuộc mô hình bộ nhớ của chương trình. |
| “Stack ở thanh ghi, heap ở RAM.” | Stack và heap đều là vùng logic trong không gian địa chỉ; `SP` chỉ là thanh ghi giữ con trỏ stack. |
| “Cache miss có nghĩa phải đọc SSD.” | Cache miss ở CPU có thể được giải quyết bởi mức cache khác hoặc RAM; truy cập SSD thuộc trường hợp I/O, chẳng hạn page fault phải nạp dữ liệu. |
| “Mọi CPU đều có đúng L1, L2, L3 và cache line 64 byte.” | Đây là cấu hình thường gặp, không phải quy chuẩn bắt buộc. |
| “Bộ nhớ có cache coherence thì không cần khóa hoặc atomic.” | Coherence và đồng bộ/thứ tự bộ nhớ xử lý những yêu cầu khác nhau. |
| “Chuyển ngữ cảnh luôn xóa hết CPU cache.” | Chuyển ngữ cảnh thay trạng thái luồng cần thiết; nội dung cache có thể còn hoặc bị thay thế theo hoạt động hệ thống, không mặc định bị xóa toàn bộ. |
| “RAM lớn hơn hoặc CPU nhiều nhân hơn luôn giúp mọi chương trình nhanh hơn.” | Lợi ích chỉ có khi dung lượng RAM, độ song song hoặc tài nguyên tương ứng là nút thắt thực tế. |

## 10. Kết nối các lớp thành một bức tranh thống nhất

Khi chạy chương trình, hệ điều hành tổ chức **tiến trình, luồng và không gian địa chỉ**; nhân CPU thực thi **lệnh máy** của các luồng; **thanh ghi** giữ trạng thái/toán hạng cần sử dụng tức thời; **CPU cache** giúp tái sử dụng lệnh và dữ liệu gần nhân; **RAM** chứa các trang mã lệnh và dữ liệu mà hệ thống cần. Khi dữ liệu không sẵn ở một mức, phần cứng hoặc hệ điều hành phải xử lý để đáp ứng yêu cầu, và chi phí đó có thể chi phối hiệu năng.

Khi đọc một dấu hiệu như “chương trình chậm”, hãy xác định nó đang **tính toán**, **đợi bộ nhớ**, **đợi I/O** hay **đợi tài nguyên đồng thời** trước khi tối ưu. Hiểu đúng vai trò của CPU, thanh ghi, RAM và cache là nền tảng để giải thích hành vi runtime của bất kỳ chương trình hay phần mềm nào, độc lập với ngôn ngữ lập trình đã tạo ra nó.
