# Quyền đọc, ghi, thực thi gắn với các vùng được nạp

## 1. Từ tạo tác phần mềm đến vùng bộ nhớ đang hoạt động

Một tệp chương trình có thể chứa mã lệnh, dữ liệu khởi tạo, bảng ký hiệu và thông tin để nạp chương trình. Tuy nhiên, **tệp nằm trên thiết bị lưu trữ** và **các vùng bộ nhớ của chương trình đang chạy** không phải cùng một đối tượng. Khi chương trình hoạt động, hệ thống phải đặt mã và dữ liệu vào những vùng địa chỉ phù hợp, xác định vùng nào có thể đọc, ghi hoặc thực thi, rồi áp dụng các giới hạn này trong lúc CPU truy cập bộ nhớ.

Đây là chủ đề của bài **“Quyền đọc, ghi, thực thi gắn với các vùng được nạp”**, thuộc chương **Mã và tạo tác** trong module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. *Runtime* ở đây được hiểu là các cơ chế phục vụ **chương trình và phần mềm nói chung khi thực thi**, không phải runtime của riêng một ngôn ngữ lập trình.

Ví dụ, ứng dụng đang chạy có thể cần:

- Đọc những hằng số đã được nạp.
- Ghi trạng thái và dữ liệu đang thay đổi.
- Để CPU lấy lệnh từ vùng chứa mã hợp lệ.
- Chặn thao tác ghi nhầm vào vùng mã hoặc thực thi nhầm dữ liệu.

Những nhu cầu đó dẫn đến ba quyền cơ bản **R (read), W (write), X (execute)**. Quyền này giúp phân biệt **mục đích của vùng nhớ** và hỗ trợ cô lập lỗi, bảo vệ quá trình chạy.

Sau bài này, người học có thể phân biệt quyền trên tệp và quyền trên vùng nhớ, giải thích cách loader/runtime sử dụng quyền R/W/X, mô tả các vùng mã và dữ liệu thường gặp, nhận diện lỗi truy cập bộ nhớ, và giải thích những khác biệt trên hệ điều hành đa nhiệm, môi trường thực thi được quản lý và thiết bị nhúng.

## 2. Ba quyền R, W, X thực sự cho phép điều gì?

Đối với một vùng bộ nhớ đã được hệ thống bảo vệ, quyền truy cập nói lên **loại thao tác CPU hoặc tác nhân thực thi được phép thực hiện trên vùng ấy**.

| Quyền | Ý nghĩa | Ví dụ thao tác | Khi quyền bị từ chối |
| --- | --- | --- | --- |
| **R — Read** | Được đọc nội dung vùng nhớ như dữ liệu. | Đọc một bảng hằng số hoặc giá trị biến. | Truy cập đọc có thể gây lỗi bảo vệ/trap. |
| **W — Write** | Được thay đổi nội dung vùng nhớ. | Cập nhật bộ đếm hoặc nội dung buffer. | Truy cập ghi có thể gây lỗi bảo vệ/trap. |
| **X — Execute** | Được dùng vùng nhớ làm nguồn lấy lệnh để CPU thực thi. | CPU lấy lệnh tại địa chỉ của hàm đang chạy. | Lấy lệnh từ vùng không thực thi có thể gây lỗi bảo vệ/trap. |

Quyền thường được tổ hợp, chẳng hạn **R--** (chỉ đọc), **RW-** (đọc/ghi), **R-X** (đọc/thực thi). Ký hiệu **---** biểu thị không có quyền nào trong ba quyền; **RWX** biểu thị cả ba quyền. Có những hệ thống hỗ trợ tổ hợp đặc biệt như vùng chỉ thực thi, nhưng **tổ hợp hợp lệ và cách áp dụng tùy kiến trúc CPU, hệ điều hành và chính sách bảo vệ**. Không nên giả định mọi nền tảng đều cho phép mọi tổ hợp.

Một điều quan trọng: **X không phải quyền “mở một tệp để chạy”**. Ở đây, X nói về quyền **lấy lệnh máy từ một vùng địa chỉ đang được thực thi**. Khi người dùng khởi chạy tệp, hệ điều hành có thể kiểm tra quyền thực thi của *tệp* trước; khi CPU chạy, phần cứng và cơ chế quản lý bộ nhớ kiểm tra quyền của *vùng địa chỉ*. Hai lớp kiểm tra có liên quan nhưng khác nhau.

### Quyền được gắn ở mức nào?

Trên nhiều hệ điều hành có bộ nhớ ảo, quyền được áp dụng cho **trang bộ nhớ (page)** hoặc một đơn vị ánh xạ do phần cứng/hệ điều hành hỗ trợ, không gắn độc lập vào từng biến. Kích thước trang tùy kiến trúc và cấu hình; các trang thông thường có thể là vài KiB, nhưng không có một kích thước cố định cho mọi hệ thống.

Do đó, nếu một ứng dụng muốn bảo vệ một đoạn dữ liệu rất nhỏ, hệ thống có thể phải tính tới **ranh giới trang** và những dữ liệu khác cùng nằm trên trang. “Biến này là hằng” ở mức mã nguồn không tự chứng minh trang chứa nó đã được OS đánh dấu R--.

