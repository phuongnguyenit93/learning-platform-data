# Đọc, ghi và trạng thái vị trí trong một luồng dữ liệu

Chương trình thường trao đổi dữ liệu với tệp, bộ nhớ, thiết bị, pipe, socket hoặc một thành phần khác. Thay vì phải biết mọi chi tiết của từng nguồn và đích, runtime có thể cung cấp một giao diện chung gọi là **luồng dữ liệu** (*stream*). Bên đọc lấy dữ liệu từ luồng; bên ghi đưa dữ liệu vào luồng. Với một số luồng, chương trình còn có thể di chuyển đến vị trí khác, đọc lại dữ liệu hoặc ghi đè một vùng đã có.

Để sử dụng stream đúng, cần hiểu trạng thái của nó: luồng đang mở hay đã đóng, được phép đọc hay ghi, vị trí hiện tại ở đâu, đã đến cuối dữ liệu chưa, thao tác gần nhất có lỗi không và dữ liệu đang nằm trong buffer nào. Một lần đọc có thể trả ít dữ liệu hơn yêu cầu; một lần ghi có thể chỉ chấp nhận một phần; vị trí logic của stream cũng không nhất thiết trùng với số byte đã đọc từ thiết bị.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này giải thích runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Stream có thể được cung cấp bởi runtime, thư viện, hệ điều hành, thiết bị hoặc giao thức. Các quy tắc cụ thể phụ thuộc loại stream và hợp đồng API, nhưng những nguyên tắc về đọc, ghi, vị trí và trạng thái có thể áp dụng rộng rãi.

## 1. Stream là gì?

### 1.1. Một giao diện cho nguồn và đích dữ liệu

**Stream** là một abstraction biểu diễn dòng dữ liệu được đọc từ một nguồn hoặc ghi đến một đích. Nguồn/đích có thể là:

- Tệp trên thiết bị lưu trữ.
- Pipe nối đầu ra của một thành phần với đầu vào của thành phần khác.
- Socket kết nối qua mạng.
- Thiết bị phần cứng hoặc giao diện I/O.
- Vùng nhớ hoặc buffer trong tiến trình.
- Một stream khác được bọc bởi lớp nén, mã hóa hoặc chuyển đổi định dạng.

~~~text
Nguồn dữ liệu ──► Input stream ──► Chương trình

Chương trình ──► Output stream ──► Đích dữ liệu
~~~

Stream giúp tách cách chương trình sử dụng dữ liệu khỏi chi tiết nguồn/đích. Tuy nhiên, không phải mọi stream đều có cùng khả năng. Tệp thông thường có thể hỗ trợ seek; pipe hoặc socket thường chỉ cho phép đọc/ghi theo dòng tiến triển và không hỗ trợ quay lại vị trí trước.

### 1.2. Stream và buffer

Stream thường có thể dùng một hoặc nhiều buffer để giảm số lần truy cập tầng bên dưới:

~~~text
Nguồn / thiết bị
      │
      ▼
Buffer của runtime hoặc thư viện
      │
      ▼
Chương trình đọc dữ liệu

Chương trình ghi dữ liệu
      │
      ▼
Buffer của runtime hoặc thư viện
      │
      ▼
Hệ điều hành / thiết bị / đích
~~~

Buffer giúp gom nhiều thao tác nhỏ thành các thao tác lớn hơn, giảm overhead I/O. Đổi lại, dữ liệu mà chương trình đã ghi vào buffer chưa chắc đã được chuyển ngay đến đích; dữ liệu vừa đọc có thể đã được lấy trước từ nguồn dù chương trình mới tiêu thụ một phần.

### 1.3. Stream không nhất thiết là một tệp

Tên gọi “file stream” đôi khi khiến người học nghĩ mọi stream đều có vị trí và kích thước như tệp. Thực tế:

| Loại stream | Đặc điểm thường gặp |
|---|---|
| Tệp thông thường | Có thể đọc/ghi theo vị trí, seek và biết kích thước nếu nguồn hỗ trợ |
| Pipe | Dữ liệu đi theo một chiều, thường không seek được |
| Socket | Dữ liệu đến theo mạng, có thể chia thành nhiều lần đọc và không mang ranh giới bản tin như một số giao thức ứng dụng |
| Thiết bị | Hành vi phụ thuộc driver và thiết bị; có thể có quy tắc đọc/ghi riêng |
| Memory stream | Dữ liệu nằm trong buffer bộ nhớ, thường hỗ trợ truy cập vị trí |
| Transform stream | Biến đổi dữ liệu khi đọc/ghi, ví dụ giải nén hoặc giải mã; vị trí có thể không ánh xạ trực tiếp sang byte nguồn |

## 2. Các chiều và chế độ của stream

### 2.1. Input stream và output stream

- **Input stream** cung cấp dữ liệu cho chương trình đọc.
- **Output stream** nhận dữ liệu từ chương trình ghi.

Một số đối tượng hỗ trợ cả đọc và ghi (*duplex* hoặc *bidirectional stream*). Nhưng khả năng đọc và ghi có thể có vị trí riêng, buffer riêng và quy tắc chuyển chế độ riêng.

### 2.2. Chế độ mở

Khi mở một stream, chương trình thường chọn chế độ truy cập:

- Chỉ đọc.
- Chỉ ghi.
- Đọc và ghi.
- Tạo mới hoặc ghi đè dữ liệu cũ.
- Ghi nối tiếp vào cuối dữ liệu hiện có (*append*).
- Truy cập nhị phân hoặc xử lý văn bản.

