# Chế độ mở tệp, ghi nối tiếp và cắt ngắn nội dung

## 1. Vì sao chế độ mở tệp ảnh hưởng tới dữ liệu?

Khi một chương trình mở tệp, nó không chỉ lấy một handle để đọc hoặc ghi. Nó còn chọn cách tương tác với nội dung hiện có: tạo tệp nếu chưa tồn tại, từ chối nếu tệp đã tồn tại, ghi đè nội dung cũ, ghi nối tiếp vào cuối tệp hoặc mở để đọc và ghi theo vị trí hiện tại. Một lựa chọn sai có thể làm mất dữ liệu cũ ngay khi mở tệp, ghi nhầm vào giữa nội dung, hoặc khiến nhiều tiến trình ghi đè lên nhau.

Ba chế độ thường gặp cần hiểu rõ:

- **Create/open:** mở tệp hiện có hoặc tạo mới theo điều kiện được chọn.
- **Append:** ghi dữ liệu ở cuối tệp, thường không phụ thuộc vị trí seek hiện tại.
- **Truncate:** cắt kích thước tệp về 0 hoặc một kích thước nhỏ hơn, loại bỏ phần nội dung nằm sau điểm cắt.

Các chế độ này thường được kết hợp thành open flags hoặc options. Chúng có thể tác động ngay tại thời điểm mở, trước khi chương trình thực hiện lệnh ghi đầu tiên.

Bài học thuộc chương **Hệ thống tệp** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là semantics của open modes, file offset, append, truncate, hành vi khi nhiều writer cùng truy cập và các lựa chọn an toàn cho file log, file cấu hình và dữ liệu quan trọng.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Open mode / open flags** | Tập tùy chọn quy định quyền truy cập và hành vi khi mở tệp |
| **Create** | Tạo tệp mới nếu chưa tồn tại, tùy mode |
| **Truncate** | Giảm kích thước tệp, thường về 0 khi mở bằng chế độ truncate |
| **Append** | Ghi ở cuối tệp thay vì ghi tại vị trí hiện tại |
| **File offset / file position** | Vị trí đọc/ghi hiện tại trong luồng tệp |
| **Seek** | Thay đổi file offset tới vị trí được chỉ định |
| **Overwrite** | Ghi dữ liệu lên vùng đã có nội dung |
| **Exclusive create** | Chỉ tạo nếu tên chưa tồn tại; thất bại nếu đã có |
| **Open file description** | Trạng thái kernel gắn với lần mở, có thể chứa offset và file status flags |

**Append và truncate là hai hành vi khác nhau.** Append quyết định vị trí ghi; truncate thay đổi độ dài nội dung. Một file có thể được mở với append mà không bị truncate, hoặc được truncate rồi ghi từ đầu.

## 2. Open file: handle, descriptor và trạng thái mở

Khi mở một tệp, hệ điều hành hoặc runtime tạo một handle/descriptor đại diện cho phiên truy cập. Chương trình dùng handle đó để đọc, ghi, seek, đồng bộ hoặc đóng tệp.

Ở mức khái quát, thao tác open cần xác định:

- Đường dẫn tệp cần mở.
- Có cho phép đọc, ghi hay cả hai.
- Nếu tệp chưa tồn tại thì có tạo mới không.
- Nếu tệp đã tồn tại thì có giữ nội dung, cắt ngắn hay từ chối.
- Nếu ghi thì ghi theo vị trí hiện tại hay luôn ở cuối.
- Quyền truy cập mặc định khi tạo mới.
- Các thuộc tính đặc biệt như nonblocking, direct I/O hoặc no-follow nếu nền tảng hỗ trợ.

~~~mermaid
flowchart TD
    A["Application: open(path, options)"] --> B["Runtime / library"]
    B --> C["OS open operation"]
    C --> D{"Path và options hợp lệ?"}
    D -->|"Không"| E["Error"]
    D -->|"Có"| F["Handle / file descriptor"]
    F --> G["Read / write / seek / sync"]
    G --> H["Close"]
~~~