## 3. Quyền của tệp tạo tác khác quyền của vùng được nạp

Một **tạo tác (artifact)** có thể là chương trình đã biên dịch, thư viện dùng chung, bytecode, script, tài nguyên hoặc gói triển khai. Nó là dữ liệu ở dạng lưu trữ/phân phối. Khi thực thi, một phần tạo tác được **nạp, ánh xạ hoặc diễn giải** trong bối cảnh của một chương trình đang chạy.

Các quyền cần tách ra:

| Đối tượng | Quyền điều khiển điều gì? | Chủ thể hoặc cơ chế điển hình |
| --- | --- | --- |
| **Tệp trên hệ thống tệp** | Ai được đọc nội dung tệp, thay đổi tệp, yêu cầu thực thi tệp hoặc đi qua thư mục, tùy OS. | Quyền tệp, ACL, chính sách bảo vệ, danh tính người dùng/tiến trình. |
| **Vùng bộ nhớ đã ánh xạ** | Lệnh thực thi trong tiến trình có được đọc, ghi hay lấy lệnh tại các địa chỉ đó hay không. | Trang/ánh xạ bộ nhớ, OS, CPU/MMU hoặc cơ chế tương đương. |
| **Quyền trong ứng dụng/runtime** | Một mô-đun, đối tượng hay thành phần phần mềm có được phép dùng API hoặc thao tác trên dữ liệu theo quy tắc riêng không. | Logic ứng dụng, hệ thống kiểu, kiểm tra truy cập, sandbox hoặc bộ thực thi. |

**Ba loại quyền có thể tồn tại đồng thời.** Ví dụ, một tệp chương trình trên đĩa có thể được người quản trị phép thay đổi nhưng khi chương trình chạy, trang chứa lệnh vẫn được ánh xạ **R-X** để mã đang chạy không được ghi vào chính vùng đó. Ngược lại, một tệp dữ liệu cho phép đọc không nhất thiết được phép ánh xạ thành mã thực thi; quyền và chính sách của hệ điều hành vẫn có thể giới hạn kiểu ánh xạ.

Với một script, hệ điều hành hoặc một bộ thực thi có thể **đọc nội dung tệp như dữ liệu**, rồi bộ thực thi diễn giải nó. Điều đó không đồng nghĩa các byte của tệp script phải được CPU lấy trực tiếp như lệnh máy. Quyền tệp cần thiết để gọi script trực tiếp có thể khác quyền cần thiết khi người dùng khởi chạy bộ thực thi và truyền tệp script làm đầu vào, tùy nền tảng.

## 4. Tạo tác được chuyển thành vùng thực thi như thế nào?

Với nhiều chương trình native trên hệ điều hành đa nhiệm, tạo tác thực thi chứa thông tin để bộ nạp (**loader**) dựng môi trường tiến trình: những vùng nào cần nạp, địa chỉ/bố trí, độ lớn, phần cần khởi tạo và các thuộc tính bảo vệ. Các định dạng tạo tác khác nhau có cách biểu diễn riêng; bài này xét cơ chế chung, không phụ thuộc một định dạng cụ thể.

~~~mermaid
flowchart TD
    A["Tạo tác trên lưu trữ<br/>Mã, dữ liệu, metadata nạp"]
    B["Loader / cơ chế nạp"]
    C["Không gian địa chỉ tiến trình"]
    X["Vùng lệnh<br/>thường R-X"]
    K["Hằng số<br/>thường R--"]
    D["Dữ liệu thay đổi<br/>thường RW-"]
    OS["OS và cơ chế quản lý bộ nhớ"]
    CPU["CPU / cơ chế bảo vệ bộ nhớ"]
    A -->|"Đọc metadata và nội dung cần dùng"| B
    B -->|"Tạo hoặc yêu cầu ánh xạ"| C
    C --> X
    C --> K
    C --> D
    B -.->|"Yêu cầu cấp/đổi bảo vệ"| OS
    OS -.->|"Thiết lập quyền được hỗ trợ"| CPU
~~~

Sơ đồ trình bày **trách nhiệm**, không hàm ý mỗi byte của tệp phải được sao chép vào RAM ngay khi khởi động. Nhiều OS có thể ánh xạ tệp vào bộ nhớ ảo và chỉ đưa một số trang vào RAM khi thực sự cần (nạp theo nhu cầu). Những trang chưa được truy cập vẫn có thể có mô tả ánh xạ và quyền hợp lệ.

Một quy trình nạp tổng quát có thể gồm:

1. **Nhận yêu cầu khởi chạy/nạp:** OS, host hoặc bộ thực thi xác định tạo tác và kiểm tra những điều kiện cần thiết như định dạng, quyền truy cập và khả năng tương thích.
2. **Đọc mô tả vùng cần nạp:** loader xác định phần chứa lệnh, dữ liệu khởi tạo, các vùng cần tạo thêm và thông tin liên kết.
3. **Bố trí vùng địa chỉ:** hệ thống ánh xạ tệp hoặc cấp vùng bộ nhớ; một số dữ liệu được đưa vào theo nhu cầu, một số vùng trống được khởi tạo.
4. **Hoàn thiện thông tin chạy:** tùy định dạng và cơ chế, cần xử lý relocation, liên kết thư viện, giải quyết địa chỉ hoặc chuẩn bị trạng thái runtime.
5. **Thiết lập bảo vệ phù hợp:** vùng chứa lệnh thường được cho phép thực thi; vùng dữ liệu thay đổi được cấp quyền ghi; có những trang tạm thời cần quyền khác trong giai đoạn nạp.
6. **Chuyển điều khiển:** chương trình bắt đầu tại điểm khởi động thích hợp. Trong lúc chạy, các phép đọc, ghi và lấy lệnh được kiểm soát theo quyền hiện tại.

**Section và segment không hoàn toàn đồng nghĩa.** Trong nhiều định dạng chương trình, *section* mô tả tổ chức logic phục vụ liên kết, gỡ lỗi hoặc phân loại nội dung; *segment* hay đơn vị nạp mô tả cách các phần được đưa vào bộ nhớ. Một segment có thể chứa nhiều section, và quyền bảo vệ thực tế áp dụng lên các trang/ánh xạ sau khi nạp. Vì vậy không nên suy thẳng quyền của mọi biến chỉ từ tên section.

## 5. Các vùng mã và dữ liệu điển hình của một tiến trình

Hãy hình dung một tiến trình có nhiều vùng địa chỉ phục vụ những mục đích khác nhau. Bảng sau mô tả **cách bố trí thường gặp**, không phải sơ đồ bắt buộc cho mọi chương trình:

| Vùng khái niệm | Chứa gì? | Quyền thường gặp | Ghi chú |
| --- | --- | --- | --- |
| **Vùng mã máy (code/text)** | Lệnh máy của chương trình hoặc thư viện đã nạp. | R-X | Mã đang thực thi thường cần X; chính sách và kiến trúc có thể hỗ trợ chỉ X. |
| **Dữ liệu chỉ đọc (read-only data)** | Hằng, bảng tra cứu, một số chuỗi và metadata chỉ đọc. | R-- | Không phải mọi đối tượng “không đổi” trong chương trình đều nằm ở đây. |
| **Dữ liệu khởi tạo có thể thay đổi** | Các giá trị được lưu sẵn trong tạo tác và có thể cập nhật lúc chạy. | RW- | Giá trị ban đầu có thể đến từ tệp, nhưng các thay đổi thuộc trạng thái tiến trình. |
| **Dữ liệu chưa khởi tạo/khởi tạo bằng 0** | Vùng dữ liệu cần cấp và thiết lập giá trị ban đầu theo định dạng/quy ước thực thi. | RW- | Không nhất thiết có các byte tương ứng được ghi đầy đủ trong tệp trên đĩa. |
| **Heap / vùng cấp phát động** | Đối tượng, buffer và dữ liệu cấp phát trong lúc chạy. | RW- | Chính sách quản lý cấp phát của runtime/thư viện không thay thế quyền trang của OS. |
| **Stack / vùng ngăn xếp** | Khung lời gọi và dữ liệu tạm của luồng, tùy kiến trúc. | RW- | Thường được đặt không thực thi nếu hệ thống hỗ trợ; có thể có trang canh (guard page). |
| **Vùng mã sinh lúc chạy** | Lệnh được tạo bởi trình biên dịch động hoặc bộ sinh mã. | Có thể chuyển từ RW- sang R-X | Chính sách chuyển quyền tùy runtime, OS và phần cứng. |
| **Vùng ánh xạ tệp/thiết bị** | Nội dung tệp, bộ đệm chia sẻ hoặc I/O ánh xạ. | Tùy mục đích và chính sách | Có thể chỉ đọc, đọc/ghi hoặc kiểu bảo vệ khác; không mặc định là mã. |

Một cách minh họa **mang tính khái niệm**, không biểu diễn địa chỉ thật hay thứ tự bố trí bắt buộc:

~~~text
Không gian địa chỉ của một tiến trình

┌──────────────────────────────────────────┐
│ Mã chương trình, thư viện          R-X   │
├──────────────────────────────────────────┤
│ Dữ liệu chỉ đọc                   R--   │
├──────────────────────────────────────────┤
│ Dữ liệu có thể thay đổi           RW-   │
├──────────────────────────────────────────┤
│ Heap và vùng cấp phát động        RW-   │
├──────────────────────────────────────────┤
│ Vùng ánh xạ khác                  tùy   │
├──────────────────────────────────────────┤
│ Stack, vùng canh                  RW-/---│
└──────────────────────────────────────────┘

Các vùng có thể bị tách, xen kẽ, thay đổi địa chỉ
hoặc xuất hiện nhiều lần tùy OS và runtime.
~~~

Trong thực tế, một chương trình có thể có **nhiều luồng, nhiều stack, nhiều vùng heap, nhiều thư viện và nhiều ánh xạ động**. Việc bảo vệ được thực hiện trên từng vùng/trang thích hợp, không nhất thiết tồn tại đúng một khu text, một khu heap hay thứ tự như hình.