Chế độ mở quyết định thao tác nào hợp lệ và cách stream khởi tạo vị trí. Ví dụ, append thường hướng các lần ghi đến cuối dữ liệu theo hợp đồng của API; không nên suy ra rằng việc seek trước đó sẽ thay đổi nơi ghi nếu chế độ append có quy tắc riêng.

### 2.3. Trạng thái mở và đóng

Một stream thường bắt đầu ở trạng thái mở sau khi được tạo hoặc mở thành công. Khi đóng:

- Không được tiếp tục đọc/ghi qua handle đã đóng.
- Buffer ghi có thể được flush theo quy tắc close.
- Tài nguyên bên dưới có thể được giải phóng.
- Các thao tác đang chờ có thể bị hủy hoặc thất bại tùy loại stream.

Đóng stream wrapper không phải lúc nào cũng đóng tài nguyên nền. Một số API phân biệt quyền sở hữu stream với quyền sở hữu handle bên dưới. Cần biết ai chịu trách nhiệm close để tránh đóng hai lần hoặc làm mất tài nguyên mà thành phần khác vẫn đang dùng.

## 3. Vị trí hiện tại (stream position)

### 3.1. Vị trí biểu diễn điều gì?

Với stream hỗ trợ định vị, **position** biểu diễn điểm mà thao tác đọc hoặc ghi tiếp theo sẽ bắt đầu theo quy tắc của stream. Với một tệp nhị phân đơn giản, vị trí thường được tính bằng offset byte từ đầu tệp.

~~~text
Tệp:
Offset  0       4       8       12      16
        │       │       │       │       │
        ▼       ▼       ▼       ▼       ▼
        [ A ][ B ][ C ][ D ][ E ][ F ][ G ]
                        ▲
                  Position = 12

Lần đọc tiếp theo bắt đầu tại offset 12.
~~~

Nếu đọc 4 byte từ vị trí 12, vị trí logic tiếp theo thường là 16. Nếu ghi 3 byte tại vị trí 12, vị trí tiếp theo thường là 15. Quy tắc thực tế phụ thuộc loại stream, chế độ văn bản và API.

### 3.2. Vị trí logic và vị trí vật lý

Với stream có buffering, chương trình có thể đã đọc trước một khối lớn từ hệ điều hành vào buffer. Con trỏ bên dưới có thể đã tiến xa hơn vị trí mà chương trình đã tiêu thụ.

~~~text
Tệp / nguồn
    │ đọc trước một khối
    ▼
Buffer: [đã tiêu thụ][còn chờ đọc]
          ▲
          Vị trí logic của chương trình

Handle bên dưới có thể đã đọc đến cuối buffer.
~~~

Do đó, cần phân biệt:

- **Logical stream position:** vị trí mà API stream báo cho chương trình theo hợp đồng.
- **Underlying source position:** vị trí của handle hoặc nguồn bên dưới, có thể đã tiến trước do buffering.
- **Buffer cursor:** vị trí đọc/ghi bên trong buffer hiện tại.

Không nên tự điều chỉnh handle nền trong khi vẫn dùng stream có buffer nếu API không cho phép phối hợp; hai lớp có thể mất đồng bộ vị trí.

### 3.3. Vị trí đọc và vị trí ghi

Một stream hai chiều có thể dùng một vị trí chung hoặc hai vị trí độc lập:

~~~text
Bidirectional stream
  Read position  ──► điểm đọc tiếp theo
  Write position ──► điểm ghi tiếp theo
~~~

Không có một quy tắc duy nhất cho mọi API. Một số giao diện file dùng chung file position; một số abstraction tách read/write cursor; socket duplex có luồng nhận và gửi độc lập. Cần đọc hợp đồng của loại stream đang dùng.

### 3.4. Position không nhất thiết là số ký tự

Trong stream nhị phân, offset thường tính theo byte. Trong stream văn bản, vị trí có thể liên quan đến encoding, ký tự nhiều byte, newline transformation hoặc buffer giải mã.

Ví dụ, một ký tự Unicode có thể được mã hóa thành nhiều byte. Vì vậy:

- Số ký tự đã đọc không nhất thiết bằng số byte đã tiêu thụ.
- Offset byte không nhất thiết là ranh giới ký tự hợp lệ.
- Một số API văn bản dùng position token thay vì offset byte tùy ý.

## 4. Đọc dữ liệu (read)

### 4.1. Read yêu cầu tối đa bao nhiêu?

Một thao tác read thường yêu cầu đọc tối đa N byte hoặc N phần tử. Nó có thể trả về số lượng nhỏ hơn N mà không phải lỗi.

~~~text
Yêu cầu: read 100 byte
Kết quả: nhận được 40 byte

Điều này có thể xảy ra vì:
- hiện chỉ có 40 byte sẵn sàng,
- nguồn kết thúc trước khi đủ 100 byte,
- API trả về dữ liệu sẵn có thay vì chờ đủ,
- stream là non-blocking hoặc có quy tắc riêng.
~~~

Vì vậy, nếu giao thức yêu cầu đủ 100 byte, chương trình phải tích lũy nhiều lần đọc hoặc xử lý trạng thái chưa đủ dữ liệu. Không nên mặc định một lần read luôn lấp đầy buffer.

### 4.2. Read có thể trả một phần dữ liệu

Với tệp, pipe hoặc socket, số byte trả về có thể nhỏ hơn số byte yêu cầu. Chương trình cần:

1. Theo dõi số byte đã nhận.
2. Tính vùng buffer còn trống.
3. Tiếp tục đọc nếu cần và nếu stream còn khả năng cung cấp dữ liệu.
4. Phân biệt EOF, lỗi và trạng thái tạm thời chưa có dữ liệu.

Mã giả đọc đủ một vùng:

~~~text
received = 0
while received < required:
    n = read(stream, buffer + received, required - received)

    nếu n > 0:
        received = received + n
    nếu EOF:
        xử lý dữ liệu chưa đủ theo giao thức
    nếu lỗi:
        xử lý lỗi
    nếu would-block:
        chờ sự kiện rồi thử lại
~~~

Đây là mô hình tổng quát. Cách nhận biết EOF, lỗi và would-block khác nhau giữa API.

### 4.3. Read theo phần tử và read theo byte

Một API có thể đọc:

- Một số byte thô.
- Một số phần tử có kích thước cố định.
- Một dòng văn bản.
- Một bản ghi theo định dạng.
- Một thông điệp hoàn chỉnh theo giao thức.

Read theo byte không tự hiểu ranh giới dòng, record hoặc message. Ví dụ, một socket có thể trả một phần header, hoặc gộp dữ liệu từ nhiều lần gửi trong cùng một lần nhận. Lớp giao thức phía trên phải tự phân tích framing.

### 4.4. Blocking và non-blocking read

**Blocking read** có thể chờ đến khi có dữ liệu, EOF hoặc lỗi theo hợp đồng. **Non-blocking read** thường trả về ngay nếu hiện chưa có dữ liệu, với một trạng thái như would-block/try-again.

Không nên coi “chưa có dữ liệu” là EOF. Với socket hoặc pipe đang mở, dữ liệu có thể đến sau. Runtime event-driven thường đăng ký readiness notification rồi thử đọc lại khi nguồn sẵn sàng.

## 5. Ghi dữ liệu (write)

### 5.1. Write cũng có thể chỉ ghi một phần

Một thao tác write yêu cầu ghi N byte nhưng có thể chỉ chấp nhận một phần. Ví dụ, buffer gửi qua socket có thể được nhận 30 byte trong khi chương trình yêu cầu ghi 100 byte.

~~~text
Yêu cầu: write 100 byte
Kết quả: chấp nhận 30 byte

Chương trình còn 70 byte cần ghi tiếp.
~~~

Nếu API trả số byte đã chấp nhận, bên gọi phải theo dõi offset trong buffer và tiếp tục từ phần còn lại. Với non-blocking output, thao tác có thể trả would-block khi buffer nền đang đầy.

### 5.2. Write đủ dữ liệu

Mã giả:

~~~text
sent = 0
while sent < total:
    n = write(stream, buffer + sent, total - sent)

    nếu n > 0:
        sent = sent + n
    nếu would-block:
        chờ stream có thể ghi rồi thử lại
    nếu lỗi:
        xử lý lỗi và trạng thái dữ liệu đã gửi
~~~

Với một số API, write thành công chỉ có nghĩa dữ liệu đã được sao chép vào buffer của runtime hoặc hệ điều hành. Nó chưa chắc đã đến thiết bị hoặc được lưu bền vững.

### 5.3. Ghi nối tiếp (append)

Chế độ append hướng dữ liệu mới đến cuối stream theo hợp đồng của API. Nó hữu ích cho log hoặc tệp chỉ ghi thêm. Tuy nhiên, khi nhiều writer cùng append, tính nguyên tử của một lần ghi và thứ tự các bản ghi phụ thuộc nền tảng, kích thước thao tác và API.

Nếu cần mỗi bản ghi không bị xen kẽ hoặc cần thứ tự toàn cục, phải dùng cơ chế phối hợp writer, record framing hoặc giao thức ghi phù hợp.

### 5.4. Write không đồng nghĩa dữ liệu đã bền vững

Một lần ghi có thể đi qua nhiều tầng:

~~~text
Chương trình
    │
    ▼
Buffer của thư viện/runtime
    │ flush
    ▼
Buffer của hệ điều hành
    │ ghi thiết bị
    ▼
Cache của thiết bị / phương tiện lưu trữ
    │
    ▼
Dữ liệu được lưu theo mức bảo đảm của thiết bị
~~~

Write trả thành công có thể chỉ xác nhận một tầng đã nhận dữ liệu. Flush thường đẩy dữ liệu khỏi buffer của tầng hiện tại xuống tầng bên dưới, nhưng không nhất thiết bảo đảm dữ liệu đã được ghi bền vững lên phương tiện vật lý. Độ bền cần cơ chế đồng bộ lưu trữ riêng theo nền tảng và thiết bị.

## 6. EOF: cuối luồng dữ liệu

### 6.1. EOF là gì?

**EOF (End Of File/Stream)** biểu thị nguồn không còn dữ liệu tiếp theo trong luồng hiện tại. Với tệp thông thường, EOF thường tương ứng vị trí đọc đã đến cuối nội dung. Với pipe hoặc socket, EOF có thể biểu thị phía gửi đã đóng hướng gửi hoặc stream đã kết thúc.

EOF là trạng thái của luồng đọc, không nhất thiết là lỗi. Chương trình cần phân biệt EOF với lỗi I/O.

### 6.2. EOF có thể chỉ được nhận ra sau một lần đọc

Một số API chỉ đặt cờ EOF hoặc trả trạng thái EOF khi chương trình cố đọc vượt quá dữ liệu còn lại. Vì thế, sau khi đọc đúng byte cuối cùng, trạng thái EOF có thể chưa được đánh dấu cho đến lần đọc kế tiếp.