Handle không nhất thiết chứa toàn bộ dữ liệu tệp. Nó thường tham chiếu tới trạng thái quản lý của kernel, filesystem và thiết bị lưu trữ. Nhiều handle có thể cùng tham chiếu một file object hoặc cùng file identity nhưng có offset và quyền truy cập khác nhau.

## 3. Phân biệt create, open existing và exclusive create

### 3.1. Open file hiện có

Chế độ mở thông thường có thể yêu cầu tệp đã tồn tại. Nếu đường dẫn không tồn tại, open thất bại. Cách này phù hợp khi chương trình mong đợi một file cấu hình hoặc dữ liệu đã được tạo từ trước.

### 3.2. Create if missing

Chế độ create cho phép tạo tệp nếu chưa tồn tại. Nếu tệp đã tồn tại, hành vi phụ thuộc các flag kết hợp: có thể giữ nguyên nội dung, truncate hoặc báo lỗi.

### 3.3. Exclusive create

**Exclusive create** yêu cầu tạo mới chỉ khi tên chưa tồn tại. Nếu tệp đã tồn tại, thao tác thất bại thay vì mở nhầm hoặc ghi đè.

Exclusive create hữu ích cho:

- Tạo file tạm với tên duy nhất.
- Tạo lock file theo một protocol.
- Ghi output mới mà không muốn vô tình ghi đè file trước.
- Tạo marker hoặc checkpoint cần xác nhận chưa có bản cũ.

Trên hệ thống hỗ trợ, nên dùng một thao tác open có cờ create + exclusive thay vì kiểm tra “file chưa tồn tại” rồi mới tạo bằng hai thao tác riêng. Cách kiểm tra trước rồi tạo sau có race: tiến trình khác có thể tạo file trong khoảng giữa hai bước.

## 4. Các chế độ ghi thường gặp

Tên mode khác nhau giữa API, nhưng có thể quy về một số semantics:

| Chế độ khái quát | Tệp chưa tồn tại | Tệp đã tồn tại | Vị trí ghi ban đầu |
|---|---|---|---|
| **Read existing** | Thất bại | Mở để đọc | Theo offset ban đầu của handle |
| **Write/create, preserve** | Tạo mới | Giữ nội dung cũ | Thường bắt đầu ở đầu hoặc offset theo API |
| **Write/create, truncate** | Tạo mới | Cắt về 0 | Thường bắt đầu ở đầu |
| **Append/create** | Tạo mới | Giữ nội dung cũ | Cuối tệp cho mỗi thao tác ghi theo semantics append |
| **Exclusive create** | Tạo mới | Thất bại | File mới, ban đầu rỗng |
| **Read/write existing** | Thất bại nếu không có create | Mở đọc và ghi | Offset ban đầu theo API |

Đây là bảng semantics tổng quát, không phải tên mode portable. Một API có thể dùng `w`, `a`, `r+`, `O_CREAT`, `O_TRUNC`, `O_APPEND` hoặc enum/options khác. Cần kiểm tra tài liệu API để biết chính xác tổ hợp nào được phép và hành vi khi file đã tồn tại.

## 5. Truncate: cắt ngắn nội dung tệp

### 5.1. Truncate về 0

Khi mở tệp với chế độ truncate, nội dung hiện có có thể bị loại bỏ ngay khi open thành công. Kích thước tệp trở thành 0; lần ghi tiếp theo thường bắt đầu từ đầu tệp.

~~~text
Before:
offset 0                                      EOF
|----------------------------------------------|
|         old file content                     |
|----------------------------------------------|
size = 4096 bytes

Open with truncate:

After:
EOF
|
|  (empty file)
|
size = 0 bytes
~~~

Điểm quan trọng: truncate xảy ra tại open, không cần chờ tới lệnh write. Nếu chương trình mở nhầm file với truncate rồi mới phát hiện lỗi cấu hình, nội dung cũ đã có thể bị mất.

### 5.2. Truncate tới một kích thước cụ thể

Một số API cho phép thay đổi kích thước tệp tới giá trị `N`:

- Nếu `N` nhỏ hơn kích thước hiện tại, phần byte sau `N` bị loại bỏ.
- Nếu `N` bằng kích thước hiện tại, nội dung không đổi.
- Nếu `N` lớn hơn kích thước hiện tại, file có thể được mở rộng; phần mới thường đọc như vùng zero theo semantics filesystem, nhưng chi tiết allocation có thể là sparse/unallocated.