### Quyền có thể thay đổi theo giai đoạn

Một vùng chỉ đọc sau khi khởi động có thể cần được điền dữ liệu hoặc hoàn thiện liên kết trong lúc nạp. Loader có thể dùng một cách nạp cho phép thiết lập nội dung rồi chuyển sang quyền hạn chế hơn khi đã xong, nếu nền tảng hỗ trợ. Do đó **quyền tại một thời điểm** chưa chắc trùng với quyền ở thời điểm trước đó.

Tuy vậy, không được suy ra rằng mọi vùng R-X đều từng là RWX, hoặc runtime luôn có quyền đổi bất kỳ trang nào. Việc đổi bảo vệ phải theo cơ chế và chính sách của nền tảng.

## 6. Ai thực thi giới hạn R/W/X khi chương trình đang chạy?

Trên hệ thống có **bộ nhớ ảo và MMU (Memory Management Unit)**, hệ điều hành quản lý các ánh xạ từ địa chỉ ảo của tiến trình đến bộ nhớ vật lý hoặc nguồn dữ liệu tương ứng, kèm thuộc tính bảo vệ. MMU và cơ chế bảo vệ của CPU kiểm tra quyền liên quan khi chương trình thực hiện truy cập. OS xử lý những tình huống cần can thiệp, chẳng hạn lỗi trang hoặc vi phạm bảo vệ.

~~~mermaid
flowchart TD
    A["Lệnh của chương trình<br/>đọc / ghi / lấy lệnh"]
    B["Địa chỉ ảo và loại truy cập"]
    C{"Ánh xạ hiện tại có cho phép?"}
    D["Tiếp tục truy cập<br/>theo cơ chế CPU và bộ nhớ"]
    E["Trap / page fault"]
    F{"OS có thể xử lý hợp lệ?"}
    G["Thiết lập trang, nạp theo nhu cầu<br/>hoặc xử lý copy-on-write"]
    H["Báo lỗi bảo vệ / kết thúc thao tác<br/>hoặc xử lý theo chính sách"]
    A --> B --> C
    C -->|"Có"| D
    C -->|"Chưa / không"| E --> F
    F -->|"Có"| G --> C
    F -->|"Không"| H
~~~

Không phải lần truy cập bộ nhớ nào cũng gọi vào kernel. Khi ánh xạ và quyền đang hợp lệ, phần cứng thường tự xử lý thao tác mà không cần chuyển chế độ hệ thống mỗi lần. OS thiết lập và quản lý chính sách; CPU thực thi các kiểm tra ở mức phần cứng nếu có cơ chế hỗ trợ.

### Một lỗi trang không nhất thiết là vi phạm quyền

**Page fault** có thể xuất hiện vì trang chưa hiện diện trong RAM và cần nạp theo nhu cầu, vì thao tác ghi vào trang dùng cơ chế **copy-on-write**, hoặc vì truy cập trái phép. Hai trường hợp đầu có thể được OS xử lý để chương trình tiếp tục; trường hợp sau có thể dẫn đến tín hiệu, ngoại lệ hoặc chấm dứt tiến trình tùy hệ thống.

Ví dụ, một ánh xạ chỉ đọc chia sẻ có thể dùng **copy-on-write** khi tiến trình cần sửa bản sao riêng: hệ thống tạo trang riêng theo chính sách ánh xạ, rồi cho phép ghi lên bản sao đó. Không nên đồng nhất “đang chia sẻ trang vật lý” với “không thể thay đổi dữ liệu ở địa chỉ ảo tương ứng”. Quyền, kiểu ánh xạ và hành vi ghi phải được xét cùng nhau.

### Quyền trang khác quyền ngôn ngữ

Runtime có thể cung cấp một đối tượng “chỉ đọc” hoặc bộ kiểm tra truy cập trong chương trình. Đây là quy tắc ở **mức mô hình thực thi/ứng dụng**; nó không tự chứng minh page table đánh dấu trang R--. Ngược lại, vùng được OS đánh dấu R-- sẽ chặn thao tác ghi ở mức bộ nhớ dù mã ứng dụng có lỗi logic cố ghi vào đó, trong phạm vi bảo vệ mà hệ thống thực sự cung cấp.

## 7. Phân biệt ba tình huống truy cập trên cùng một vùng

Giả sử sau khi nạp, có ba vùng với quyền hiện tại:

~~~text
Vùng A: R-X  (mã)
Vùng B: R--  (dữ liệu hằng)
Vùng C: RW-  (buffer)

Đọc dữ liệu từ A      -> có thể được phép nếu R thực sự có hiệu lực
Ghi dữ liệu vào A     -> không được phép theo W
Thực thi lệnh ở A     -> được phép theo X

Đọc dữ liệu từ B      -> được phép theo R
Ghi dữ liệu vào B     -> không được phép theo W
Thực thi lệnh ở B     -> không được phép theo X

Đọc dữ liệu từ C      -> được phép theo R
Ghi dữ liệu vào C     -> được phép theo W
Thực thi lệnh ở C     -> không được phép theo X
~~~