~~~text
Nội dung: [A][B][C]

Read 3 byte -> nhận A, B, C
EOF flag có thể vẫn chưa được đặt

Read tiếp -> không còn dữ liệu
EOF được báo theo hợp đồng API
~~~

Không nên dựa vào một quy tắc phổ quát; hãy xem cách API cụ thể biểu diễn EOF.

### 6.3. EOF trên socket và pipe

Với một số giao diện socket dạng stream, kết quả đọc bằng zero có thể báo phía đối tác đã đóng kết nối theo hướng gửi một cách có trật tự. Với pipe, EOF có thể xuất hiện khi mọi đầu ghi đã đóng và buffer đã cạn.

Nếu vẫn còn writer hoặc kết nối chưa đóng, một lần đọc không có dữ liệu thường không phải EOF. Nó có thể là trạng thái would-block hoặc cần chờ thêm.

### 6.4. EOF khác với dữ liệu rỗng

Một thông điệp hợp lệ có thể có payload dài zero byte, hoặc một bản ghi có thể biểu diễn giá trị rỗng. Điều đó khác với việc stream không còn dữ liệu. Giao thức cần có framing hoặc length field để phân biệt thông điệp rỗng với kết thúc stream.

## 7. Trạng thái và lỗi của stream

### 7.1. Những trạng thái thường gặp

Một stream có thể theo dõi:

- **Open/Closed:** tài nguyên đang mở hay đã đóng.
- **Readable/Writable:** thao tác đọc/ghi có được hỗ trợ không.
- **Position:** vị trí logic hiện tại nếu có.
- **EOF:** đã xác nhận không còn dữ liệu tiếp theo.
- **Error:** thao tác gần đây gặp lỗi.
- **Would-block/Not-ready:** thao tác chưa thể tiến triển ngay trên stream non-blocking.
- **Timeout/Cancelled:** thao tác chờ hết thời hạn hoặc bị hủy nếu API hỗ trợ.

Không phải API nào cũng lưu tất cả trạng thái trong một đối tượng. Có API trả mã trạng thái trực tiếp từ mỗi thao tác; có API lưu cờ lỗi/EOF để kiểm tra sau.

### 7.2. Phân biệt EOF, lỗi và would-block

| Kết quả | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| Có dữ liệu | Read đã nhận một phần hoặc toàn bộ dữ liệu | Xử lý số byte thực nhận |
| EOF | Nguồn không còn dữ liệu tiếp theo | Kết thúc đọc hoặc xử lý phần cuối |
| Error | Thao tác thất bại | Kiểm tra nguyên nhân, retry nếu phù hợp hoặc đóng stream |
| Would-block | Hiện chưa thể đọc/ghi mà không chờ | Đăng ký/chờ readiness rồi thử lại |
| Timeout | Hết thời gian chờ | Quyết định retry, hủy hoặc báo timeout |
| Cancelled | Thao tác bị hủy theo cơ chế API | Cleanup và không xử lý kết quả như thành công |

Không nên gộp mọi trường hợp “không nhận được byte” thành EOF. Làm vậy có thể khiến chương trình kết thúc sớm khi dữ liệu chỉ tạm thời chưa đến.

### 7.3. Lỗi có thể xuất hiện muộn

Với output buffering, thao tác write có thể thành công khi dữ liệu mới vào buffer. Lỗi thực sự có thể chỉ xuất hiện lúc flush hoặc close. Vì vậy, chương trình cần kiểm tra kết quả của cả write, flush và close theo hợp đồng API.

### 7.4. Trạng thái lỗi có thể cần được xóa hoặc khôi phục

Một số API giữ cờ lỗi cho đến khi được reset/clear hoặc stream được mở lại. Nếu chương trình tiếp tục thao tác mà không xử lý trạng thái lỗi trước đó, các lần đọc/ghi sau có thể không hoạt động như mong đợi.

Không nên tự xóa cờ lỗi để “thử lại” nếu chưa hiểu nguyên nhân và khả năng khôi phục. Một lỗi thiết bị hoặc kết nối đã đóng có thể không thể phục hồi bằng cách reset trạng thái cục bộ.

## 8. Seek và truy cập theo vị trí

### 8.1. Seek là gì?

**Seek** thay đổi vị trí hiện tại của stream để lần đọc hoặc ghi tiếp theo bắt đầu tại một offset khác. Các kiểu định vị thường gặp:

- Từ đầu stream.
- Từ vị trí hiện tại.
- Từ cuối stream.

~~~text
Offset:  0   1   2   3   4   5   6   7
Data:   [A] [B] [C] [D] [E] [F] [G] [H]

seek(2, FROM_START)
              ▲
              Vị trí tiếp theo ở offset 2
~~~

Seek hữu ích khi đọc header ở đầu tệp, sau đó nhảy đến một record, hoặc ghi cập nhật một vùng cụ thể.

### 8.2. Seek không có trên mọi stream

Pipe, socket stream và nhiều thiết bị tuần tự không thể quay lại dữ liệu đã tiêu thụ. Seek trên các nguồn đó có thể không được hỗ trợ hoặc trả lỗi.

Một số stream biến đổi như giải nén hoặc giải mã có thể hỗ trợ seek hạn chế bằng cách xây dựng index hoặc quay lại điểm checkpoint; không nên giả định offset của stream biến đổi tương ứng trực tiếp với offset nguồn.

### 8.3. Offset và kích thước