Truncate không nhất thiết ghi zero vật lý lên mọi block đã bị loại. Filesystem có thể chỉ cập nhật metadata và giải phóng extent tương ứng.

### 5.3. Truncate khác delete

Truncate giữ đối tượng file trong filesystem nhưng thay đổi kích thước/nội dung. Delete/unlink loại bỏ tên directory entry; dữ liệu có thể chỉ được thu hồi khi không còn handle hoặc hard link nào giữ file. Hai thao tác có vòng đời và ảnh hưởng khác nhau.

## 6. Hậu quả của truncate khi có handle khác đang mở

Một file có thể được nhiều process hoặc thread mở cùng lúc. Nếu một process truncate file, handle khác thường vẫn tham chiếu cùng file object nhưng quan sát nội dung theo trạng thái đã bị cắt ngắn.

Ví dụ:

1. Process A mở file để đọc.
2. Process B mở cùng file với truncate.
3. Kích thước file được đưa về 0.
4. Process A tiếp tục đọc.

Read tiếp theo của A có thể trả EOF nếu file vẫn rỗng, hoặc thấy dữ liệu mới nếu B ghi sau đó. Offset của A có thể vẫn ở vị trí cũ; hành vi cụ thể phụ thuộc filesystem/API và các lần ghi tiếp theo.

**Truncate không tạo một bản sao riêng cho mỗi handle.** Các handle thường cùng nhìn vào cùng file object trên filesystem. Nếu cần thay thế nội dung mà reader đang mở không thấy trạng thái ghi dở, có thể dùng chiến lược ghi file mới rồi atomic rename, với các yêu cầu durability phù hợp.

## 7. File offset: vị trí đọc/ghi hiện tại

### 7.1. Offset thay đổi sau read/write

Một handle dạng stream thường duy trì file offset. Khi đọc hoặc ghi, offset có thể tiến theo số byte thực sự đã xử lý.

~~~text
File:
| A | B | C | D | E | F | G | H |

Initial offset = 0
read 3 bytes → "ABC"
New offset = 3

write 2 bytes "XY"
File becomes:
| A | B | C | X | Y | F | G | H |
New offset = 5
~~~

Ví dụ giả định này minh họa ghi đè tại offset hiện tại. Nếu handle được mở với append semantics, vị trí ghi sẽ được xử lý theo quy tắc append thay vì đơn giản dùng offset 5.

### 7.2. Seek thay đổi offset

`seek` thay đổi vị trí hiện tại mà thao tác đọc/ghi tiếp theo sử dụng. Có thể seek từ đầu file, vị trí hiện tại hoặc cuối file tùy API:

~~~text
seek(0, BEGIN)   → đầu file
seek(10, BEGIN)  → offset 10
seek(-4, END)    → 4 bytes trước EOF (nếu API hỗ trợ)
~~~

Seek không thay đổi nội dung file. Nó chỉ thay đổi vị trí truy cập của handle/open file description theo semantics của API.

### 7.3. Nhiều handle có offset riêng hay dùng chung?

Hai lần open độc lập cùng một path thường tạo trạng thái offset độc lập. Tuy nhiên, các descriptor được nhân bản hoặc kế thừa có thể cùng tham chiếu một open file description và chia sẻ offset/status flags. Vì vậy không thể suy luận chỉ từ việc hai biến descriptor có giá trị khác nhau.

Khi nhiều thread dùng chung một handle, các thao tác read/write/seek có thể ảnh hưởng offset của nhau. Nếu cần thao tác theo vị trí độc lập, có thể dùng API positional I/O như `pread`/`pwrite` trên nền tảng hỗ trợ, hoặc dùng handle riêng và đồng bộ rõ ràng.

## 8. Append: luôn ghi ở cuối tệp

### 8.1. Append semantics

Ở chế độ append, mỗi thao tác ghi được yêu cầu bắt đầu tại cuối tệp theo semantics của API. Điều này khác với việc chương trình tự seek tới EOF một lần khi mở rồi ghi theo offset cố định.