Các kết luận trên giả định ánh xạ tồn tại, người thực hiện có quyền truy cập thích hợp, không có hạn chế bổ sung và phần cứng áp dụng đúng các thuộc tính đã nêu. Một chương trình có thể vẫn thất bại vì địa chỉ không hợp lệ, vì cách ly tiến trình, chính sách sandbox hoặc ràng buộc của thiết bị ngay cả khi một số bit quyền có vẻ phù hợp.

**Thực thi một địa chỉ không có nghĩa gọi tên một hàm bất kỳ là hợp lệ.** X chỉ cho phép CPU lấy lệnh tại vùng đó; tính đúng đắn của địa chỉ, quy ước gọi, trạng thái chương trình và nội dung lệnh vẫn là những điều kiện khác. Vùng được phép thực thi không chứng minh mã trong đó an toàn hoặc có hành vi mong muốn.

## 8. Vì sao vùng mã thường không được ghi và vùng dữ liệu thường không được thực thi?

Một chính sách bảo vệ phổ biến là **W^X (write xor execute)**: không cho cùng một vùng bộ nhớ vừa có quyền ghi vừa có quyền thực thi tại cùng thời điểm. Mục tiêu là giảm khả năng dữ liệu bị ghi đè trở thành mã lệnh có thể chạy, và giảm nguy cơ thao tác ghi sai làm thay đổi mã đang thực thi.

Các thuộc tính thường đi cùng nhưng không đồng nhất:

- **NX/XD hoặc khả năng tương đương:** CPU/OS có thể đánh dấu một vùng không được lấy lệnh, chẳng hạn stack hoặc heap dữ liệu.
- **Read-only code/data:** giảm khả năng ghi nhầm vào mã hoặc hằng ở những trang được bảo vệ.
- **W^X:** hạn chế đồng thời cấp cả quyền W lẫn X cho một vùng/trang.
- **ASLR (ngẫu nhiên hóa bố trí địa chỉ):** thay đổi vị trí ánh xạ để khó dự đoán địa chỉ; nó không tự thay thế kiểm tra R/W/X.
- **Guard page và cách ly tiến trình:** giúp phát hiện một số truy cập vượt giới hạn hoặc ngăn truy cập ngoài phạm vi được cấp.

Những biện pháp trên hỗ trợ nhau nhưng **không tạo bảo đảm rằng phần mềm không thể bị khai thác**. Ví dụ, lỗi ghi ngoài vùng vẫn có thể phá dữ liệu trên trang RW- hợp lệ; vùng R-X vẫn có thể chứa mã độc nếu quy trình nạp đã chấp nhận tạo tác không đáng tin; chính sách bảo vệ còn phụ thuộc thiết bị và cấu hình.

Một số môi trường cho phép vùng RWX; môi trường khác giới hạn nghiêm ngặt hoặc yêu cầu quyền đặc biệt để tạo vùng có thể thực thi động. Không nên khẳng định mọi hệ điều hành đều bật W^X theo cùng một cách.

## 9. Khi runtime cần tạo mã ngay trong lúc chạy

Một số cơ chế runtime **biên dịch trong lúc chạy (JIT)**, dựng mã chuyên biệt cho thiết bị hoặc tạo các đoạn lệnh động. Chúng cần giải bài toán: **tạo byte lệnh bằng thao tác ghi**, nhưng sau đó **cho phép CPU lấy lệnh từ những byte ấy**. Điều này khác trường hợp chỉ nạp mã đã có trong tạo tác.

~~~mermaid
flowchart LR
    A["Cấp vùng chứa mã sẽ sinh<br/>cho phép ghi khi chuẩn bị"]
    B["Ghi byte lệnh<br/>và hoàn tất mã"]
    C["Đồng bộ bộ nhớ lệnh nếu kiến trúc yêu cầu"]
    D["Chuyển sang bảo vệ cho phép thực thi<br/>ví dụ R-X"]
    E["CPU thực thi mã được sinh"]
    A --> B --> C --> D --> E
~~~

Sơ đồ thể hiện **ý tưởng tổ chức**, không chỉ dẫn API hay thứ tự bắt buộc cho mọi CPU/OS. Trên một số nền tảng, trình tự đồng bộ instruction cache, đổi quyền và công bố mã cho các luồng khác đòi hỏi quy tắc chặt chẽ riêng; các hệ thống khác cung cấp cơ chế chuyên dụng để hỗ trợ chính sách W^X. Cũng có nền tảng không cho tiến trình tạo mã thực thi động.

Điểm cốt lõi là **quyền của vùng có thể thay đổi theo vòng đời**, nhưng thay đổi ấy phải được hệ thống cho phép. Một runtime không có đặc quyền mặc định để bỏ qua chính sách OS; việc ghi vào vùng mã đã bị bảo vệ vẫn có thể gây lỗi.

Mã được tạo bởi JIT cũng cần phân biệt với **mã dữ liệu trung gian**. Nếu CPU đang thực thi lệnh máy của bộ thông dịch, còn mã chương trình được biểu diễn dưới dạng bytecode mà bộ thông dịch đọc như dữ liệu, bytecode không nhất thiết nằm trong trang có quyền X. CPU thực thi **mã máy của bộ thông dịch**; bytecode được bộ thông dịch xử lý theo quy tắc của môi trường thực thi.