Với tệp nhị phân, offset thường là số byte tính từ đầu. Seek đến offset vượt quá EOF có thể hợp lệ trong một số trường hợp, đặc biệt khi ghi có thể tạo khoảng trống (*sparse region*). Đọc từ vùng chưa có dữ liệu có thể trả EOF; ghi vào đó có thể mở rộng tệp theo quy tắc của hệ thống.

Offset âm, vượt giới hạn hoặc không căn chỉnh theo định dạng có thể không hợp lệ. Cần kiểm tra kiểu số và overflow khi tính offset từ kích thước record hoặc chỉ số.

### 8.4. Seek trong stream văn bản

Với văn bản có encoding nhiều byte hoặc newline translation, vị trí ký tự và vị trí byte không giống nhau. Một API văn bản có thể chỉ cho phép seek đến các position token đã nhận từ thao tác tell trước đó, hoặc có quy tắc hạn chế khác.

Không nên cộng số ký tự vào position token rồi giả định đó là offset byte hợp lệ. Nếu cần định vị byte chính xác, hãy dùng stream nhị phân và tự xử lý encoding theo định dạng.

## 9. Tell: lấy vị trí hiện tại

Một thao tác **tell** trả vị trí hiện tại theo quy tắc của stream. Nó hữu ích để:

- Lưu điểm đọc hiện tại.
- Ghi nhận vị trí bắt đầu một record.
- Tính số byte đã tiêu thụ trong một định dạng nhị phân.
- Quay lại vị trí trước nếu stream hỗ trợ seek.

Với stream có buffer hoặc text transformation, giá trị tell có thể là vị trí logic hoặc token do API định nghĩa, không nhất thiết là vị trí vật lý của handle bên dưới.

Ví dụ:

~~~text
position = tell(stream)
record = read_record(stream)

nếu cần đọc lại:
    seek(stream, position)
    record = read_record(stream)
~~~

Đoạn mã chỉ đúng khi stream hỗ trợ seek và position được dùng theo đúng hợp đồng. Với socket hoặc pipe, không thể mặc định lưu position rồi quay lại.

## 10. Text stream và binary stream

### 10.1. Binary stream

Binary stream truyền dữ liệu dưới dạng byte. Runtime không tự hiểu byte đó là ký tự, số nguyên, ảnh hay cấu trúc dữ liệu. Chương trình hoặc lớp định dạng phía trên chịu trách nhiệm diễn giải.

Ưu điểm:

- Kiểm soát chính xác byte.
- Phù hợp định dạng nhị phân, giao thức và dữ liệu không phải văn bản.
- Offset thường có ý nghĩa theo byte.
- Tránh một số chuyển đổi tự động về newline hoặc encoding.

### 10.2. Text stream

Text stream cung cấp cách đọc/ghi văn bản theo encoding và quy tắc xử lý dòng của môi trường. Nó có thể:

- Giải mã byte thành ký tự khi đọc.
- Mã hóa ký tự thành byte khi ghi.
- Chuyển đổi newline giữa dạng bên trong và dạng nền tảng.
- Xử lý BOM hoặc lỗi encoding theo chính sách.

Text stream thuận tiện cho văn bản, nhưng byte count, character count và position có thể khác nhau.

### 10.3. Encoding

Một ký tự có thể được mã hóa thành một hoặc nhiều byte. Với UTF-8, độ dài mã hóa thay đổi theo ký tự. Một lần đọc cắt giữa chuỗi byte của một ký tự chưa chắc tạo ra một chuỗi văn bản hợp lệ.

Do đó, khi xử lý text stream theo chunk:

- Bộ giải mã cần giữ lại byte chưa đủ tạo thành ký tự hoàn chỉnh.
- Không được giả định mỗi byte là một ký tự.
- Cần chính sách rõ cho chuỗi byte sai encoding.
- Khi seek, phải tuân theo ranh giới và quy tắc của decoder.

### 10.4. Newline transformation

Các nền tảng có thể dùng quy ước xuống dòng khác nhau. Text stream có thể chuyển đổi giữa newline bên trong và byte biểu diễn trong tệp. Vì vậy, số byte trong tệp có thể khác số ký tự newline mà chương trình nhìn thấy.

Nếu định dạng yêu cầu byte chính xác, ví dụ giao thức mạng hoặc tệp nhị phân, nên dùng chế độ binary và tự kiểm soát byte đầu ra.

## 11. Buffering và flush

### 11.1. Vì sao cần buffer?

Thao tác I/O thường có chi phí cố định cho mỗi lần gọi. Nếu chương trình ghi từng byte riêng lẻ, overhead có thể lớn. Buffer gom nhiều dữ liệu rồi chuyển theo khối lớn hơn.

~~~text
Ghi từng phần nhỏ
  A ─► B ─► C ─► D
      nhiều lần gọi I/O

Ghi qua buffer
  A + B + C + D ─► một lần chuyển khối
~~~

### 11.2. Các kiểu buffering

| Kiểu | Mô tả | Hệ quả |
|---|---|---|
| Full buffering | Gom dữ liệu đến khi buffer đầy hoặc được flush | Hiệu quả cho I/O theo khối; dữ liệu có thể chưa đến đích ngay |
| Line buffering | Thường flush khi gặp ranh giới dòng hoặc điều kiện quy định | Thuận tiện cho output tương tác; phụ thuộc API |
| Unbuffered | Chuyển dữ liệu trực tiếp hoặc gần trực tiếp xuống tầng dưới | Có thể tăng số lần I/O; không đồng nghĩa thiết bị đã lưu bền vững |

Không phải stream nào cũng hỗ trợ hoặc dùng đúng ba chế độ này. Runtime có thể chọn mặc định theo loại đích, ví dụ terminal hay tệp.