~~~text
File before:
| old content |
EOF

append("new record")

File after:
| old content | new record |
                         EOF
~~~

Nếu file được process khác mở rộng sau khi handle hiện tại mở, append mode vẫn nhằm đặt dữ liệu mới ở EOF tại thời điểm ghi, theo bảo đảm của hệ thống.

### 8.2. Append khác seek-to-end một lần

Mẫu không an toàn khi nhiều writer:

~~~text
seek(EOF)
write(record)
~~~

Giữa `seek(EOF)` và `write`, một process khác có thể ghi thêm dữ liệu. Writer đầu tiên vẫn có thể ghi tại offset cũ, ghi đè hoặc chồng lấn nội dung mới tùy trạng thái file.

Append flag ở tầng OS thường yêu cầu việc xác định EOF và ghi được phối hợp trong một thao tác write của kernel trên filesystem hỗ trợ semantics đó. Đây là lý do append mode phù hợp hơn cho nhiều writer so với tự seek rồi write.

## 9. Append có bảo đảm atomicity tới đâu?

### 9.1. Một write append không đồng nghĩa cả record luôn nguyên vẹn

Trên nhiều hệ Unix-like với file thông thường, `O_APPEND` bảo đảm việc định vị tới EOF và thao tác write được thực hiện nguyên tử tương ứng với từng system call. Nhưng cần lưu ý:

- Một write có thể ghi ít byte hơn yêu cầu hoặc trả lỗi.
- Một record lớn có thể được chia thành nhiều system call bởi thư viện/buffer.
- Hai writer có thể xen kẽ dữ liệu nếu mỗi record được gửi qua nhiều lần write.
- Filesystem mạng hoặc môi trường đặc biệt có thể có semantics khác.

Vì vậy, nếu một record được gửi bằng một lần write duy nhất và API/filesystem cung cấp atomic append phù hợp, nguy cơ xen kẽ giữa các writer có thể giảm. Nhưng không nên mặc định mọi `write` của high-level stream tương ứng một system call hay mọi kích thước record đều được bảo đảm nguyên vẹn.

### 9.2. Partial write

Một write có thể chỉ ghi một phần dữ liệu. Caller phải xử lý số byte thực tế đã ghi và tiếp tục phần còn lại theo contract. Khi nhiều writer cùng append, nếu một record bị chia thành nhiều lần write thì record khác có thể được ghi xen giữa các phần.

### 9.3. Framing giúp nhận diện record

Để phục hồi hoặc đọc log có nhiều writer, có thể dùng:

- Record có length prefix.
- Delimiter có escaping phù hợp.
- Sequence number hoặc writer ID.
- Checksum để phát hiện record dở/hỏng.
- Một writer chuyên trách nhận message từ nhiều producer.
- File lock hoặc protocol serialize record nếu cần tính nguyên vẹn mạnh hơn.

Append chỉ xác định nơi ghi; nó không tự định nghĩa format record hoặc transaction boundary.

## 10. Append và file offset

Một số API append vẫn có file offset hiển thị hoặc cho phép seek, nhưng khi ghi, hệ thống bỏ qua offset hiện tại và chọn EOF theo append semantics. Sau write, offset có thể được cập nhật theo vị trí ghi thực tế.

Không nên dựa vào việc seek trong append handle để ghi đè một vùng giữa file. Nếu cần sửa nội dung tại offset cụ thể, hãy mở theo chế độ positional/read-write phù hợp, không dùng append mode.

Ví dụ:

~~~text
open(file, append = true)
seek(0, BEGIN)
write("X")
~~~

Trên API append thực sự, `"X"` vẫn được ghi ở cuối file; seek về đầu không biến handle thành chế độ overwrite.

## 11. Kết hợp các open flags

Trên nhiều API cấp thấp, open behavior được tạo bằng cách kết hợp flags. Một số tên thường gặp trên Unix-like:

| Flag | Ý nghĩa khái quát |
|---|---|
| `O_RDONLY` | Mở chỉ đọc |
| `O_WRONLY` | Mở chỉ ghi |
| `O_RDWR` | Mở đọc và ghi |
| `O_CREAT` | Tạo nếu chưa tồn tại |
| `O_EXCL` | Kết hợp với create để thất bại nếu file đã tồn tại |
| `O_TRUNC` | Cắt tệp về 0 khi mở theo điều kiện flag |
| `O_APPEND` | Ghi ở EOF theo mỗi write |
| `O_CLOEXEC` | Đóng descriptor khi exec process khác theo semantics nền tảng |
| `O_NOFOLLOW` | Không đi theo symbolic link cuối path trên hệ thống hỗ trợ |

Đây là các flag của họ API Unix-like, không phải tên portable cho mọi OS. Cần kiểm tra tổ hợp hợp lệ, quyền truy cập và semantics cụ thể.

### 11.1. Tránh tổ hợp gây mất dữ liệu

Tổ hợp write + create + truncate thường được dùng khi muốn tạo file output mới hoặc thay nội dung hoàn toàn. Nếu mục tiêu là giữ nội dung cũ và ghi nối tiếp, không được thêm truncate. Nếu mục tiêu là chỉ tạo mới, cần exclusive create thay vì mở file cũ rồi truncate.

### 11.2. Quyền truy cập khi tạo file

Một số API nhận mode/permission khi tạo file. Quyền cuối cùng có thể bị điều chỉnh bởi umask, ACL, directory policy hoặc security descriptor. Mode tạo file không nhất thiết là quyền cuối cùng quan sát được.

## 12. Text mode và binary mode

Một số runtime phân biệt text mode và binary mode:

- Text mode có thể chuyển đổi newline, encoding hoặc xử lý ký tự đặc biệt theo nền tảng.
- Binary mode chuyển byte theo cách không áp dụng các chuyển đổi văn bản của runtime.

Điều này ảnh hưởng tới offset và kích thước. Nếu runtime thực hiện newline translation, số ký tự chương trình ghi có thể khác số byte trên đĩa. Vì vậy không nên dùng offset theo số ký tự để suy ra byte offset trong file text khi API không bảo đảm ánh xạ một-một.

Với file cấu trúc nhị phân, database page, image, archive hoặc protocol payload, thường cần binary mode và thao tác theo byte. Với text file, cần hiểu encoding, newline convention và cách runtime tính vị trí.

## 13. Buffering làm thay đổi cách quan sát append và truncate

### 13.1. Append stream có thể buffer nhiều record

Một high-level writer có thể gom nhiều record rồi flush thành một hoặc vài lần write. Do đó, atomicity của từng record không tự động được bảo đảm chỉ vì underlying descriptor có append flag.

Nếu nhiều thread dùng chung buffered writer, bản thân writer có thể cần synchronization để tránh trộn dữ liệu trong buffer. Nếu nhiều process có writer riêng, append flag của kernel chỉ áp dụng ở ranh giới system call.

### 13.2. Truncate khi buffer ghi cũ vẫn tồn tại

Nếu một process có writer buffer dữ liệu cho file, process khác truncate file, writer đầu tiên vẫn có thể flush phần byte đã buffer sau đó. File có thể được mở rộng lại từ offset cũ hoặc có vùng trống ở giữa, tùy offset và semantics filesystem.

Vì vậy truncate một file đang được process khác ghi là thao tác phối hợp nguy hiểm. Cần khóa/protocol ownership hoặc ghi sang file mới rồi thay thế theo cách an toàn.

### 13.3. Flush trước khi close

Nếu dữ liệu đang ở user-space buffer, close có thể flush theo API nhưng không phải mọi handle đều có buffering hoặc tự flush. Khi cần phát hiện lỗi, gọi flush tường minh và kiểm tra kết quả trước close; sau đó vẫn kiểm tra close nếu API có thể báo lỗi trễ.

## 14. Nhiều writer và phối hợp truy cập

Append mode có thể giúp nhiều writer không ghi đè lên cùng offset như kiểu seek rồi write. Nhưng nó không thay thế mọi synchronization:

- Nhiều lần write của cùng một record có thể xen kẽ.
- Writer có thể ghi record không hoàn chỉnh rồi crash.
- Hai writer có thể tạo record theo thứ tự khác với thứ tự nghiệp vụ.
- Một writer có thể truncate trong khi writer khác append.
- Buffer của runtime có thể gom hoặc chia write.

Nếu cần thứ tự nghiệp vụ hoặc record nguyên vẹn, có thể:

- Dùng một log writer duy nhất; các producer gửi message qua queue.
- Dùng file lock theo semantics OS và giữ lock quanh toàn bộ record.
- Dùng record framing, sequence number và checksum.
- Dùng database hoặc append-only log engine có transaction/commit semantics.
- Tạo file riêng theo worker rồi hợp nhất ở bước sau.

File lock advisory thường chỉ có hiệu lực với process tuân thủ cùng protocol. Nó không tự ngăn mọi chương trình khác ghi nếu chúng bỏ qua lock.

## 15. Thay thế nội dung an toàn: temp file và rename

Khi cập nhật file cấu hình hoặc metadata quan trọng, mở file hiện tại với truncate rồi ghi từng phần có thể làm reader nhìn thấy file rỗng hoặc ghi dở nếu process crash.

Một pattern thường dùng:

1. Tạo file tạm trong cùng filesystem/directory phù hợp.
2. Ghi toàn bộ nội dung mới.
3. Flush buffer user-space.
4. Sync file tạm nếu cần durability.
5. Close file tạm và kiểm tra lỗi.
6. Rename file tạm sang tên chính thức theo semantics atomic replace của filesystem.
7. Sync directory nếu cần bảo đảm directory entry sau crash.

~~~mermaid
flowchart TD
    A["File hiện tại: config"] --> B["Reader tiếp tục đọc bản cũ"]
    C["Tạo config.tmp"] --> D["Ghi đầy đủ nội dung mới"]
    D --> E["Flush / sync theo yêu cầu"]
    E --> F["Atomic rename/replace"]
    F --> G["Tên config trỏ tới bản mới"]
~~~

Atomic rename có thể giúp reader thấy bản cũ hoặc bản mới thay vì trạng thái ghi dở, nếu filesystem và API cung cấp semantics phù hợp. Nó không tự bảo đảm nội dung hoặc directory metadata đã durable; cần sync theo yêu cầu failure model.

## 16. Các lưu ý an toàn khi mở tệp

### 16.1. Race giữa kiểm tra và open

Mẫu sau có race:

~~~text
if file_does_not_exist(path):
    create(path)
~~~

Một process khác có thể tạo hoặc thay đổi path giữa hai thao tác. Khi cần exclusive create, dùng flag/API thực hiện kiểm tra và tạo trong cùng thao tác nguyên tử theo hệ thống.

### 16.2. Symbolic link và path substitution

Nếu chương trình mở đường dẫn do người dùng hoặc tiến trình khác kiểm soát, thành phần cuối path có thể là symbolic link trỏ tới file khác. Nếu dùng truncate hoặc ghi, chương trình có thể làm hỏng file ngoài ý muốn.

Tùy nền tảng, có thể dùng no-follow flag, mở directory handle rồi resolve path tương đối trong directory đó, kiểm tra file identity sau open hoặc dùng sandbox/permission phù hợp. Chỉ kiểm tra chuỗi path trước khi open không đủ chống mọi race.

### 16.3. Quyền và ownership

Open có thể thất bại do permission, ACL, sharing mode hoặc file đang bị khóa theo policy hệ điều hành. Không nên tự đổi quyền rộng hơn chỉ để làm open thành công. Cần xác định tài khoản chạy process, quyền tối thiểu và owner của file.

### 16.4. Truncate là thao tác phá hủy nội dung

Các API truncate cần được xem như thao tác thay đổi dữ liệu có rủi ro cao. Với file quan trọng, nên:

- Xác minh path và file identity.
- Xác minh mục đích thay thế nội dung.
- Dùng temp file + replace khi phù hợp.
- Có backup/versioning hoặc recovery plan.
- Kiểm tra lỗi trước khi báo thành công.

## 17. Ví dụ chọn mode theo mục tiêu