## 10. Ánh xạ tệp, dùng chung bộ nhớ và tính bền vững của dữ liệu

Một hệ điều hành có thể cho tiến trình ánh xạ nội dung tệp vào bộ nhớ ảo. Khi đó cần phân biệt:

- **Vùng ánh xạ chỉ đọc:** mã chương trình có thể đọc thông tin trong vùng nhưng không được ghi qua địa chỉ ánh xạ đó.
- **Ánh xạ riêng (private):** thay đổi có thể được lưu trên các trang riêng của tiến trình theo cơ chế copy-on-write, không tự động thay đổi tệp nguồn.
- **Ánh xạ chia sẻ (shared):** các thay đổi hợp lệ có thể hiển thị cho thực thể dùng chung và, với ánh xạ tệp phù hợp, được hệ thống đưa về lưu trữ theo quy tắc đồng bộ của nền tảng.

Các lựa chọn này còn chịu kiểm tra quyền mở tệp, loại ánh xạ và chính sách OS. **RW- trên bộ nhớ không đồng nghĩa tiến trình có quyền ghi tệp gốc**, và **ghi thành công vào RAM không đồng nghĩa dữ liệu đã được bảo đảm ghi bền vững xuống thiết bị lưu trữ**.

Tương tự, khi nhiều tiến trình dùng một thư viện chung, chúng có thể chia sẻ những trang mã chỉ đọc/thực thi để giảm dùng RAM, nhưng mỗi tiến trình vẫn có không gian địa chỉ và dữ liệu riêng theo cơ chế thích hợp. Sự dùng chung trang vật lý không làm cho mọi đối tượng dữ liệu của hai tiến trình tự động được chia sẻ.

## 11. Thiết bị nhúng và hệ thống không có OS đầy đủ

Trong hệ thống nhúng, quyền R/W/X có thể được thực hiện khác máy tính đa nhiệm:

| Kiểu nền tảng | Cơ chế có thể gặp | Hệ quả khi phân tích |
| --- | --- | --- |
| **Vi điều khiển không có MMU/MPU** | CPU truy cập những miền bộ nhớ/thiết bị theo khả năng phần cứng, không có bảng quyền trang của tiến trình. | Phân biệt mã và dữ liệu bằng bố trí bộ nhớ, quy trình nạp và cấu hình phần cứng; không suy rằng có R/W/X từng trang như OS desktop. |
| **Vi điều khiển có MPU** | Bộ bảo vệ bộ nhớ hỗ trợ cấu hình vùng và thuộc tính truy cập theo đặc quyền/chế độ chạy. | Có thể hạn chế truy cập giữa các vùng, nhưng số vùng, độ phân giải và cách triển khai phụ thuộc chip. |
| **Thiết bị có MMU và OS nhúng** | Có thể có không gian địa chỉ và ánh xạ trang tương tự các hệ điều hành đa nhiệm. | Phân tích quyền của tiến trình, kernel và runtime theo khả năng của OS/CPU cụ thể. |

Một firmware có thể **thực thi trực tiếp từ bộ nhớ flash (execute in place, XIP)** mà không cần chép toàn bộ lệnh vào RAM. Dữ liệu thay đổi thường được đặt ở RAM hoặc vùng lưu trữ phù hợp. Flash có thể được lập trình/xóa thông qua bộ điều khiển và một quy trình đặc biệt; khả năng cập nhật firmware **không có nghĩa** CPU được phép ghi từng byte vào vùng mã như ghi RAM thông thường.

Ở hệ bare-metal, firmware có thể vừa thực hiện logic ứng dụng vừa khởi tạo ngoại vi và tổ chức bộ nhớ. Khi không có OS và MMU, sẽ không có cơ chế bảo vệ trang do kernel quản lý giống mô hình tiến trình desktop. Nếu hệ thống có MPU, quyền của từng vùng phụ thuộc cấu hình MPU và chế độ đặc quyền của CPU.

Không nên suy ra rằng “runtime” buộc phải có kernel, bộ quản lý bộ nhớ ảo hoặc máy ảo. **Phạm vi runtime của chương trình** vẫn có thể gồm mã khởi động, thư viện, trình quản lý ngắt và những cơ chế giúp phần mềm hoạt động trên chính phần cứng ấy.

## 12. Ví dụ xuyên suốt: chương trình có mã, hằng và vùng dữ liệu động

Giả sử một chương trình phải đọc bảng giá trị cố định, tính kết quả và lưu tạm dữ liệu:

~~~text
THIẾT KẾ LOGIC (mã giả, không thuộc ngôn ngữ cụ thể)

bảng_hệ_số = [2, 4, 8]       # dữ liệu chỉ dùng để đọc

hàm tính(đầu_vào):
    bộ_đệm = cấp_phát(3)     # vùng dữ liệu có thể cập nhật
    cho mỗi vị_trí:
        bộ_đệm[vị_trí] = đầu_vào * bảng_hệ_số[vị_trí]
    trả_về bộ_đệm