### 11.3. Flush

**Flush** yêu cầu đẩy dữ liệu đang chờ trong buffer của stream xuống tầng bên dưới theo hợp đồng API. Nó hữu ích khi cần dữ liệu xuất hiện sớm, chẳng hạn log, prompt tương tác hoặc giao thức trao đổi.

Flush không nhất thiết:

- Ghi dữ liệu bền vững lên phương tiện vật lý.
- Bảo đảm bên nhận từ xa đã xử lý dữ liệu.
- Hoàn tất mọi buffer nằm sâu hơn trong driver, thiết bị hoặc mạng.

Nếu yêu cầu durability, cần dùng cơ chế đồng bộ lưu trữ hoặc xác nhận ở tầng giao thức thích hợp.

### 11.4. Khi nào nên flush?

- Trước khi chờ phản hồi có phụ thuộc vào dữ liệu vừa gửi.
- Khi ghi log cần xuất hiện kịp thời để chẩn đoán.
- Trước khi chuyển quyền truy cập stream cho thành phần khác theo hợp đồng.
- Khi đóng stream, nếu API không tự flush hoặc cần kiểm tra lỗi flush riêng.

Flush quá thường xuyên làm giảm lợi ích buffering. Chọn ranh giới flush theo yêu cầu độ trễ và độ bền dữ liệu.

## 12. Chuyển giữa đọc và ghi trên một stream

### 12.1. Stream hai chiều cần quy tắc chuyển chế độ

Một stream hỗ trợ cả đọc và ghi có thể không cho phép chuyển qua lại tùy ý. API có thể yêu cầu:

- Flush output trước khi bắt đầu đọc.
- Seek hoặc đồng bộ vị trí trước khi đổi hướng.
- Đảm bảo thao tác đọc trước đã hoàn tất.
- Dùng hai handle riêng cho input và output.

Các yêu cầu này giúp vị trí logic, buffer đọc và buffer ghi không bị lệch nhau.

### 12.2. Read-ahead có thể làm phức tạp việc ghi

Giả sử stream đã đọc trước một khối vào buffer. Vị trí bên dưới có thể đã tiến xa hơn vị trí logic của chương trình. Nếu chương trình ghi ngay qua handle nền mà không đồng bộ stream, dữ liệu có thể bị ghi tại vị trí không mong muốn.

Hãy dùng thao tác chuyển chế độ được API hỗ trợ; không trộn truy cập qua wrapper và handle nền nếu chưa đồng bộ.

### 12.3. Duplex socket

Một socket hai chiều thường có hướng nhận và hướng gửi riêng. Chương trình có thể gửi request trong khi vẫn nhận dữ liệu, nhưng cần quản lý thứ tự thông điệp, framing và đóng từng hướng theo giao thức.

Đóng hướng gửi không nhất thiết đóng hướng nhận ngay. Hành vi phụ thuộc giao thức và API socket.

## 13. Đọc theo record và framing

### 13.1. Stream byte không có ranh giới bản tin tự nhiên

Với socket stream hoặc pipe, một lần write của bên gửi không nhất thiết tương ứng một lần read của bên nhận. Dữ liệu có thể bị chia nhỏ hoặc gộp lại bởi buffer và tầng truyền tải.

~~~text
Bên gửi:
  write [HEADER + BODY]

Bên nhận có thể thấy:
  read [HEADER một phần]
  read [HEADER còn lại + BODY một phần]
  read [BODY còn lại]
~~~

Vì vậy, ứng dụng cần framing để biết một record hoặc message kết thúc ở đâu.

### 13.2. Length-prefixed framing

Một định dạng có thể đặt độ dài trước payload:

~~~text
[Length][Payload]

Ví dụ:
[0005][HELLO]
~~~

Bên đọc phải đọc đủ trường length, kiểm tra giới hạn, rồi tích lũy đủ số byte payload. Không được cấp buffer theo length không kiểm tra vì dữ liệu đầu vào có thể khai báo kích thước quá lớn hoặc gây overflow.

### 13.3. Delimiter-based framing

Một định dạng khác kết thúc record bằng dấu phân cách, ví dụ newline. Bên đọc phải tích lũy dữ liệu đến delimiter; một lần read có thể chứa một phần dòng hoặc nhiều dòng.

Nếu payload có thể chứa delimiter, giao thức cần escaping hoặc quy tắc encoding rõ ràng.

### 13.4. EOF giữa record

Nếu stream kết thúc khi mới nhận một phần header hoặc payload, đó có thể là dữ liệu bị cắt cụt thay vì kết thúc hợp lệ. Ứng dụng cần phân biệt EOF hợp lệ ở ranh giới record với EOF giữa record.

## 14. Nhiều đơn vị thực thi cùng dùng một stream

### 14.1. Vị trí dùng chung có thể gây race

Nếu hai thread cùng đọc một stream có một read position chung, chúng có thể cạnh tranh và mỗi bên nhận các phần dữ liệu khác nhau tùy thứ tự thực thi. Tương tự, nhiều writer có thể làm dữ liệu xen kẽ hoặc vị trí ghi thay đổi ngoài dự kiến.

~~~text
Thread A ── read(stream)
                   ▲
                   │ cùng vị trí
Thread B ── read(stream)
~~~

Nếu cần một thứ tự đọc xác định, có thể dùng mutex, một reader duy nhất phân phối record hoặc API đọc theo offset độc lập nếu stream hỗ trợ.