| Mục tiêu | Hành vi phù hợp | Điều cần tránh |
|---|---|---|
| Đọc file cấu hình có sẵn | Open existing, read-only | Tạo mới hoặc truncate ngoài ý muốn |
| Tạo output mới và không ghi đè | Exclusive create | Check tồn tại rồi create bằng hai bước |
| Ghi lại toàn bộ báo cáo | Create/truncate có chủ đích, ghi đủ rồi kiểm tra lỗi | Dùng append làm file cũ còn sót |
| Ghi log nối tiếp | Append, record framing, xử lý partial write | Seek EOF một lần rồi ghi khi có nhiều writer |
| Cập nhật file cấu hình quan trọng | Temp file + sync/rename theo yêu cầu | Truncate file chính rồi ghi từng phần |
| Sửa vài byte tại offset xác định | Read/write hoặc positional I/O | Append mode |
| Tạo file tạm duy nhất | Exclusive create, quyền tối thiểu | Tên cố định có thể trùng |
| Nhiều process ghi log | Một writer chuyên trách hoặc append protocol có record boundary | Giả định mọi high-level write nguyên vẹn |

### 17.1. Ví dụ ghi log

~~~text
open(log_path, write = true, create = true, append = true)

for each event:
    record = encode_with_length_and_checksum(event)
    write_all(log, record)

flush(log)
close(log)
~~~

Đây là giả mã. Nếu log cần chống mất dữ liệu khi mất điện, flush stream và close chưa đủ; cần sync file theo yêu cầu. Nếu nhiều process cùng ghi, cần kiểm tra atomicity của từng system call, record size và protocol framing.

### 17.2. Ví dụ ghi báo cáo thay thế hoàn toàn

~~~text
temp = create_exclusive(temp_path)
write_all(temp, complete_report)
flush(temp)
sync_if_required(temp)
close_and_check(temp)
atomic_replace(temp_path, report_path)
sync_parent_directory_if_required()
~~~

Pattern này giúp tránh để tên file chính trỏ tới nội dung mới ghi dở. Tính atomic và durability cuối cùng phụ thuộc filesystem/API.

## 18. Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân | Hậu quả/cách xử lý |
|---|---|---|
| **Accidental truncation** | Dùng write mode có truncate trên file đang có dữ liệu | Mất nội dung cũ ngay khi open; kiểm tra mode và dùng temp replace |
| **Overwrite instead of append** | Mở file ở offset đầu hoặc thiếu append flag | Ghi đè nội dung; chọn append semantics |
| **Append race** | Seek EOF rồi write bằng thao tác rời | Writer khác có thể chen vào; dùng append flag/API |
| **Interleaved records** | Một record được chia thành nhiều write hoặc buffer không đồng bộ | Record bị trộn; dùng writer đơn, lock hoặc framing |
| **Partial write ignored** | Giả định write luôn gửi hết byte | Thiếu dữ liệu; lặp theo số byte thực tế |
| **Stale file offset** | Nhiều thread dùng chung handle và seek/write | Ghi sai vị trí; đồng bộ hoặc positional I/O |
| **Truncate while open** | Process khác cắt file khi writer/reader đang hoạt động | Reader thấy EOF hoặc writer tạo vùng trống; dùng protocol phối hợp |
| **Lost update** | Nhiều process cùng đọc-sửa-ghi file | Thay đổi của process này ghi đè process kia; lock hoặc atomic replace |
| **Path race** | Check path trước open | Mở nhầm file hoặc symbolic link; dùng atomic open flags và handle-relative APIs |
| **Close too early** | Đóng underlying stream khi wrapper còn buffer | Flush thất bại hoặc mất dữ liệu; đóng theo thứ tự ownership |

## 19. Đo lường và kiểm tra hành vi open mode

Khi điều tra lỗi file I/O, có thể quan sát:

- Kích thước file trước và sau open.
- File offset trước và sau read/write/seek.
- Số byte write trả về.
- Thời điểm flush và close.
- Số writer/process cùng mở file.
- Các flag/mode thực tế được truyền tới OS.
- File identity, inode/file ID và path resolution nếu có thể.
- Lỗi permission, sharing violation, disk full hoặc filesystem error.