~~~

Với một triển khai native và cách nạp thông dụng, nội dung có thể được tổ chức như sau:

1. **Lệnh máy của hàm tính** nằm trong các trang có quyền thực thi (ví dụ R-X).
2. **Bảng hệ số** có thể nằm trong các trang chỉ đọc (R--) nếu công cụ và mô hình thực thi bố trí như vậy.
3. **Bộ đệm được cấp phát khi chạy** có thể nằm trong heap hoặc vùng dữ liệu RW-.
4. Khi CPU gọi hàm, nó **lấy lệnh** từ vùng mã; khi nhân hệ số, nó **đọc** bảng; khi lưu kết quả, nó **ghi** vào bộ đệm.

Giả sử xuất hiện một lỗi khiến chương trình cố sửa trực tiếp trang R-- của bảng. Nếu hệ thống thực sự áp dụng bảo vệ R--, thao tác ghi có thể bị chặn và chương trình nhận lỗi bảo vệ. Nếu nó cố chuyển điều khiển đến bộ đệm RW- trong khi vùng ấy không có X, CPU cũng có thể từ chối lấy lệnh.

Điều **không thể kết luận chỉ từ mã giả** là mỗi đối tượng chắc chắn nằm ở segment nào hoặc có trang nào được đánh dấu chính xác ra sao. Trình biên dịch, bộ nạp, cấu hình runtime, kiến trúc CPU và chính sách OS có thể bố trí khác. Một runtime thông dịch có thể chứa cả bảng và biểu diễn hàm trong heap dữ liệu, trong khi lệnh máy thực sự được chạy là mã của bộ thực thi.

## 13. Chẩn đoán lỗi liên quan quyền vùng nạp

Khi gặp sự cố đọc, ghi hoặc thực thi, trước tiên cần xác định **lỗi xuất hiện ở bước nạp, ở quyền tệp, hay trong khi CPU truy cập vùng nhớ**.

| Hiện tượng | Khả năng cần xem xét | Cách quan sát |
| --- | --- | --- |
| Không thể khởi chạy tạo tác | Thiếu quyền tệp, định dạng không hỗ trợ, kiến trúc không phù hợp, chính sách OS hoặc thiếu bộ thực thi. | Kiểm tra loại tạo tác, nền tảng đích, danh tính tiến trình và lỗi từ loader. |
| Chương trình đã chạy nhưng truy cập ghi gây lỗi | Ghi vào trang chỉ đọc, địa chỉ sai, vùng đã giải phóng hoặc bảo vệ đã thay đổi. | Xác định địa chỉ gây lỗi, loại truy cập, ánh xạ hiện tại và đường đi tạo địa chỉ. |
| Chuyển điều khiển đến một vùng dữ liệu gây lỗi | Trang không có X, địa chỉ đích không hợp lệ hoặc trạng thái chương trình hỏng. | Xác định địa chỉ lấy lệnh, quyền vùng chứa địa chỉ và nơi tạo mục tiêu nhảy. |
| Runtime tạo mã động nhưng không thể thực thi | OS từ chối quyền thực thi động, trình tự bảo vệ/chia sẻ mã chưa đúng, hoặc sai tương thích CPU. | Kiểm tra chính sách nền tảng, thông tin lỗi khi cấp/đổi bảo vệ và quy trình công bố mã. |
| Giá trị thay đổi trong RAM nhưng tệp vẫn như cũ | Ánh xạ riêng, buffer chưa đồng bộ hoặc thay đổi chỉ ở trạng thái tiến trình. | Kiểm tra loại ánh xạ và quy tắc ghi dữ liệu bền vững. |
| Bảo vệ mong đợi khác thực tế | Metadata nạp, căn chỉnh trang, loader, cờ biên dịch hoặc chính sách OS khác giả định. | Quan sát bản đồ vùng nhớ đang chạy và cách loader ánh xạ từng vùng. |

Các công cụ quan sát vùng nhớ, trình gỡ lỗi và thông tin lỗi của hệ điều hành thường cho biết **địa chỉ, loại truy cập và quyền ánh xạ tại thời điểm sự cố**. Phân tích phải dựa vào thông tin thực tế này; không nên chỉ nhìn thấy tên một biến hằng trong mã nguồn rồi kết luận đó chắc chắn là lỗi ghi vào trang R--.

Trong một hệ nhúng, cần quan sát bản đồ bộ nhớ của chip, cấu hình MPU/MMU nếu có, vùng flash/RAM, chế độ đặc quyền và báo lỗi phần cứng. Phương pháp quan sát khác nhau nhưng câu hỏi cốt lõi không đổi: **địa chỉ nào, thao tác gì, quyền gì, ai áp dụng quyền đó?**

## 14. Những nhầm lẫn thường gặp

**“Tệp có quyền thực thi thì mọi byte của tệp đều được nạp vào trang X.”** Không. Loader chỉ ánh xạ phần cần thiết và áp dụng quyền theo vai trò từng vùng; dữ liệu đi kèm có thể không được thực thi.