### 14.2. Một số API có thao tác theo offset không thay đổi cursor

Một số hệ thống cung cấp thao tác đọc/ghi tại offset tường minh. Các thao tác này có thể tránh dùng chung cursor của stream, nhưng vẫn cần xem tính nguyên tử, đồng bộ và quy tắc khi nhiều bên ghi chồng lấn cùng vùng.

Đọc theo offset độc lập không tự bảo đảm dữ liệu ổn định nếu một thread khác đang ghi vùng đó.

### 14.3. Không giả định mọi handle đều có vị trí độc lập

Nhiều handle hoặc wrapper có thể chia sẻ trạng thái nền, bao gồm file position hoặc buffer. Việc mở/copy handle có thể có ngữ nghĩa khác nhau giữa hệ điều hành và API.

Nếu cần song song hóa I/O theo vùng, hãy xác minh liệu mỗi worker có cursor riêng, có dùng offset tường minh hay có cần đồng bộ. Không suy luận từ việc có nhiều biến handle rằng chúng chắc chắn độc lập.

## 15. Lifetime, ownership và đóng stream

### 15.1. Ai sở hữu stream?

Một stream có thể bọc một tài nguyên nền. Cần xác định:

- Ai mở tài nguyên?
- Ai chịu trách nhiệm flush?
- Ai được phép đóng?
- Có thành phần nào khác đang dùng stream không?
- Callback hoặc thao tác I/O bất đồng bộ còn giữ tham chiếu đến stream không?

Nếu đóng stream trong khi thao tác đang chờ, kết quả có thể là lỗi, cancellation hoặc hành vi phụ thuộc API.

### 15.2. Đóng đúng một lần

Đóng stream thường là bước giải phóng tài nguyên. Đường lỗi, timeout và cancellation cần được thiết kế để tránh đóng lặp hoặc dùng stream sau khi đóng.

Quản lý theo phạm vi (scope guard, finally, defer hoặc cơ chế tương đương) giúp bảo đảm close được thực hiện trên mọi đường thoát. Nếu stream được chuyển ownership cho thành phần khác, bên cũ không nên tiếp tục đóng.

### 15.3. Close có thể báo lỗi

Close có thể thực hiện flush cuối hoặc hoàn tất giao tiếp với tầng bên dưới. Vì vậy close đôi khi phát hiện lỗi ghi mà các lần write trước chưa báo. Nếu dữ liệu quan trọng, cần kiểm tra cả kết quả close thay vì bỏ qua.

## 16. Ví dụ tổng hợp: sao chép một tệp

Một thao tác sao chép tệp cần đọc nguồn theo từng khối và ghi sang đích:

~~~text
source = open_input(path_source)
destination = open_output(path_destination)

while true:
    n = read(source, buffer, BUFFER_SIZE)

    nếu n > 0:
        ghi_đủ(destination, buffer, n)
    nếu EOF:
        break
    nếu lỗi:
        xử_lý_lỗi_đọc()
        dừng

flush(destination)
close(source)
close(destination)
~~~

Đây là mã giả. Hàm ghi_đủ phải xử lý partial write; vòng đọc phải phân biệt EOF với lỗi; flush và close cần được kiểm tra nếu yêu cầu không được phép mất dữ liệu.

### 16.1. Vì sao đọc theo khối?

Đọc từng byte có thể tạo quá nhiều lần gọi I/O. Buffer vừa phải giúp giảm overhead mà không cần giữ toàn bộ tệp trong RAM. Kích thước buffer phù hợp phụ thuộc thiết bị, API, cache và workload.

### 16.2. Nếu nguồn là socket?

Socket có thể trả dữ liệu theo từng phần và không hỗ trợ seek. Nếu dữ liệu là message, chương trình cần framing để xác định ranh giới. Nếu socket non-blocking, phải chờ readiness khi thao tác trả would-block.

### 16.3. Nếu đích là output đã buffer?

Write có thể chỉ đưa byte vào buffer. Flush đẩy dữ liệu xuống tầng dưới; close có thể flush lần cuối và báo lỗi. Nếu cần xác nhận bên nhận đã xử lý, cần acknowledgment ở tầng giao thức chứ flush cục bộ là chưa đủ.

## 17. Chẩn đoán lỗi đọc, ghi và vị trí

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Thiếu dữ liệu sau một lần read | Partial read hoặc nguồn chưa có đủ dữ liệu | Kiểm tra số byte thực nhận và vòng lặp tích lũy |
| Chương trình kết thúc đọc quá sớm | Nhầm would-block với EOF | Phân biệt trạng thái chưa sẵn sàng và EOF |
| Dữ liệu ghi bị thiếu | Partial write hoặc lỗi flush/close | Theo dõi số byte đã ghi và kiểm tra mọi bước |
| Dữ liệu chưa xuất hiện ở đích | Buffer chưa flush hoặc tầng dưới chưa hoàn tất | Kiểm tra buffering, flush và acknowledgment |
| Seek đến vị trí sai trong văn bản | Nhầm ký tự với byte hoặc position token | Dùng đúng API text position hoặc stream binary |
| Đọc lại dữ liệu cũ | Vị trí chưa được seek hoặc buffer chưa đồng bộ | Kiểm tra logical position và underlying cursor |
| Hai thread nhận dữ liệu khó đoán | Dùng chung read cursor không đồng bộ | Dùng một reader, lock hoặc offset độc lập |
| Ghi đè sai vùng | Cursor thay đổi hoặc chuyển read/write không đúng | Kiểm tra chế độ mở, position và quy tắc chuyển hướng |
| EOF giữa record | Dữ liệu bị cắt cụt hoặc peer đóng sớm | Kiểm tra framing và trạng thái record |
| Close báo lỗi sau khi write thành công | Lỗi chỉ lộ ra khi flush/close | Xử lý lỗi cuối luồng và chính sách retry |