### 19.1. Kiểm thử ma trận open mode

Với mỗi mode, thử:

1. Tệp chưa tồn tại.
2. Tệp đã tồn tại và có nội dung.
3. Tệp rỗng.
4. Tệp được mở đồng thời bởi reader khác.
5. Tệp được mở đồng thời bởi writer khác.
6. Write chỉ hoàn tất một phần hoặc báo lỗi.
7. Process crash giữa ghi.
8. Path là symbolic link hoặc bị thay đổi đồng thời, nếu threat model có liên quan.

Không nên chỉ test trên file rỗng; nhiều lỗi truncate/append chỉ lộ ra khi file đã có dữ liệu.

### 19.2. Kiểm tra trên filesystem thực tế

Semantics của local filesystem, network filesystem, virtual filesystem, object-store adapter và cloud SDK có thể khác nhau. Một API có tên append có thể được triển khai bằng upload part, rewrite object hoặc commit cuối cùng; không nên giả định semantics POSIX nếu backend không cung cấp.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Open file chỉ tạo handle, không đổi dữ liệu.” | Open với truncate có thể cắt file ngay khi mở. |
| “Create luôn ghi đè file cũ.” | Create có thể chỉ tạo khi thiếu; hành vi file cũ tùy flags. |
| “Append giống seek EOF rồi ghi.” | Append yêu cầu xác định EOF tại từng thao tác ghi theo semantics API; seek một lần có race. |
| “Append bảo đảm mọi record nguyên vẹn.” | Atomicity phụ thuộc ranh giới write, partial write, buffering và filesystem. |
| “Truncate giống delete.” | Truncate giữ file object và đổi kích thước; delete/unlink loại bỏ tên. |
| “Truncate một handle chỉ ảnh hưởng handle đó.” | Các handle khác cùng file thường thấy kích thước/nội dung đã thay đổi. |
| “Seek trong append mode cho phép ghi đầu file.” | Append semantics vẫn đặt write ở EOF. |
| “Mỗi descriptor có offset riêng.” | Descriptor được duplicate/kế thừa có thể chia sẻ open file description và offset. |
| “Một lần write luôn ghi đủ.” | Có thể partial write; phải xử lý số byte thực tế. |
| “Append flag thay thế lock cho mọi mục đích.” | Nó không bảo đảm record nhiều lần write, thứ tự nghiệp vụ hoặc transaction. |
| “Atomic rename đồng nghĩa durable update.” | Atomic visibility và durability metadata là hai bảo đảm khác nhau. |
| “Kiểm tra file tồn tại rồi tạo là an toàn.” | Có race giữa check và create; dùng exclusive create. |
| “Mọi filesystem có semantics append giống local disk.” | Network/virtual/object storage có contract riêng. |

## 21. Cách tư duy về open, append và truncate

~~~text
             OPEN(path, mode)
                    |
       +------------+-------------+
       |            |             |
    CREATE        PRESERVE      TRUNCATE
       |            |             |
       +------------+-------------+
                    |
             READ / WRITE MODE
                    |
             WRITE POSITION
               /        \
          CURRENT       APPEND
          OFFSET          |
               \         /
                WRITE DATA
                    |
           FLUSH / SYNC / CLOSE
~~~

Open mode quyết định tệp có được tạo, giữ nguyên hay cắt ngắn; file offset quyết định vị trí truy cập thông thường; append yêu cầu ghi ở cuối tệp theo semantics của API; truncate thay đổi kích thước và có thể phá hủy nội dung ngay lúc mở. Nhiều writer, buffer và handle dùng chung khiến việc chọn mode cần gắn với một protocol truy cập rõ ràng.

Khi mở tệp, hãy xác định **file có thể đã tồn tại hay không, nội dung cũ có cần giữ không, có cần exclusive create không, mỗi write phải ở EOF hay offset cụ thể, nhiều writer có thể cùng hoạt động không, record có cần nguyên vẹn không và cập nhật có cần atomic/durable không**. Chọn đúng open mode và protocol phối hợp giúp tránh mất dữ liệu, ghi đè ngoài ý muốn, record bị xen kẽ và lỗi truy cập đồng thời trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