**“Vùng được nạp R-X là bất biến vĩnh viễn.”** Không nhất thiết. R-X mô tả quyền hiện tại. Nếu OS và chính sách cho phép, quyền ánh xạ có thể thay đổi; ánh xạ cũng có thể được thay thế khi nạp lại chương trình. Trong thời gian trang chỉ có R-X, thao tác ghi thông thường không được phép.

**“Hễ có lỗi page fault là chương trình đã truy cập trái phép.”** Không. Nạp trang theo nhu cầu và copy-on-write cũng có thể tạo page fault hợp lệ được OS xử lý.

**“Dữ liệu được khai báo không đổi thì chắc chắn nằm trong R--.”** Không. Tính bất biến ở mức lập trình và bảo vệ trang là hai tầng khác nhau. Runtime có thể quản lý giá trị không đổi trên heap RW- bằng quy tắc phần mềm.

**“Trang RW- có thể chứa lệnh máy nên CPU sẽ chạy được.”** Không. Sự tồn tại của byte giống mã lệnh không cấp quyền X. Nếu CPU/OS đang bảo vệ trang là không thực thi, thao tác lấy lệnh sẽ bị từ chối.

**“Có W^X thì mọi lỗi bộ nhớ đều được chặn.”** Không. W^X giới hạn một kiểu tổ hợp quyền; lỗi truy cập trong vùng RW- hợp lệ, sai quy tắc đối tượng và nhiều lỗi logic khác vẫn có thể xảy ra.

**“Hệ nhúng bắt buộc phải có các segment và page table như hệ điều hành máy tính.”** Không. Một vi điều khiển có thể có bản đồ flash/RAM cố định, không có MMU; MPU nếu có áp dụng cách bảo vệ khác.

## 15. Tình huống tự kiểm tra

**Tình huống 1 — Quyền tệp và quyền nhớ.** Một tệp thực thi trên đĩa có thể được người dùng sửa, nhưng chương trình đang chạy không thể ghi vào trang mã của nó. Có mâu thuẫn không? **Không.** Quyền sửa tệp và quyền W của ánh xạ mã trong tiến trình là hai cơ chế khác nhau.

**Tình huống 2 — Trang không hiện diện.** Chương trình đọc một vùng chỉ đọc được ánh xạ hợp lệ, lần đầu phát sinh page fault rồi tiếp tục thành công. Điều gì có thể xảy ra? **OS nạp trang theo nhu cầu.** Page fault không nhất thiết là lỗi quyền.

**Tình huống 3 — Sinh mã lúc chạy.** Runtime cần tạo các lệnh mới rồi thực thi chúng. Vì sao thường cần quy trình quản lý quyền riêng? **Bởi quá trình tạo mã cần ghi, còn quá trình chạy mã cần X.** Nền tảng có thể buộc chuyển đổi bảo vệ hoặc sử dụng cơ chế chuyên dụng theo chính sách.

**Tình huống 4 — Script và lệnh máy.** Một bộ thông dịch đọc bytecode từ vùng RW-. Có phải CPU đang thực thi trực tiếp bytecode ở vùng ấy? **Không nhất thiết.** CPU có thể đang chạy mã máy R-X của bộ thông dịch và đọc bytecode như dữ liệu.

**Tình huống 5 — Flash trên thiết bị nhúng.** Firmware chạy trực tiếp từ flash nhưng cần quy trình đặc biệt để cập nhật nội dung. Có thể kết luận vùng flash có quyền RWX như RAM không? **Không.** Thực thi từ flash và lập trình/xóa flash là các cơ chế truy cập khác nhau.

**Tình huống 6 — Thay đổi dữ liệu qua ánh xạ tệp.** Tiến trình thay đổi dữ liệu trong ánh xạ private nhưng tệp gốc không đổi. Đây có nhất thiết là lỗi ghi? **Không.** Thay đổi có thể chỉ nằm trong bản sao riêng theo cơ chế copy-on-write.

## 16. Ghi nhớ

**Quyền R/W/X của vùng được nạp trả lời câu hỏi CPU được phép làm gì tại những địa chỉ đang được thực thi.** Nó khác với quyền truy cập tệp trên lưu trữ và khác với quy tắc truy cập đối tượng do ứng dụng hoặc runtime tự áp dụng.

Một tạo tác có thể được loader đưa vào nhiều vùng với chức năng riêng: **mã thường cần X, dữ liệu thay đổi cần W, dữ liệu hằng có thể được bảo vệ chỉ đọc**. Hệ điều hành và phần cứng hỗ trợ kiểm tra quyền ở mức phù hợp; những hệ thống nhúng không có MMU có thể sử dụng cách bố trí và cơ chế bảo vệ khác. Quyền còn có thể thay đổi trong những giai đoạn như nạp thư viện hoặc tạo mã động.

Khi quan sát một vấn đề runtime, hãy xác định **tạo tác nào được nạp, vùng nào chứa dữ liệu hay lệnh, quyền hiện tại ra sao, thao tác đọc/ghi/lấy lệnh nào xảy ra và thành phần nào thực thi giới hạn**. Cách phân tích này áp dụng cho phần mềm nói chung, độc lập với ngôn ngữ lập trình và công nghệ runtime cụ thể.