## 18. Quy trình sử dụng stream an toàn

1. **Xác định loại stream.** Tệp, pipe, socket, thiết bị hay transform stream?
2. **Xác định quyền và chế độ mở.** Chỉ đọc, chỉ ghi, hai chiều, append, text hay binary?
3. **Kiểm tra khả năng seek.** Không giả định mọi stream có vị trí có thể quay lại.
4. **Theo dõi số byte thực tế.** Read/write có thể hoàn thành một phần.
5. **Phân biệt trạng thái.** Dữ liệu, EOF, error, would-block, timeout và cancellation là các kết quả khác nhau.
6. **Hiểu buffering.** Phân biệt dữ liệu trong buffer ứng dụng, buffer hệ điều hành và dữ liệu đã đến đích.
7. **Dùng đúng encoding và framing.** Byte, ký tự, dòng và message có ranh giới khác nhau.
8. **Đồng bộ vị trí khi chia sẻ.** Nhiều reader/writer có thể tranh chấp cursor và buffer.
9. **Quản lý ownership/lifetime.** Đóng stream đúng owner và không đóng khi thao tác còn dùng.
10. **Kiểm tra flush và close.** Lỗi có thể xuất hiện muộn ở các bước này.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Stream là gì?

**Trả lời:** Là abstraction biểu diễn dòng dữ liệu được đọc từ một nguồn hoặc ghi đến một đích, chẳng hạn tệp, pipe, socket, thiết bị hoặc buffer.

**Câu 2.** Mọi stream có hỗ trợ seek không?

**Trả lời:** Không. Tệp và memory stream thường có thể hỗ trợ định vị; pipe và socket stream thường không cho quay lại dữ liệu đã tiêu thụ.

**Câu 3.** Vì sao logical position có thể khác vị trí của handle bên dưới?

**Trả lời:** Vì runtime hoặc thư viện có thể đọc trước vào buffer. Handle bên dưới đã tiến xa hơn lượng dữ liệu chương trình thực sự tiêu thụ.

**Câu 4.** Một lần read yêu cầu 100 byte nhưng chỉ nhận 40 byte có nhất thiết là lỗi không?

**Trả lời:** Không. Partial read là hành vi hợp lệ của nhiều stream; chương trình cần tiếp tục đọc hoặc xử lý trạng thái EOF/would-block/error.

**Câu 5.** Một lần write thành công có nghĩa dữ liệu đã bền vững trên thiết bị không?

**Trả lời:** Không nhất thiết. Dữ liệu có thể mới được nhận vào buffer của runtime hoặc hệ điều hành; durability cần cơ chế riêng.

**Câu 6.** EOF khác would-block thế nào?

**Trả lời:** EOF báo không còn dữ liệu tiếp theo; would-block báo hiện chưa thể tiến triển ngay nhưng dữ liệu có thể xuất hiện sau.

**Câu 7.** Vì sao offset của text stream không nhất thiết bằng số ký tự?

**Trả lời:** Encoding có thể dùng nhiều byte cho một ký tự và text stream có thể chuyển đổi newline hoặc duy trì trạng thái decoder.

**Câu 8.** Flush có luôn đồng nghĩa dữ liệu đã ghi xuống phương tiện lưu trữ vật lý không?

**Trả lời:** Không. Flush thường đẩy buffer hiện tại xuống tầng bên dưới; durability phụ thuộc thêm vào hệ điều hành, thiết bị và cơ chế đồng bộ lưu trữ.

**Câu 9.** Vì sao socket stream cần framing?

**Trả lời:** Vì ranh giới của lần gửi không nhất thiết trùng với lần nhận; dữ liệu có thể bị chia nhỏ hoặc gộp lại. Framing giúp bên nhận xác định ranh giới message.

**Câu 10.** Nhiều thread cùng đọc một stream có cursor chung có thể gây vấn đề gì?

**Trả lời:** Các lần đọc có thể cạnh tranh và tiêu thụ dữ liệu theo thứ tự khó dự đoán; cần một reader, đồng bộ hoặc API đọc theo offset phù hợp.

## 20. Tóm lược tư duy

Stream cung cấp một giao diện chung để đọc dữ liệu từ nguồn và ghi dữ liệu đến đích. Để dùng đúng, cần biết stream hỗ trợ hướng nào, có seek được không, vị trí hiện tại được tính theo byte hay token văn bản, và buffer nằm ở tầng nào.

Read và write có thể chỉ hoàn thành một phần. EOF khác lỗi và khác trạng thái would-block. Write thành công chưa chắc dữ liệu đã đến thiết bị hoặc được lưu bền vững; flush và close cũng có thể báo lỗi. Với text stream, encoding và newline làm cho số byte, số ký tự và vị trí không còn đồng nhất. Với socket/pipe, framing phải được xử lý ở tầng giao thức.

Khi nhiều đơn vị thực thi dùng chung stream, cần quản lý cursor, buffer, thứ tự và ownership. Hãy kiểm tra số byte thực tế, xử lý mọi trạng thái riêng biệt, đồng bộ vị trí theo hợp đồng API và đóng tài nguyên đúng owner. Đó là nền tảng để hiểu đọc, ghi và trạng thái vị trí trong runtime của chương trình và phần mềm nói chung.
