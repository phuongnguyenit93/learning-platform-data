# Dữ liệu tạm thời, dữ liệu bền vững và vòng đời vượt khỏi tiến trình

> **Chương:** Dữ liệu bền vững  
> **Định hướng:** Phân biệt dữ liệu chỉ tồn tại trong lúc chương trình chạy với dữ liệu phải còn được bảo toàn, tìm lại và sử dụng đúng sau khi tiến trình kết thúc, máy khởi động lại hoặc dịch vụ được triển khai phiên bản mới. Bài học kết nối bộ nhớ, hệ điều hành, tệp, cơ sở dữ liệu, mạng và tính đúng của chương trình.

Một ứng dụng quản lý thư viện có biến `borrowed_books = []`. Khi người dùng mượn sách, chương trình thêm phiếu vào danh sách. Mọi thứ hoạt động cho tới khi server khởi động lại: danh sách lại rỗng. Nếu ứng dụng nói với người dùng rằng đã ghi nhận phiếu mượn nhưng chỉ cất phiếu trong bộ nhớ của tiến trình, nó chưa thực hiện đúng lời hứa nghiệp vụ.

Vấn đề không đơn thuần là “dùng RAM hay ổ đĩa”. Một chương trình có thể gọi `write()` nhưng dữ liệu mới chỉ ở bộ đệm của hệ điều hành; một cơ sở dữ liệu có thể đã xác nhận transaction nhưng bản sao dự phòng chưa kịp cập nhật; một file có thể vẫn nằm trên đĩa nhưng không còn ai biết đường dẫn hoặc định dạng để đọc; một backup có thể tồn tại nhưng chưa từng được thử phục hồi.

**Dữ liệu bền vững (*persistent data*)** là dữ liệu được hệ thống **duy trì qua những ranh giới vòng đời đã định**, chẳng hạn kết thúc tiến trình hoặc khởi động lại dịch vụ, dựa trên một hợp đồng lưu trữ, hoàn tất ghi, khôi phục và bảo vệ phù hợp. Không có cơ chế lưu trữ nào tự động bảo đảm dữ liệu tồn tại mãi mãi trong mọi sự cố.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu tạm thời**, **trạng thái của tiến trình** và **dữ liệu cần bền vững** theo yêu cầu nghiệp vụ.
2. Giải thích khác biệt giữa **scope của biến**, **reachability của object**, **thời gian sống của tiến trình** và **thời gian lưu giữ bản ghi**.
3. Theo dõi dữ liệu qua các tầng **bộ nhớ ứng dụng → bộ đệm runtime/OS → hệ thống tệp/DB → thiết bị lưu trữ**.
4. Phân biệt **ghi vào file**, **flush bộ đệm** và các bước yêu cầu đồng bộ dữ liệu xuống lớp lưu trữ theo hợp đồng.
5. Hiểu rằng **đóng file**, **đổi tên file nguyên tử** và **commit transaction** có những bảo đảm khác nhau.
6. Nhận diện rủi ro khi tiến trình crash, máy mất điện, ổ đĩa hỏng, dữ liệu bị sửa sai hoặc mất kết nối DB.
7. Chọn giữa **biến trong bộ nhớ, cache, file, SQLite, hệ quản trị DB, object storage hoặc hệ thống phân tán** theo nhu cầu.
8. Giải thích **transaction, atomicity, consistency, isolation, durability**, log, checkpoint và khôi phục ở mức nhập môn.
9. Phân biệt **dữ liệu bền vững** với **dữ liệu luôn sẵn sàng** và **dữ liệu đã có backup có thể phục hồi**.
10. Thiết kế định danh, schema, versioning, quyền truy cập và vòng đời lưu giữ dữ liệu vượt khỏi một lần chạy chương trình.
11. Phân tích container, volume, file tạm, crash recovery, backup và tình huống mất kết nối khi đang commit.
12. Viết các ví dụ Python đơn giản, kiểm thử việc restart/crash theo hợp đồng và xác định những giới hạn còn phải xử lý trong môi trường thật.

## 2. Ba loại vòng đời: biến, tiến trình và dữ liệu nghiệp vụ

Xét:

```python
def borrow_book(book_id: str) -> dict[str, str]:
    receipt = {"book_id": book_id, "status": "BORROWED"}
    return receipt


borrowed = borrow_book("BK-127")
assert borrowed["status"] == "BORROWED"
```

Ở đây có ít nhất ba câu hỏi:

- Tên local `receipt` tồn tại trong **phạm vi hàm** bao lâu?
- Đối tượng dict còn được tham chiếu và tồn tại trong **bộ nhớ tiến trình** bao lâu?
- Phiếu mượn với ID `BK-127` phải còn được **hệ thống ghi nhận** đến lúc nào?

Đây không phải ba câu trả lời giống nhau. Sau khi hàm trả về, tên `receipt` hết phạm vi nhưng dict vẫn được biến `borrowed` tham chiếu. Khi tiến trình Python kết thúc, trạng thái bộ nhớ do tiến trình sở hữu thông thường không còn được dùng lại trực tiếp bằng lần chạy kế tiếp. Tuy vậy nghiệp vụ có thể yêu cầu phiếu mượn còn tồn tại nhiều tháng.

### 2.1. Bốn mốc thời gian khác nhau

```text
Phạm vi tên local:
     |--- lời gọi hàm ---|

Thời gian sống object trong tiến trình:
     |--------- còn reachable ---------|

Thời gian chạy tiến trình:
|------------------ tiến trình A ------------------| kết thúc

Thời gian lưu phiếu mượn:
|-------- tạo --------|---- tiến trình B ----|----- lưu trữ / tra cứu ----->
```

Một thiết kế **persistent** phải có cách chuyển và duy trì thông tin qua **ranh giới tiến trình A → tiến trình B**; không thể chỉ giữ pointer hoặc biến global trong A.

### 2.2. Dữ liệu tạm thời không phải dữ liệu “không quan trọng”

*Temporary/transient/ephemeral data* có thể gồm:

- Biến trung gian tính toán.
- Buffer nhận một HTTP request.
- Kết quả sắp xếp chưa được xác nhận.
- Cache có thể tái tạo từ nguồn đáng tin.
- Phiên xử lý tạm của một lần chạy.

Một buffer có thể chứa token hoặc dữ liệu nhạy cảm dù chỉ tồn tại trong chốc lát. **Tạm thời không đồng nghĩa không cần bảo vệ an ninh hoặc xử lý đúng**.

### 2.3. Không phải thứ gì “lưu xuống đĩa” đều cần giữ mãi

File tạm có thể được lưu trên thiết bị vật lý nhưng được chính sách dọn định kỳ xóa đi; bộ nhớ có thể được ánh xạ tới file; cache có thể được lưu trên SSD nhưng được phép xóa và tạo lại.

Hãy phân biệt:

- **Phương tiện:** RAM, SSD, HDD, bộ nhớ flash, dịch vụ object storage...
- **Hợp đồng tồn tại:** phải giữ qua restart? qua crash? qua mất điện? trong bao lâu?
- **Quyền sở hữu và điểm xóa:** ai quyết định khi nào dữ liệu không còn cần thiết?

## 3. Dữ liệu tạm thời và dữ liệu bền vững: bảng đối chiếu

| Thuộc tính | Trạng thái tạm thời trong tiến trình | Dữ liệu bền vững theo hợp đồng |
| --- | --- | --- |
| Ví dụ | Biến local, object trong heap, buffer tạm. | File báo cáo, bản ghi DB, object lưu trữ. |
| Mục tiêu | Hỗ trợ công việc hiện tại. | Tái sử dụng sau ranh giới vòng đời đã định. |
| Tìm lại sau restart | Không tự có. | Cần định danh, đường dẫn/khóa/truy vấn. |
| Chủ thể quản lý | Runtime/process. | Ứng dụng, filesystem, DB hoặc dịch vụ lưu trữ. |
| Khi process chết | Trạng thái riêng trong RAM thường mất khỏi khả năng dùng lại trực tiếp. | Dữ liệu đã được lưu theo hợp đồng có thể được mở lại. |
| Khi máy mất điện | Bộ nhớ dễ bay hơi mất trạng thái. | Phụ thuộc giao thức đồng bộ và phần cứng/lớp lưu trữ. |
| Khi code đổi phiên bản | Biến cũ không tự được chuyển. | Có thể cần migration/schema compatibility. |
| Khi xóa theo nghiệp vụ | Thường hết tham chiếu/công việc. | Có retention policy, quy tắc delete và backup. |
| Rủi ro chính | Mất trạng thái khi dừng, race, cạn RAM. | Dữ liệu thiếu/rách, ghi nửa chừng, mất backup, lỗi schema, truy cập trái quyền. |

Một hệ thống tốt thường cần **cả hai**: giữ trạng thái tạm để tính toán nhanh, đồng thời duy trì nguồn dữ liệu bền vững cho những thông tin cần tồn tại lâu.

### 3.1. Cache không phải mặc nhiên là nguồn sự thật

Giả sử một cache chứa tên và tồn kho sách đã đọc từ DB. Khi cache bị xóa hoặc process restart, hệ thống có thể đọc lại DB để tái tạo cache.

Trong thiết kế ấy:

\[
\text{DB là nguồn sự thật} \quad \text{và} \quad \text{cache là bản sao có thể tái tạo}.
\]

Nhưng nếu ứng dụng nhận phiếu mượn mới và **chỉ** cập nhật cache, dữ liệu chưa đi vào nguồn có thẩm quyền thì không thể nói phiếu mượn đã được ghi bền vững theo hợp đồng.

### 3.2. “Bền vững” là thuộc tính của một lời hứa cụ thể

Ví dụ:

> Sau khi API trả “đã mượn thành công”, một lần khởi động lại dịch vụ không được làm mất phiếu mượn đã xác nhận.

Đây là **yêu cầu có thể kiểm thử**. Nó khác lời hứa rộng không thực tế như “không điều gì có thể làm dữ liệu biến mất”.

Một yêu cầu mạnh hơn có thể nói rõ số bản sao, địa điểm lưu trữ, cách ứng phó mất điện và mục tiêu khôi phục sau thảm họa. Hệ thống phải chọn cơ chế đáp ứng **mức độ đảm bảo đã cam kết**.

## 4. RAM, heap, stack và ranh giới tiến trình

Một chương trình sử dụng nhiều loại bộ nhớ trong không gian địa chỉ ảo của tiến trình:

- **Stack:** thường giữ frame gọi hàm và dữ liệu theo quy ước thực thi; chi tiết do runtime/ABI quyết định.
- **Heap:** thường chứa những object hoặc vùng cấp phát động.
- **Vùng ánh xạ khác:** mã chương trình, thư viện, vùng dữ liệu global, memory mapping và vùng chia sẻ theo OS.

Các vùng trên phục vụ thực thi; **không phải cứ là biến global thì tự bền vững qua restart**.

### 4.1. Ví dụ biến global chỉ sống trong tiến trình

```python
BORROWED: list[str] = []


def borrow(book_id: str) -> None:
    BORROWED.append(book_id)


borrow("BK-127")
assert BORROWED == ["BK-127"]
```

Ở lần chạy Python mới, phần khởi tạo module có thể tạo một list `BORROWED` mới và rỗng. Không có cơ chế tự lấy list trong bộ nhớ của lần chạy trước.

### 4.2. Garbage collection không phải persistence

Garbage collector (nếu runtime có) quản lý **khả năng thu hồi bộ nhớ của object** trong phạm vi mà runtime quản lý. Nó không tự chuyển mọi object còn reachable thành bản ghi trên ổ lưu trữ.

Ngược lại, một file đã được lưu đúng hợp đồng vẫn có thể còn sau khi object Python chứa đường dẫn file đã được GC thu hồi.

### 4.3. Pointer không phải định danh dữ liệu bền vững

Một địa chỉ bộ nhớ như `0x...` có ý nghĩa trong không gian địa chỉ và vòng đời thực thi cụ thể. Khi tiến trình mới khởi động, không được giả định một pointer cũ vẫn trỏ tới đối tượng nghiệp vụ cũ.

Muốn tìm phiếu mượn sau restart, hãy sử dụng **khóa bền vững** như `loan_id` và một hệ lưu trữ có thể truy vấn theo khóa ấy.

### 4.4. Shared memory không tự bền vững

Hai process có thể chia sẻ vùng nhớ qua cơ chế OS, nhưng dữ liệu đó không mặc nhiên sống qua mọi restart hệ điều hành hoặc mất điện. Một số API ánh xạ bộ nhớ tới file hỗ trợ lưu lại dữ liệu; phải xem **vùng ánh xạ là private, shared hay file-backed** và các quy tắc flush/sync của API.

## 5. Một lần chạy chương trình chỉ là một giai đoạn của hệ thống

Ứng dụng web có thể khởi động, nhận request, xử lý và dừng nhiều lần:

```mermaid
flowchart LR
    A["Deploy A: process khởi động"] --> B["Nhận phiếu mượn"]
    B --> C["Ghi nguồn dữ liệu bền vững"]
    C --> D["Process A dừng"]
    D --> E["Deploy B: process mới"]
    E --> F["Đọc lại phiếu theo khóa"]
```

Nếu thông tin chỉ được cất trong `BORROWED` trên heap của process A, bước F không có cách độc lập để khôi phục. Nếu thông tin được ghi vào storage có vòng đời tách khỏi A, process B có cơ hội nạp và tiếp tục sử dụng nó.

### 5.1. Phân biệt ba loại “khởi động lại”

1. **Restart process:** process cũ kết thúc và process mới khởi chạy, OS/máy có thể không restart.
2. **Restart máy/VM:** hệ điều hành khởi động lại; bộ nhớ dễ bay hơi và trạng thái runtime thường được tái khởi tạo.
3. **Khôi phục sau hỏng thiết bị/khu vực:** một hoặc nhiều ổ/host/vùng hạ tầng có thể mất, cần bản sao/backup theo thiết kế.

Một file có thể sống qua (1) và (2) nhưng **không chịu được (3)** nếu chỉ tồn tại trên một ổ đĩa bị hỏng.

### 5.2. Viết xong chương trình và đóng file chưa phải một hợp đồng đầy đủ

Khi process kết thúc bình thường, runtime/OS có thể thực hiện một số bước dọn tài nguyên; nhưng **crash, kill cưỡng bức, mất điện và các loại thiết bị** có hành vi khác. Một thiết kế cần xác định rõ **điểm xác nhận ghi thành công** và **những sự cố nằm trong phạm vi bảo đảm**.

### 5.3. Dữ liệu đã tồn tại cần còn được hiểu và truy cập được

Process B phải biết:

- Dữ liệu được lưu ở đâu?
- Format/schema là gì?
- Phiên bản dữ liệu có còn tương thích không?
- Định danh để tìm bản ghi nào?
- Quyền nào cho phép mở/giải mã dữ liệu?
- Có bản ghi nào đang được ghi dở hoặc cần phục hồi?

**Tồn tại về mặt byte** là điều kiện cần nhưng chưa đủ cho **tính hữu dụng của dữ liệu sau restart**.

## 6. Từ object đến byte: serialization và encoding

Để lưu dữ liệu vượt khỏi tiến trình, ứng dụng thường chuyển cấu trúc dữ liệu thành **biểu diễn có thể ghi/đọc**: text, binary format hoặc các record theo schema.

```text
Object trong tiến trình
       |
       | encode / serialize
       v
Byte stream hoặc bản ghi có schema
       |
       | lưu bằng API file/DB/object store
       v
Dữ liệu trên storage
       |
       | đọc, decode / deserialize
       v
Object trong tiến trình mới
```

### 6.1. JSON là biểu diễn, không phải cơ chế bền vững

```python
import json


receipt = {"loan_id": "LN-001", "book_id": "BK-127", "status": "OPEN"}
payload = json.dumps(receipt, ensure_ascii=False)
restored = json.loads(payload)

assert restored == receipt
```

Đoạn này chỉ chuyển dict ↔ chuỗi JSON **trong bộ nhớ**. Chưa hề có một hành động lưu dữ liệu sau khi process kết thúc.

### 6.2. Serialization phải có schema và quy tắc dữ liệu

Ví dụ:

```json
{
  "schema_version": 1,
  "loan_id": "LN-001",
  "book_id": "BK-127",
  "borrower_id": "MB-009",
  "status": "OPEN"
}
```

Việc có `schema_version` giúp người đọc dữ liệu về sau nhận biết phiên bản cấu trúc. Hệ thống còn cần quy định:

- Trường nào bắt buộc, có thể `null` hay không?
- ID có duy nhất không?
- Timestamp dùng timezone và định dạng nào?
- Giá trị số có đơn vị gì?
- Bản ghi cũ thiếu trường mới được xử lý thế nào?

### 6.3. Binary format không tự tốt hơn JSON về mọi mặt

Định dạng binary có thể gọn hoặc nhanh hơn trong một số workload; JSON dễ đọc và thuận tiện giữa nhiều ngôn ngữ. **Độ bền dữ liệu** phụ thuộc storage và protocol ghi/khôi phục, không phải việc có dấu ngoặc nhọn hay không.

### 6.4. Không tùy tiện deserialize dữ liệu không tin cậy

Một số định dạng serialization có thể chứa thông tin khiến quá trình khôi phục **thực thi mã hoặc tạo object nguy hiểm** tùy runtime. Ví dụ Python `pickle` **không phù hợp cho dữ liệu từ nguồn không tin cậy**.

Đối với dữ liệu đi từ client hoặc hệ ngoài, nên chọn định dạng và quy trình parse có kiểm tra schema, quyền và giới hạn tài nguyên phù hợp.

## 7. File là một mô hình lưu dữ liệu vượt vòng đời tiến trình

Một cách đơn giản nhất là ghi nội dung ra một **tệp được lưu trong hệ thống tệp** và đọc lại bằng một tiến trình khác.

### 7.1. Ghi và đọc văn bản

```python
from pathlib import Path


def save_message(path: Path, message: str) -> None:
    with path.open("w", encoding="utf-8") as stream:
        stream.write(message)


def load_message(path: Path) -> str:
    with path.open("r", encoding="utf-8") as stream:
        return stream.read()
```

Hai hàm ở trên là **mẫu ứng dụng**, không được thực thi tự động khi đọc tài liệu. Nếu gọi `save_message` để ghi vào filesystem thích hợp, lần chạy chương trình sau có thể mở cùng đường dẫn bằng `load_message`.

**Điều kiện quan trọng:** tệp nằm trên storage còn tồn tại, đường dẫn có thể truy cập được, quyền phù hợp và nội dung không bị mất/hỏng do sự cố ngoài mức bảo đảm.

### 7.2. Chế độ mở file quyết định hành vi thay thế/ghép

Trong Python:

| Chế độ | Ý nghĩa cơ bản | Rủi ro cần biết |
| --- | --- | --- |
| `"r"` | Đọc file có sẵn. | File không tồn tại hoặc không có quyền. |
| `"w"` | Mở để ghi, thường cắt file hiện có về rỗng. | Có thể **mất nội dung cũ trước khi ghi xong nội dung mới**. |
| `"a"` | Ghi nối vào cuối file theo giao thức tương ứng. | Có thể có bản ghi thiếu hoặc xen kẽ nếu nhiều writer. |
| `"x"` | Tạo mới, thất bại nếu file đã tồn tại. | Hữu ích tránh ghi đè ngoài ý muốn, chưa giải quyết transaction nhiều file. |
| `"rb"/"wb"` | Đọc/ghi byte nhị phân. | Người lập trình tự quản lý encoding và định dạng byte. |

Một ứng dụng cần **thay toàn bộ file cấu hình mà vẫn giữ bản cũ nếu ghi thất bại** không nên ngây thơ mở `"w"` vào file đích rồi ghi lần lượt.

### 7.3. Tên đường dẫn cũng là một phần của hợp đồng lưu trữ

```text
data/loans.json
```

Nếu `data/` là **đường dẫn tương đối**, vị trí file phụ thuộc thư mục làm việc hiện hành. Khi chạy từ một service manager, container hoặc thư mục triển khai khác, file có thể được tạo ở nơi không mong muốn.

Trong hệ thống thực, cần cấu hình đường dẫn rõ ràng, quyền truy cập, dung lượng, nơi mount và chính sách backup. Không nên cho người dùng đưa đường dẫn tùy ý rồi nối trực tiếp vào vùng dữ liệu riêng của ứng dụng.

### 7.4. Đóng file là bước quản lý tài nguyên

`with` giúp đóng file theo giao thức khi rời khối bình thường hoặc do ngoại lệ theo các quy tắc tương ứng. Nhưng **đóng đúng lúc** và **bảo đảm dữ liệu sống qua mất điện** là hai yêu cầu khác nhau.

Chúng ta cần xem thêm các lớp buffer.

## 8. Một lệnh `write` có thể đi qua những bộ đệm nào?

Khi chương trình ghi dữ liệu, đường đi khái quát có thể là:

```mermaid
flowchart TB
    A["Object / chuỗi trong ứng dụng"] --> B["Buffer của runtime hoặc thư viện"]
    B --> C["System call ghi / kernel"]
    C --> D["Page cache hoặc buffer của OS"]
    D --> E["Filesystem / block layer"]
    E --> F["Controller / cache thiết bị"]
    F --> G["Phương tiện lưu trữ"]
```

Tùy cấu hình, thiết bị và API, có thể có những đường đi khác hoặc những tầng bị bỏ qua. Sơ đồ giúp nêu **ranh giới** chứ không cam kết mọi máy hoạt động đúng theo một trình tự đồng bộ cứng.

### 8.1. Buffer của runtime

Một lệnh `stream.write(...)` có thể ghi vào buffer của Python trước khi gửi tất cả bytes tới kernel. Hàm `flush()` trên stream cố đẩy dữ liệu từ **buffer của lớp stream** xuống tầng bên dưới theo hợp đồng API.

```python
def write_with_flush(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(content)
        stream.flush()
```

**`flush()` không phải lời hứa chung rằng bytes đã được ghi bền vững lên phương tiện vật lý**. Chúng có thể mới được kernel nhận hoặc đang nằm trong những bộ đệm khác.

### 8.2. OS page cache

Hệ điều hành thường dùng bộ nhớ để cache nội dung file, cải thiện tốc độ đọc/ghi. Một lệnh ghi thành công có thể có nghĩa kernel đã chấp nhận bytes theo API, chưa có nghĩa mỗi byte đã vượt qua mọi tầng cache cần thiết để chịu được mất điện.

Điều này không có nghĩa “OS nói dối”: API có **hợp đồng ngữ nghĩa cụ thể**. Chỉ là người lập trình phải yêu cầu mức bảo đảm mình thực sự cần, thay vì suy đoán từ tên `write`.

### 8.3. Đồng bộ xuống storage với `fsync`

Trong Python trên nền tảng hỗ trợ, có thể yêu cầu:

```python
import os


def write_and_request_sync(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(content)
        stream.flush()          # Đẩy buffer của Python xuống tầng dưới.
        os.fsync(stream.fileno())  # Yêu cầu OS đồng bộ theo API.
```

`os.fsync` yêu cầu đồng bộ các dữ liệu/metadata cần thiết theo hợp đồng của OS/filesystem. **Đây không phải bảo đảm tuyệt đối trước mọi lỗi phần cứng**: còn phụ thuộc controller, thiết bị có tuân thủ yêu cầu flush hay không, filesystem, nguồn điện và lỗi tiềm ẩn.

Đoạn mã cũng **không giải quyết ghi nguyên tử**: file đích có thể đã bị truncate bởi chế độ `"w"` trước khi nội dung mới được viết đầy đủ.

### 8.4. File synchronization và directory metadata

Khi tạo mới, đổi tên hoặc di chuyển file, **directory entry** liên quan có thể là một phần quan trọng của tính bền vững. Trên những nền tảng/ filesystem nhất định, để làm một thao tác thay thế file chịu được crash đúng mức, có thể cần đồng bộ **file mới và thư mục chứa tên file** theo giao thức hệ điều hành.

Không nên suy `fsync(file)` luôn đồng bộ mọi thao tác đổi tên vừa xảy ra. Ngược lại, cách `fsync` thư mục cũng **không khả dụng/đồng nghĩa trên mọi OS và filesystem**. Hãy xem tài liệu nền tảng và thử nghiệm cơ chế recovery cụ thể.

### 8.5. Độ bền có chi phí

Ép đồng bộ storage cho mỗi bản ghi riêng lẻ có thể tạo độ trễ. Cơ sở dữ liệu thường dùng log, batching, group commit và kỹ thuật quản lý buffer để cân bằng **throughput, độ trễ và mức bảo đảm**.

Không nên “tối ưu” bằng cách bỏ tất cả bước đồng bộ khi nghiệp vụ đòi dữ liệu sống qua crash; cũng không cần dùng mức sync nặng nhất cho một cache hoàn toàn có thể tái tạo.

## 9. Crash consistency: tiến trình có thể dừng ở bất kỳ bước nào

Giả sử chương trình cần thay file `loans.json` có nội dung cũ bằng nội dung mới.

### 9.1. Ghi đè trực tiếp có rủi ro

```text
File ban đầu:  [JSON hợp lệ phiên bản A]

Bước 1:       mở file với "w" -> file bị cắt về rỗng
Bước 2:       ghi nửa JSON phiên bản B
Bước 3:       process crash

Kết quả có thể: file rỗng hoặc JSON không đầy đủ
```

Dù người lập trình định “lưu một bản JSON mới”, các thao tác vật lý và OS có thể được thực hiện qua nhiều bước. **Một lần ghi ở mức ứng dụng không mặc nhiên là một transaction nguyên tử**.

### 9.2. Ghi file tạm rồi thay tên

Một mẫu thường dùng:

1. Tạo một file tạm **trong cùng thư mục/filesystem thích hợp**.
2. Ghi đầy đủ nội dung mới.
3. Flush và sync file tạm nếu yêu cầu durability.
4. Dùng thao tác thay thế tên như `os.replace` theo hợp đồng hệ điều hành.
5. Đồng bộ metadata thư mục khi nền tảng/filesystem và mức bảo đảm yêu cầu.

```text
Trước:
  loans.json  -> bản A

Giai đoạn chuẩn bị:
  loans.json  -> bản A
  .tmp-abc    -> bản B đã ghi xong

Sau thay thế:
  loans.json  -> bản B
  .tmp-abc    -> không còn tên cũ hoặc được dọn
```

### 9.3. Atomic replacement và durability không đồng nghĩa

**Atomic replacement:** người đọc nhìn thấy trạng thái file theo ranh giới thao tác thay thế, tránh một số kiểu “đọc dở file mới” theo điều kiện filesystem/API.

**Durability:** sau khi chương trình xác nhận, dữ liệu và tên file mới có thể được phục hồi qua sự cố trong phạm vi bảo đảm đã cam kết.

Thao tác rename/replace có thể có tính nguyên tử khi đủ điều kiện, nhưng **không tự đảm bảo đã đồng bộ mọi dữ liệu/metadata với phương tiện lưu trữ**. Cũng không thể suy rằng mọi filesystem từ xa/cloud-mounted có ngữ nghĩa giống filesystem cục bộ.

### 9.4. Mã Python minh họa mẫu thay thế file

```python
import json
import os
import tempfile
from pathlib import Path


def save_json_snapshot(path: Path, value: object) -> None:
    """Mẫu thay snapshot; mức crash durability phụ thuộc OS/filesystem."""
    path = Path(path)
    payload = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    temporary_name: str | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=".snapshot-",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_name = stream.name
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())

        os.replace(temporary_name, path)
        temporary_name = None
        # Để yêu cầu bảo đảm crash durability mạnh hơn, xem tài liệu
        # về đồng bộ directory metadata của OS/filesystem cụ thể.
    finally:
        if temporary_name is not None:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
```

Đây là ví dụ **không có concurrency control, validation đầu vào, backup hay bảo vệ quyền file**. Nếu hai tiến trình cùng ghi snapshot, mỗi tiến trình đều có thể thay toàn bộ snapshot bằng phiên bản của mình. Mẫu này không bảo đảm “không mất cập nhật” khi có nhiều writer.

Nội dung khởi tạo trong `NamedTemporaryFile` được ghi trong thư mục cha của file đích nhằm tăng khả năng thao tác replace nằm trong cùng filesystem; tính nguyên tử vẫn phải dựa vào hợp đồng OS/filesystem cụ thể.

### 9.5. File tạm còn sót sau crash

Nếu chương trình chết trước bước replace, file tạm có thể còn tồn tại. Ứng dụng cần quy tắc **dọn file tạm an toàn**, không xóa nhầm file mà tiến trình khác đang sử dụng hoặc snapshot cần giữ.

Một thiết kế chặt chẽ có thể dùng tên duy nhất, metadata/lock, quy tắc kiểm tra thời điểm hoặc thư mục riêng cho từng lần ghi.

### 9.6. Atomic file replacement không phải transaction nhiều file

Nếu nghiệp vụ cần đồng thời thay `books.json` và `loans.json`, hai lần `os.replace` riêng biệt **không tự tạo transaction nguyên tử cho cả cặp file**. Crash giữa hai lần có thể để một file ở phiên bản mới và file kia ở phiên bản cũ.

Với bất biến trải nhiều bản ghi, cấu trúc, hoặc file, **cơ sở dữ liệu có transaction** thường thích hợp hơn cách tự dàn dựng nhiều file.

## 10. Snapshot, append-only log và sự khác nhau về khôi phục

Hai cách lưu thường gặp:

### 10.1. Snapshot: lưu trạng thái hiện tại

```json
{
  "loans": [
    {"loan_id": "LN-001", "book_id": "BK-127", "status": "OPEN"},
    {"loan_id": "LN-002", "book_id": "BK-009", "status": "RETURNED"}
  ]
}
```

Ưu điểm: dễ mở/đọc trạng thái gần hiện tại. Nhược điểm: khi trạng thái lớn, ghi lại toàn bộ có thể tốn tài nguyên; cập nhật đồng thời và crash consistency cần được thiết kế.

### 10.2. Append-only log: lưu các thay đổi

```text
{"seq":1,"event":"LOAN_CREATED","loan_id":"LN-001","book_id":"BK-127"}
{"seq":2,"event":"LOAN_CREATED","loan_id":"LN-002","book_id":"BK-009"}
{"seq":3,"event":"LOAN_RETURNED","loan_id":"LN-002"}
```

Mỗi dòng là một sự kiện trong mô hình **JSON Lines**. Có thể đọc lại từ đầu để tái tạo trạng thái theo quy tắc xử lý sự kiện.

Nhưng cần xác định:

- Một record được coi là **hoàn tất** ở ranh giới nào?
- Nếu crash giữa chừng, xử lý **dòng cuối chưa đủ bytes** ra sao?
- Nếu có hai writer, bảo đảm thứ tự và không xen record thế nào?
- Nếu replay cùng sự kiện hai lần, có gây tác dụng phụ lặp không?
- Log lớn được checkpoint, compact và backup thế nào?

### 10.3. “Append” không phải transaction toàn năng

`"a"` và `O_APPEND` có những bảo đảm cập nhật vị trí ghi trên một số OS/filesystem, nhưng không nên suy rằng **một dòng JSON bất kỳ có kích thước tùy ý** chắc chắn được ghi toàn bộ, không bị rách, không cần đồng bộ, và được nhiều process phối hợp theo thứ tự nghiệp vụ.

Muốn dùng log làm nguồn sự thật, cần thiết kế **framing, checksum, sequence number, recovery, locking và durability contract** phù hợp.

### 10.4. Snapshot kết hợp log

Một hệ thống có thể:

1. Ghi những thay đổi vào log theo giao thức tin cậy.
2. Thỉnh thoảng tạo snapshot của trạng thái đã xác nhận.
3. Khi khởi động lại, tải snapshot rồi replay log từ một sequence phù hợp.

```text
Snapshot ở seq=100
        |
        v
Replay log seq=101 ... seq=127
        |
        v
Trạng thái khôi phục sau restart
```

Những ý tưởng này liên hệ với write-ahead log, event sourcing và recovery trong DB, nhưng **không đồng nghĩa mọi append-only text log tự có bảo đảm của database WAL**.

## 11. Ghi file an toàn cần cân nhắc quyền, lỗi và dung lượng

Ngay cả một thao tác file đơn giản có thể thất bại:

- Thiếu quyền đọc/ghi hoặc đường dẫn không tồn tại.
- Ổ lưu trữ đầy, quota hoặc inode cạn.
- Thiết bị bị tháo khỏi hệ thống.
- Lỗi I/O trong lúc ghi, flush, sync hoặc close.
- Nhiều process cùng ghi/thay thế.
- Dữ liệu không phù hợp định dạng hoặc encoding.
- Ứng dụng ghi vào nhầm volume không được bảo toàn.

### 11.1. Không báo thành công trước khi biết bước ghi đã hoàn thành

Ví dụ API gửi “Đã lưu báo cáo” trước khi việc ghi thực sự kết thúc sẽ dễ phá hợp đồng nếu bước ghi sau đó thất bại.

Điểm xác nhận phải được định nghĩa **dựa trên các thao tác đã thành công theo mức bảo đảm yêu cầu**, không chỉ vì dữ liệu đã được đưa vào queue trong RAM.

### 11.2. Mã lỗi có thể xuất hiện khi đóng/flush

Một số lỗi được phát hiện **muộn hơn thao tác `write` đầu tiên**. Vì vậy cần chú ý các bước flush/sync/close và exception tương ứng nếu độ tin cậy dữ liệu quan trọng.

Đừng xử lý lỗi bằng `except Exception: pass` rồi vẫn trả “đã lưu” cho người dùng.

### 11.3. File locking và cạnh tranh ghi

Hai process cùng sửa một file có thể tạo **lost update**:

```text
Process A đọc version 1
Process B đọc version 1
Process A ghi version 2 (thêm phiếu A)
Process B ghi version 2 (thêm phiếu B, thiếu phiếu A)
```

Ghi tạm rồi replace không giải quyết trường hợp này. Cần cơ chế **một writer**, file lock theo OS, compare-and-swap/version checks hoặc một DB được thiết kế cho concurrent updates.

### 11.4. Quyền của dữ liệu và đường dẫn

Khi file chứa thông tin người mượn:

- Giới hạn quyền tài khoản chạy service.
- Không đưa token/secret vào file public.
- Bảo vệ thư mục backup và bản sao tạm.
- Kiểm tra đường dẫn đầu vào, tránh path traversal.
- Có chính sách mã hóa phù hợp nếu dữ liệu nhạy cảm.

**Persistence tăng thời gian tồn tại của dữ liệu**, đồng thời có thể tăng khoảng thời gian thông tin nhạy cảm cần được bảo vệ.

## 12. Cơ sở dữ liệu: lưu bản ghi có cấu trúc và truy vấn lại

**Database** là một cách tổ chức và quản lý dữ liệu theo mô hình và giao thức truy cập xác định. Một **DBMS** (hệ quản trị cơ sở dữ liệu) có thể cung cấp:

- Bảng, chỉ mục và truy vấn.
- Ràng buộc kiểu/giá trị/khóa theo mô hình.
- Transaction và đồng bộ nhiều writer.
- Cơ chế phục hồi sau lỗi theo cấu hình.
- Công cụ backup, phân quyền, giám sát và quản trị.

Điều này có thể phù hợp khi dữ liệu phải được truy vấn theo nhiều điều kiện và được cập nhật đồng thời bởi các request khác nhau.

### 12.1. File và database không phải hai phương tiện vật lý tách biệt

Một DBMS có thể lưu dữ liệu vào **file trên filesystem**, block device hoặc object storage theo kiến trúc của nó. Khác biệt lớn nằm ở **các abstraction và bảo đảm** mà DB cung cấp, chứ không phải “file nằm trên SSD còn database nằm ở nơi khác”.

### 12.2. Một bảng bản ghi phiếu mượn

```sql
CREATE TABLE loans (
    loan_id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    borrower_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('OPEN', 'RETURNED')),
    created_at TEXT NOT NULL
);
```

Ví dụ dùng cú pháp SQL gần với SQLite. Một hệ quản trị khác có thể hỗ trợ kiểu thời gian, identity hoặc constraint khác nhau.

**Lợi ích:** `loan_id` cho phép tìm lại một phiếu sau restart; `PRIMARY KEY` giúp hạn chế bản ghi trùng ID; `CHECK` mô tả tập trạng thái hợp lệ.

### 12.3. Bảng là trạng thái bền vững, nhưng kết quả truy vấn chỉ tạm trong RAM

```text
DB: loans table với bản ghi LN-001
      |
      | SELECT ...
      v
Python: list/dict kết quả trong RAM
      |
      | process kết thúc
      v
Dict cũ không còn; bản ghi DB vẫn có thể được SELECT lại
```

Không nên gộp **object biểu diễn kết quả query** với **bản ghi có thẩm quyền trong storage**. Sửa dict đã nhận từ DB không tự cập nhật record trừ khi ứng dụng thực hiện thao tác ghi được DB xác nhận theo API.

### 12.4. Database không tự sửa mô hình dữ liệu sai

Nếu schema cho phép hai phiếu mượn cùng vượt tồn kho mà không có transaction/constraint đúng, hệ thống vẫn có thể ghi sai dù DB engine không hỏng.

**DB là công cụ để biểu đạt và bảo vệ bất biến**, không phải lời hứa tự phát hiện mọi quy tắc nghiệp vụ mà nhà phát triển chưa mô tả.

## 13. SQLite: ví dụ file database sống qua restart

**SQLite** là hệ quản trị cơ sở dữ liệu nhúng, thường lưu dữ liệu trong một file với những file phụ tùy journal mode và trạng thái vận hành.

Nó hữu ích để thấy mối quan hệ giữa **tiến trình, file, connection và transaction** mà không cần cài một server DB riêng cho ví dụ.

### 13.1. Tạo DB và ghi một bản ghi

```python
import sqlite3
from contextlib import closing
from pathlib import Path


def initialize_database(db_path: Path) -> None:
    with closing(sqlite3.connect(db_path)) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS loans (
                loan_id TEXT PRIMARY KEY,
                book_id TEXT NOT NULL,
                status TEXT NOT NULL
                    CHECK (status IN ('OPEN', 'RETURNED'))
            )
            """
        )
        connection.commit()


def create_loan(db_path: Path, loan_id: str, book_id: str) -> None:
    with closing(sqlite3.connect(db_path)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO loans (loan_id, book_id, status)
                VALUES (?, ?, ?)
                """,
                (loan_id, book_id, "OPEN"),
            )
```

Chú ý:

- `sqlite3.connect(db_path)` mở DB ở vị trí do `db_path` chỉ định.
- `CREATE TABLE IF NOT EXISTS` giúp ví dụ không tạo bảng trùng khi khởi chạy lại, nhưng **không phải hệ thống migration** cho mọi thay đổi schema.
- `?` và tuple tham số dùng **parameter binding**, tránh nối chuỗi SQL từ dữ liệu người dùng.
- `with connection:` của module `sqlite3` quản lý **kết thúc transaction** theo hành vi tương ứng khi rời context, **không tự đóng connection**.
- `closing(...)` bên ngoài mới gọi `connection.close()` khi rời khối.

### 13.2. Đọc ở một lần chạy sau

```python
import sqlite3
from contextlib import closing
from pathlib import Path


def find_loan(db_path: Path, loan_id: str):
    with closing(sqlite3.connect(db_path)) as connection:
        row = connection.execute(
            "SELECT loan_id, book_id, status FROM loans WHERE loan_id = ?",
            (loan_id,),
        ).fetchone()
        return row
```

Giả sử lần chạy A đã gọi `initialize_database(path)` và `create_loan(path,"LN-001","BK-127")` thành công với DB trên một storage còn tồn tại. Lần chạy B có thể gọi `find_loan(path,"LN-001")` để tìm lại dữ liệu **mà không cần process A còn chạy**.

### 13.3. File DB không nên bị copy tùy tiện khi đang ghi

Tùy journal mode và hoạt động DB, trạng thái giao dịch có thể liên quan tới file journal hoặc WAL ngoài file DB chính. Chỉ sao chép **một file đang thay đổi** bằng lệnh copy thông thường có thể không tạo snapshot nhất quán.

Với SQLite nên dùng **cơ chế backup API/quy trình snapshot được tài liệu SQLite hỗ trợ**, hoặc một thủ tục bảo đảm không có writer và các file liên quan ở trạng thái phù hợp.

### 13.4. DB trên volume tạm vẫn có thể mất

Nếu `db_path` nằm trong một container writable layer bị xóa hoặc một ephemeral storage không được bảo toàn, dù SQLite đã commit thành công, dữ liệu có thể **không còn ở lần triển khai mới**. Tính bền vững phải được hiểu **cùng vị trí và vòng đời của phương tiện lưu trữ**.

### 13.5. SQLite có thể chịu nhiều reader nhưng vẫn cần chính sách writer

SQLite có cơ chế transaction và khóa để phối hợp các kết nối theo journal mode/configuration; không nên tự suy “vì là file DB nên mọi writer đều ghi cùng lúc không giới hạn”. Với workload write contention cao hoặc nhiều máy cần truy cập qua mạng, một server DB có thể phù hợp hơn.

## 14. Transaction và ACID

Một transaction là ranh giới nhóm thao tác thành một đơn vị logic theo quy tắc DB, giúp đưa hệ thống từ trạng thái hợp lệ này sang trạng thái hợp lệ khác.

**ACID** là tập đặc tính thường dùng để mô tả giao dịch:

| Chữ cái | Thuộc tính | Câu hỏi chính |
| --- | --- | --- |
| **A – Atomicity** | Tính nguyên tử. | Nhóm thao tác được ghi nhận hoặc hoàn tác theo ranh giới transaction? |
| **C – Consistency** | Tính nhất quán. | Những invariant/constraint được biểu đạt có được giữ khi transaction đúng kết thúc? |
| **I – Isolation** | Tính cô lập. | Những transaction đồng thời thấy và ảnh hưởng lẫn nhau theo mức cô lập nào? |
| **D – Durability** | Tính bền vững. | Sau khi transaction được xác nhận commit, kết quả tồn tại qua những lỗi trong phạm vi hợp đồng nào? |

Đây là các **thuộc tính liên quan nhưng riêng biệt**, không nên dùng “ACID” như nhãn bảo đảm tuyệt đối ngoài mọi điều kiện.

### 14.1. Atomicity: không giữ lại nửa nghiệp vụ

Giả sử mượn sách cần:

1. Giảm số lượng sách khả dụng.
2. Tạo phiếu mượn.

Nếu chỉ làm bước 1 rồi ứng dụng crash, DB không được để trạng thái “mất một quyển nhưng không có phiếu” theo mô hình nghiệp vụ cần đảm bảo.

```text
BEGIN TRANSACTION
    UPDATE stock ... WHERE available >= 1
    nếu không cập nhật được: ROLLBACK
    INSERT INTO loans (...)
COMMIT
```

Nếu INSERT thất bại trước COMMIT, transaction cần được rollback theo quy tắc để không giữ phần trừ tồn kho.

### 14.2. Consistency: ràng buộc phải được đặc tả

Ví dụ:

\[
\text{available}\ge0
\]

và `loan_id` là duy nhất. DB có thể hỗ trợ `CHECK`, `PRIMARY KEY`, `UNIQUE`, khóa ngoại và transaction để bảo vệ những bất biến được khai báo/triển khai.

Nếu nghiệp vụ đòi “mỗi thành viên được mượn tối đa 5 sách” nhưng chương trình không kiểm tra và schema không bảo vệ điều đó, DB **không thể tự suy ra quy tắc này** chỉ từ tên bảng.

### 14.3. Isolation: nhiều request cùng ghi

Hai transaction cùng đọc `available=1` rồi muốn tạo phiếu. Tùy cơ chế isolation và thao tác SQL, chúng có thể gây mất cập nhật, write conflict hoặc bị tuần tự hóa theo quy tắc engine.

**Transaction không đồng nghĩa mặc định với serializable isolation**. Cần biết mức cô lập của DB, cách ghi có điều kiện và những lỗi concurrency có thể xảy ra.

### 14.4. Durability: commit là ranh giới trách nhiệm

Sau khi DB trả commit thành công theo cấu hình durability của nó, ứng dụng có thể dựa vào bảo đảm tương ứng **trong mô hình lỗi mà DB/OS/storage đã công bố**.

Không nên nói “commit đồng nghĩa dữ liệu tồn tại vĩnh viễn kể cả mọi ổ và vùng hạ tầng bị phá hủy”. Cũng không nên tùy tiện tắt cơ chế sync/log để tăng tốc mà vẫn hứa người dùng mức độ an toàn cũ.

### 14.5. ACID không thay thế backup và access control

Một transaction đúng vẫn có thể:

- Bị một người có quyền thực hiện `DELETE` sai.
- Bị mã độc phá hủy file DB.
- Mất vì ổ đĩa vật lý hỏng không có bản sao.
- Bị lộ vì tài khoản DB có quyền quá rộng.

Đó là các vấn đề **backup/recovery, phân quyền, giám sát và vận hành**, không thể giải quyết chỉ bằng việc bật transaction.

## 15. SQLite transaction với tồn kho và phiếu mượn

Một ví dụ đầy đủ hơn cần cập nhật hai bảng trong **một transaction**. Cú pháp minh họa sau tương ứng SQLite.

### 15.1. Thiết lập hai bảng

```sql
CREATE TABLE book_stock (
    book_id TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE loans (
    loan_id TEXT PRIMARY KEY,
    book_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('OPEN', 'RETURNED'))
);
```

### 15.2. Cập nhật có điều kiện

```sql
UPDATE book_stock
SET available = available - 1
WHERE book_id = ? AND available >= 1;
```

Nếu không có hàng nào được cập nhật, thao tác mượn không đủ điều kiện hoặc không tìm thấy sách tương ứng. Không được tạo phiếu “thành công” mà bỏ qua kết quả update.

### 15.3. Python code điều phối transaction

```python
import sqlite3
from contextlib import closing
from pathlib import Path


class OutOfStock(Exception):
    pass


def borrow_one(db_path: Path, loan_id: str, book_id: str) -> None:
    with closing(sqlite3.connect(db_path, isolation_level=None)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            cursor = conn.execute(
                """
                UPDATE book_stock
                SET available = available - 1
                WHERE book_id = ? AND available >= 1
                """,
                (book_id,),
            )
            if cursor.rowcount != 1:
                raise OutOfStock("Không còn sách khả dụng")

            conn.execute(
                """
                INSERT INTO loans (loan_id, book_id, status)
                VALUES (?, ?, 'OPEN')
                """,
                (loan_id, book_id),
            )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
```

Giải thích các giới hạn:

- `isolation_level=None` sử dụng cơ chế quản lý transaction thủ công trong API sqlite3 cổ điển; ví dụ chủ động gọi `BEGIN IMMEDIATE`, `commit`, `rollback`. Các phiên bản Python mới có thêm chế độ điều khiển autocommit; khi dùng API khác cần đọc hợp đồng phiên bản.
- `BEGIN IMMEDIATE` nhằm nhận quyền writer theo cơ chế SQLite; khi đang có writer cạnh tranh, thao tác có thể **chờ trong giới hạn hoặc trả lỗi database locked**. Không có bảo đảm mọi lần gọi đều thành công ngay.
- Nếu INSERT tạo phiếu trùng `loan_id` hoặc lỗi khác, transaction được rollback trên đường ngoại lệ trong ví dụ.
- Nếu lỗi xảy ra **ngay trong `BEGIN IMMEDIATE`** trước khi vào `try`, chưa có transaction đã bắt đầu thành công theo đường code này; connection vẫn được `closing` đóng.
- Ví dụ không bao gồm retry, migration, thống kê lỗi, xử lý ngắt/mất điện và cấu hình durability thực tế.

**Điểm chính:** dữ liệu được bảo vệ tại **cơ sở dữ liệu dùng chung**, không dựa vào một `Lock` trong một process web. Lỗi giữ bất biến tồn kho còn tùy transaction và schema đã thiết kế đúng.

### 15.4. Kiểm thử sau restart

Một phép thử tích hợp có thể:

1. Tạo DB trên một thư mục test chuyên dụng.
2. Khởi tạo một sách với `available=1`.
3. Gọi `borrow_one` thành công.
4. Đóng connection và dừng lần chạy chương trình.
5. Khởi động tiến trình khác, mở **cùng file DB**, kiểm tra `available=0` và phiếu tồn tại.
6. Thử mượn lần nữa, xác minh không tạo thêm phiếu và số lượng không âm.

**Đọc lại sau restart** kiểm tra một ranh giới persistence quan trọng, nhưng **chưa đủ** để chứng minh chịu được mất điện, lỗi thiết bị hoặc mọi lịch concurrent.

## 16. Write-Ahead Log (WAL), journal và recovery

Nhiều DB sử dụng kỹ thuật log hoặc journal để phục hồi sau crash. Một ý tưởng quan trọng của **write-ahead logging** là ghi thông tin phục hồi cần thiết theo thứ tự phù hợp **trước khi** những thay đổi tương ứng trở thành khó khôi phục trong phần dữ liệu chính.

### 16.1. Mô hình khái quát

```text
Transaction bắt đầu
      |
      v
Tạo/ghi log record phục vụ redo/undo hoặc cơ chế phục hồi tương ứng
      |
      v
Đồng bộ log theo yêu cầu commit/durability của hệ DB
      |
      v
Báo commit theo hợp đồng
      |
      v
Các data pages có thể được đưa về vùng lưu chính ở thời điểm khác
```

Từng engine có thể dùng **redo log, undo log, rollback journal, WAL, MVCC** và checkpoint theo tổ hợp khác nhau. Không có một thuật toán duy nhất áp nguyên vẹn lên mọi DB.

### 16.2. Vì sao không cần ghi mọi data page ngay?

DB có thể gom nhiều thay đổi để ghi hiệu quả hơn. Nếu log và thứ tự ghi được quản lý đúng, lúc restart có thể dùng thông tin cần thiết để **hoàn thiện hoặc hoàn tác** các trạng thái chưa nhất quán theo cơ chế DB.

Điều này giúp cân bằng hiệu năng và recovery, nhưng không tự bảo đảm dữ liệu ngoài phạm vi lỗi và cấu hình durability.

### 16.3. Checkpoint

**Checkpoint** là một bước đưa/ghi nhận trạng thái và mốc log để giảm lượng công việc cần replay hoặc quản lý kích thước log theo cơ chế cụ thể.

Không nên suy “xóa file WAL để tiết kiệm dung lượng” là cách quản trị hợp lệ khi DB đang chạy: những file phụ có thể chứa trạng thái cần thiết cho transaction/recovery.

### 16.4. SQLite WAL không phải “mọi file log”

SQLite có **WAL journal mode** với ngữ nghĩa riêng. Nó có thể tạo file `-wal` và `-shm` trong những điều kiện tương ứng. Việc chuyển/backup DB và file phụ phải theo API/hướng dẫn SQLite; không coi WAL như một text log có thể xóa tùy ý.

### 16.5. Durability mode là lựa chọn vận hành

Một số hệ quản trị cho phép điều chỉnh thời điểm sync, replication acknowledgement hoặc batching. Chế độ nhanh hơn có thể đổi lấy **khả năng mất một số transaction vừa xác nhận** trong một số failure scenario.

Để bảo vệ nghiệp vụ, cần ghi rõ:

> “Tính bền vững đã kiểm thử với loại crash nào, ở mức cấu hình DB/OS/storage nào?”

Không dùng từ “đã commit” mà không kiểm tra **commit trả về theo chế độ nào và những giới hạn nào**.

## 17. Mất kết nối lúc commit: “không biết kết quả” khác “chắc chắn thất bại”

Đây là một tình huống rất quan trọng trong chương trình có mạng.

### 17.1. Kịch bản

```text
Web server              Database server
    |                         |
    |---- BEGIN/UPDATE ------>|
    |---- COMMIT ------------>|
    |                         | DB có thể đã commit
    |<--- mất kết nối --------X
    |
    | Client nhận timeout
```

Web server không nhận được câu trả lời từ DB. Có ít nhất hai khả năng:

1. COMMIT chưa được thực hiện hoặc thất bại.
2. COMMIT đã thành công nhưng phản hồi/connection bị mất.

**Timeout không chứng minh transaction đã rollback.**

### 17.2. Retry mù có thể tạo phiếu trùng

Nếu handler HTTP nhận timeout rồi lập tức tạo một phiếu mới với ID mới, có thể vô tình ghi **hai lần cùng một ý định mượn**.

Một chiến lược là sử dụng **idempotency key** được client hoặc hệ thống tạo cho một yêu cầu nghiệp vụ và lưu bản ghi kết quả cùng transaction thích hợp.

```text
Request idempotency_key = REQ-202
     |
     v
DB kiểm tra key đã được xử lý?
     |
     +-- Có: trả kết quả đã ghi nhận
     |
     +-- Chưa: thực hiện transaction và lưu trạng thái key/kết quả
```

Khả năng hoạt động khi concurrent requests đụng cùng key đòi **unique constraint hoặc cơ chế đồng bộ tại nguồn lưu trữ**; chỉ dùng một dict trong process web không bảo vệ được yêu cầu sau restart hay giữa nhiều server.

### 17.3. Ghi nhận kết quả theo transaction

Một mẫu:

```sql
CREATE TABLE request_results (
    request_key TEXT PRIMARY KEY,
    outcome TEXT NOT NULL,
    loan_id TEXT
);
```

Nếu một yêu cầu đã thành công, record `request_key` và kết quả cần được ghi trong **ranh giới nhất quán** với thay đổi nghiệp vụ; chỉ lưu key trước hoặc sau tùy tiện có thể tạo trạng thái lệch khi crash.

### 17.4. Idempotency không có nghĩa một lần giao nhận vật lý

Hệ thống có thể **nhận và xử lý lại cùng một thông điệp** nhiều lần, nhưng bảo đảm **tác dụng nghiệp vụ cuối cùng** phù hợp một yêu cầu thông qua khóa, transaction và kiểm tra trạng thái.

Không nên nói “hệ thống gửi đúng một packet” hoặc “callback chỉ chạy một lần”. Khái niệm exactly-once cần được xác định rõ **ở tầng tác dụng nào** và dựa trên giao thức nào.

## 18. Durability, availability và recoverability là ba mục tiêu khác nhau

### 18.1. Durability: dữ liệu đã cam kết còn giữ được

Một hệ thống có durability phù hợp có thể phục hồi những transaction đã được xác nhận theo mô hình lỗi đã định.

**Không đồng nghĩa** ứng dụng luôn có thể đọc được ngay lập tức ở mọi thời điểm.

### 18.2. Availability: có thể phục vụ yêu cầu khi cần

Nếu DB lưu dữ liệu trên ổ còn nguyên nhưng service bị dừng 30 phút, dữ liệu có thể **vẫn bền vững** trong khi dịch vụ **không sẵn sàng**.

### 18.3. Recoverability: có đường phục hồi hữu dụng

Nếu hệ thống bị xóa nhầm hàng nghìn bản ghi và chỉ có database hiện tại, transaction mới có thể rất bền vững nhưng bản ghi bị xóa vẫn không thể lấy lại nếu không có backup/history hợp lệ.

**Backup/restore** giải quyết một phần bài toán recovery; **replication** thường phục vụ mục tiêu khác, dù có thể hỗ trợ phục hồi.

### 18.4. Tính nhất quán cũng tách biệt

Một record có thể được lưu rất bền nhưng **sai nghiệp vụ** (ví dụ tồn kho -1 nếu schema/logic không bảo vệ). Durability không chứng minh consistency.

| Tình huống | Durability | Availability | Consistency/recovery |
| --- | --- | --- | --- |
| DB đang bảo trì, data files còn an toàn. | Có thể vẫn đảm bảo. | Đang không sẵn sàng. | Cần kế hoạch khởi động lại. |
| Đã commit sai số tiền. | Có thể bền vững. | Có thể sẵn sàng. | Cần sửa nghiệp vụ/audit/khôi phục. |
| Một replica đang tụt hậu. | Tùy mức xác nhận dữ liệu. | Có thể vẫn đọc được. | Có thể đọc dữ liệu cũ theo consistency model. |
| Backup có nhưng không kiểm thử restore. | Bản sao tồn tại. | Chưa biết. | Khả năng khôi phục chưa được chứng minh. |

### 18.5. Mục tiêu vận hành không phải là một nhãn “persistent=true”

Khi chọn giải pháp lưu trữ, hãy đặt mục tiêu cụ thể:

- Mất điện một máy có được làm mất transaction đã xác nhận không?
- Dịch vụ phải phục hồi trong bao lâu?
- Có chấp nhận mất các thay đổi chưa xác nhận hay không?
- Hệ thống phải chịu được hỏng một ổ, một host hay một vùng địa lý?
- Có cần ghi log lịch sử để sửa hành động nhầm?

Mỗi câu dẫn tới **bảo đảm, chi phí và thiết kế** khác nhau.

## 19. Chọn nơi lưu: bộ nhớ, file, database, object storage

Không có một loại storage đúng cho mọi dữ liệu.

| Nơi lưu | Phù hợp điển hình | Ranh giới cần chú ý |
| --- | --- | --- |
| **Biến trong RAM tiến trình** | Kết quả tính tạm, request state, cache nhỏ. | Mất khả năng truy cập lại khi process kết thúc. |
| **In-memory cache server** | Giảm độ trễ, chia sẻ cache giữa nhiều process. | Phải xem persistence mode, TTL, eviction và chính sách failover. |
| **Tệp trên filesystem** | Cấu hình, log, báo cáo, snapshot nhỏ. | Concurrent updates, crash-consistent writes, backup/volume. |
| **SQLite/file DB** | Dữ liệu quan hệ cho ứng dụng nhỏ/vừa, công cụ local/offline. | Writer contention, môi trường filesystem và backup API. |
| **Server relational DB** | Transaction nhiều bảng, query/index, nhiều client. | Connection pool, isolation, replication, vận hành. |
| **Document/key–value DB** | Mô hình truy cập phù hợp document/key, scale theo thiết kế. | Consistency, transaction, schema và failure model tùy hệ. |
| **Object storage** | Ảnh, video, artifact lớn, file backup, immutable blobs. | API object, versioning, lifecycle, không tự transaction nhiều object. |
| **Message queue/log broker** | Truyền và lưu tạm thông điệp/event theo chính sách. | Retention, acknowledgement, retry, duplicate, ordering. |
| **Block volume** | Ổ lưu trữ gắn với VM/container/service. | Mount, snapshot, fs, durability và cơ chế attach/detach. |

### 19.1. Chọn theo thao tác cần làm

- Cần **đọc/ghi theo khóa và transaction nhiều record**? Cân nhắc DB có khả năng tương ứng.
- Cần **giữ ảnh/video và phân phối tải xuống**? Cân nhắc object storage và metadata trong DB.
- Cần **ghi log thay đổi lớn theo thứ tự**? Cân nhắc log storage/broker với retention và replay phù hợp.
- Cần **tính toán tạm cực nhanh**? RAM/cache có thể phù hợp hơn và không cần mức durability của transaction.

### 19.2. “Database nhanh” hay “file nhanh” đều phụ thuộc workload

Một file JSON có thể rất đơn giản cho 10 bản ghi, nhưng mỗi lần thay toàn bộ file khi có 10 triệu bản ghi sẽ trở thành vấn đề. DB có overhead quản trị nhưng có thể cung cấp index/transaction thay vì phải tự viết lại toàn bộ file.

Ngược lại, **một tệp báo cáo bất biến** có thể đơn giản hơn tạo một bảng DB chỉ để giữ blob rồi xuất ra.

### 19.3. Tránh tạo hai nguồn sự thật không đồng bộ

Nếu tồn kho được ghi ở `stock.json` và `book_stock` trong DB, ứng dụng phải nói rõ **nơi nào là nguồn có thẩm quyền**, nơi nào là bản sao/cache và khi có xung đột thì quy tắc nào thắng.

Không nên chỉ hy vọng hai nguồn “luôn giống nhau” nếu không có transaction/giao thức đồng bộ phù hợp.

## 20. Container, process restart và persistent volume

Một container thường có filesystem riêng theo image và writable layer, cộng những vùng mount bên ngoài theo cấu hình.

### 20.1. Process trong container vẫn là process

Object trong heap của tiến trình ứng dụng container không tự bền vững. Khi process kết thúc và khởi động lại, trạng thái RAM riêng của lần chạy cũ không tự tái hiện.

### 20.2. Ghi vào container filesystem chưa đủ để bảo đảm qua redeploy

Ví dụ:

```text
Container A:
  /app/runtime/loans.db  <-- ở writable layer tạm của container A

Deploy mới:
Container B:
  /app/runtime/loans.db  <-- có thể không có file cũ
```

Khi container bị thay thế, writable layer của container cũ có thể không còn gắn vào container mới. **Restart cùng container** và **recreate/deploy container mới** là hai tình huống vòng đời khác nhau.

### 20.3. Volume tách dữ liệu khỏi vòng đời container

```mermaid
flowchart LR
    A["Container A: application process"] --> V["Persistent volume hoặc dịch vụ storage"]
    V --> B["Container B: process sau redeploy"]
```

Nếu ứng dụng lưu DB/file ở **đường dẫn mount đúng**, container mới được gắn lại volume chứa dữ liệu theo cơ chế triển khai thì có thể đọc lại bản ghi.

### 20.4. Volume không có nghĩa “không bao giờ mất”

Volume vẫn có thể bị xóa do cấu hình/quyền, hỏng thiết bị, corruption hoặc mất trong sự cố hạ tầng. Cần xem:

- Chính sách xóa volume khi xóa workload.
- Vùng storage, số bản sao và backup.
- Khả năng attach/mount ở node khác.
- Access mode và hỗ trợ nhiều writer.
- Quy tắc snapshot/restore và encryption.

### 20.5. Một volume không tự cho phép nhiều DB writers an toàn

Chia sẻ thư mục data của một DB instance giữa hai process DB server độc lập **có thể phá hỏng dữ liệu** nếu DB không hỗ trợ kiểu truy cập ấy. Việc nhiều container mount cùng volume không tương đương DB cluster có giao thức leader/election/replication.

**Storage sharing và DB concurrency protocol là hai vấn đề khác nhau.**

### 20.6. Tệp tạm và scratch space

Một container có thể dùng file tạm để giải nén, tạo báo cáo trung gian hoặc cache build. Những file ấy **được phép mất sau khi job kết thúc** theo thiết kế.

Không phải mọi thư mục đều cần volume bền vững; phải phân loại dữ liệu theo hợp đồng trước khi cấp phát tài nguyên.

## 21. Object storage: object bền vững không giống file có thể ghi từng byte

Object storage cung cấp abstraction lưu trữ theo **bucket/container và object key** trong mô hình dịch vụ tương ứng.

Ví dụ:

```text
Bucket: library-reports
Key:    reports/2026/11/LN-001.pdf
Object: byte nội dung báo cáo
```

Đây là **địa chỉ logic của object** trong ứng dụng, không phải đường dẫn file local mà một chương trình có thể tùy ý seek/append theo cùng API POSIX.

### 21.1. Object key là định danh dữ liệu bền vững

Một process tạo báo cáo rồi upload object. Process sau có thể dùng **key đã lưu** để tìm lại nội dung theo policy và quyền truy cập.

Nhưng nếu object key chỉ nằm trong một biến local không được ghi ở đâu, file vẫn có thể tồn tại mà nghiệp vụ **không biết tìm nó thế nào**.

### 21.2. Object storage có chính sách riêng

Cần xem:

- PUT/GET/LIST và khả năng đọc sau ghi.
- Versioning hoặc retention.
- Điều kiện overwrite, metadata và checksum.
- Multipart upload và điểm hoàn tất.
- Mã hóa và ACL/IAM.
- Lifecycle policy tự chuyển lớp lưu trữ hoặc xóa theo tuổi.

Đừng mặc định mọi dịch vụ object storage có **cùng consistency model, cùng thời hạn giữ hoặc transaction nhiều object**.

### 21.3. Upload thành công và DB metadata cần nhất quán

Giả sử API:

1. Upload ảnh bìa lên object storage.
2. Ghi một row DB tham chiếu `object_key`.

Nếu bước 1 thành công nhưng bước 2 lỗi, có thể tạo **orphan object**. Nếu làm ngược lại và upload lỗi, DB có thể trỏ tới object chưa tồn tại.

Đây là **giao dịch xuyên hai hệ thống**, thường không được giải quyết bởi một transaction SQL local. Có thể cần workflow bù trừ, trạng thái PENDING/READY, cleanup và retry/idempotency.

### 21.4. Không xem URL tải tạm là khóa lưu lâu

Một URL tải có chữ ký thời hạn ngắn (*presigned URL*) có thể hết hạn, trong khi object vẫn tồn tại. Nên lưu **object key và metadata có thẩm quyền** rồi tạo URL truy cập theo quyền và thời điểm cần thiết.

## 22. Replication: nhiều bản sao có giúp bền hơn?

**Replication** là việc duy trì dữ liệu ở nhiều bản sao/node theo một giao thức. Nó có thể cải thiện khả năng chịu lỗi phần cứng/node và tăng khả năng phục vụ, nhưng **không tự bảo đảm mọi bản sao đều đã nhận transaction tại một thời điểm**.

### 22.1. Primary và replica

```text
             +--> Replica A
Primary -----|
             +--> Replica B
```

Khi primary chấp nhận một lần ghi, replicas có thể cập nhật theo giao thức **synchronous, asynchronous hoặc kết hợp**.

### 22.2. Asynchronous replication và độ trễ bản sao

Nếu primary trả thành công trước khi replica nhận thay đổi, có thể xảy ra:

1. Primary nhận commit.
2. Client nhận phản hồi thành công.
3. Primary gặp sự cố nghiêm trọng trước khi thay đổi đến replica.
4. Hệ thống failover sang replica còn thiếu transaction.

Điều này cho thấy lời hứa “đã ghi ở primary” và “dữ liệu đã được bảo toàn ở nhiều node” là **hai mốc khác nhau**.

### 22.3. Synchronous replication không miễn phí

Nếu commit phải chờ nhiều node xác nhận theo giao thức, độ trễ có thể tăng và availability của ghi có thể giảm khi một số node/đường mạng không liên lạc được.

Mục tiêu durability, availability và consistency đòi đánh đổi theo hệ thống và **failure model**, không có một chế độ “tốt nhất” cho mọi ứng dụng.

### 22.4. Read-after-write và replica lag

Ứng dụng ghi một phiếu thành công ở primary, ngay sau đó đọc từ replica chưa cập nhật và thấy “không có phiếu”. Dữ liệu có thể vẫn đã tồn tại ở primary, nhưng **chính sách đọc** không bảo đảm đọc thấy ngay kết quả mới.

Hệ thống phải xác định yêu cầu **read-your-writes, eventual consistency hay strong consistency** theo mô hình dịch vụ.

### 22.5. Replication không phải backup

Nếu admin xóa nhầm bảng và lệnh xóa được replication tới mọi replica, nhiều bản sao cùng chứa **trạng thái sai**. Replication có thể sao chép lỗi thao tác hoặc corruption tùy cơ chế.

Backup có version/history và chính sách tách biệt thường cần thiết để phục hồi trạng thái trước lỗi logic.

### 22.6. Quorum và đồng thuận cần hiểu theo hợp đồng

Một số hệ thống dùng quorum/consensus để quyết định tính hợp lệ của ghi và failover. Nhưng không nên suy “ghi 2 trong 3 node” tự động tương đương dữ liệu sẽ không mất trong mọi kịch bản: cần xét cách chọn leader, epoch/term, khả năng đọc, crash, disk durability và đặc tả giao thức.

**Không tự thiết kế một quy tắc đếm bản sao đơn giản thay thế một giao thức phân tán đã được chứng minh/triển khai đúng.**

## 23. Backup và restore: giữ một đường quay về trạng thái hữu dụng

**Backup** là bản sao/điểm phục hồi được tạo và duy trì theo chính sách, nhằm khôi phục dữ liệu khi nguồn chính bị mất, hỏng hoặc thay đổi sai.

Nhưng câu hỏi quan trọng không chỉ là “có file backup không?” mà còn là:

> “Có thể **thực sự khôi phục** những dữ liệu nghiệp vụ cần thiết trong thời gian và mức mất dữ liệu được chấp nhận không?”

### 23.1. Các hình thức backup

| Hình thức | Ý tưởng | Điểm cần kiểm tra |
| --- | --- | --- |
| Full backup | Sao chép toàn bộ tập dữ liệu trong phạm vi nhất quán. | Thời gian, dung lượng, tính nhất quán snapshot. |
| Incremental | Lưu thay đổi so với điểm backup đã xác định. | Phụ thuộc chuỗi backup, khả năng khôi phục khi thiếu một đoạn. |
| Differential | Lưu thay đổi từ một full backup gốc theo mô hình cụ thể. | Dung lượng tăng dần, tính nhất quán với bản full. |
| Point-in-time recovery | Kết hợp backup và log để phục hồi đến mốc thời gian/transaction phù hợp. | Log liên tục, thời gian phục hồi, cách chọn mốc đúng. |
| Snapshot của storage | Chụp trạng thái block/filesystem theo cơ chế hạ tầng. | Application-consistency, metadata và hỗ trợ DB. |

Các thuật ngữ và bảo đảm cụ thể phụ thuộc hệ thống. **Snapshot ổ đĩa ở một thời điểm không tự đảm bảo database đang hoạt động có trạng thái application-consistent** nếu cần flush/quiesce hoặc cơ chế backup riêng.

### 23.2. Backup không được coi là đúng chỉ vì lệnh sao chép trả thành công

Một bản backup có thể:

- Bỏ sót file journal hoặc dữ liệu phụ.
- Chứa một file đang được ghi dở.
- Thiếu khóa giải mã.
- Không có metadata/schema phiên bản cần thiết.
- Bị hỏng nhưng chưa có checksum/test.
- Bị xóa cùng source vì nằm cùng vị trí/quyền.

Vì vậy cần **kiểm thử restore**, kiểm tra dữ liệu và theo dõi thời gian phục hồi.

### 23.3. Restore drill

Một kịch bản kiểm thử thực tế:

1. Dựng môi trường phục hồi cô lập, không ghi đè dữ liệu sản xuất.
2. Chọn backup cùng log cần thiết theo quy trình.
3. Khôi phục DB/file/object về môi trường thử.
4. Kiểm tra schema, khóa chính, số lượng record và các invariant nghiệp vụ.
5. Thử chạy phiên bản ứng dụng tương thích.
6. Đo thời gian từ lúc bắt đầu tới khi dịch vụ đọc/ghi được dữ liệu cần thiết.

Test này kiểm tra **khả năng sử dụng** dữ liệu, không chỉ tổng bytes file backup.

### 23.4. Bản sao ngoài miền lỗi

Nếu backup nằm cùng một ổ đĩa hay cùng tài khoản có quyền xóa như dữ liệu chính, một hỏng ổ hoặc sự cố an ninh có thể phá cả hai.

Một chính sách dự phòng có thể cần **bản sao ở failure domain khác**, quyền hạn độc lập, encryption và cơ chế chống sửa/xóa ngoài ý muốn phù hợp.

### 23.5. Phải backup cả những thứ giúp đọc được dữ liệu

Dữ liệu có thể được mã hóa. Nếu chỉ backup ciphertext mà mất khóa giải mã, không thể sử dụng bản backup. Nếu DB mới dùng schema không còn tương thích, ứng dụng có thể không đọc được cho tới khi có đường migration/rollback phù hợp.

Không được lưu khóa/secret theo cách gây lộ hoặc đặt cả dữ liệu và khóa cùng nơi dễ mất; thiết kế khôi phục phải xem **bảo mật và khả năng truy cập hợp pháp** cùng lúc.

## 24. RPO, RTO và định nghĩa “khôi phục thành công”

Hai chỉ số phổ biến trong disaster recovery:

- **RPO — Recovery Point Objective:** lượng dữ liệu gần nhất có thể mất, thường biểu diễn dưới dạng khoảng thời gian so với sự cố.
- **RTO — Recovery Time Objective:** khoảng thời gian mục tiêu để phục hồi dịch vụ tới mức hoạt động đã định sau sự cố.

### 24.1. Ví dụ RPO

Ứng dụng backup đầy đủ một lần mỗi 24 giờ, không có cơ chế log khôi phục bổ sung. Khi mất hoàn toàn dữ liệu chính, khoảng thay đổi kể từ backup cuối **có thể bị mất**; trong trường hợp xấu gần 24 giờ (hoặc hơn nếu backup trễ/hỏng).

Nếu nghiệp vụ chỉ chấp nhận mất tối đa 5 phút dữ liệu, cấu hình backup mỗi ngày có thể **không đáp ứng** yêu cầu.

### 24.2. Ví dụ RTO

DB có backup an toàn nhưng cần 12 giờ để tải dữ liệu, chạy migration và đưa dịch vụ lên. Nếu cam kết RTO 1 giờ, thiết kế phục hồi chưa đủ dù bản backup không mất.

### 24.3. RPO không phải “phần trăm uptime”

\[
\text{RPO: mức mất dữ liệu chấp nhận}\qquad
\text{RTO: thời gian phục hồi mục tiêu}.
\]

Uptime/availability đo một khía cạnh khác. Một hệ thống có availability cao vẫn có thể không đạt RPO nếu ghi vừa xác nhận bị mất khi failover.

### 24.4. Các mục tiêu phải gắn với failure model

RPO/RTO cần xác định loại sự cố: restart process, hỏng một disk, mất một host, mất vùng triển khai, tấn công ransomware hay xóa nhầm dữ liệu. Cơ chế phục hồi thích hợp có thể khác nhau.

Ví dụ nhiều replica trong một vùng có thể giúp chịu lỗi một host nhưng chưa đủ nếu cả vùng gặp sự cố và dữ liệu cần được phục hồi sang vùng khác.

### 24.5. Khôi phục theo thứ tự hợp lý

Khi hệ thống có DB, object storage và message queue, không thể chỉ khôi phục từng nơi tùy ý rồi hy vọng các tham chiếu chéo luôn đúng. Cần một **mốc nhất quán hoặc quy trình đối soát** để hạn chế DB trỏ tới object chưa có, message bị xử lý lại sai hoặc event bị phát lặp.

## 25. Schema evolution: dữ liệu có thể sống lâu hơn phiên bản code

Một bản ghi tồn tại qua nhiều lần triển khai có thể được phiên bản code khác đọc, cập nhật hoặc di chuyển.

### 25.1. Khi code đổi mà record vẫn ở định dạng cũ

Version 1:

```json
{"loan_id":"LN-001","book_id":"BK-127","status":"OPEN"}
```

Version 2 muốn thêm:

```json
{
  "loan_id": "LN-001",
  "book_id": "BK-127",
  "status": "OPEN",
  "borrowed_at": "2026-11-29T09:00:00Z",
  "schema_version": 2
}
```

Nếu phiên bản mới giả định mọi record đều có `borrowed_at` mà không kiểm tra, nó có thể crash khi đọc dữ liệu cũ. Cần chiến lược **backward compatibility, default hợp lệ hoặc migration**.

### 25.2. Expand–migrate–contract

Một cách triển khai thay schema theo giai đoạn:

1. **Expand:** thêm trường/cột mới theo cách bản cũ chưa bị phá, cho phép dữ liệu thiếu khi cần.
2. **Migrate:** backfill dữ liệu cũ và cập nhật code để đọc/ghi theo định dạng mới.
3. **Contract:** sau khi các phiên bản và record đã tương thích, bỏ trường/cơ chế cũ.

Chiến lược cụ thể phụ thuộc DB, quy mô dữ liệu, việc nhiều phiên bản cùng chạy trong rolling deploy và chính sách rollback.

### 25.3. Đổi tên cột không phải luôn là thay đổi vô hại

Nếu client cũ còn truy vấn trường `member_id` trong khi server mới chỉ lưu `borrower_id`, hệ thống có thể đứt tương thích. Cần xem API, query, event schema, backup, script và những bản triển khai còn chạy.

### 25.4. Timestamp và đơn vị

Dữ liệu thời gian cần chỉ rõ UTC/offset hoặc quy ước timezone. Một số tiền cần có đơn vị tiền tệ và quy tắc làm tròn; thời lượng mượn cần đơn vị ngày/giờ.

Dữ liệu “bền vững” về byte nhưng **mơ hồ về ngữ nghĩa** có thể gây sai sau nhiều năm dù storage hoàn toàn không hỏng.

### 25.5. Stable identifier

Một phiếu mượn nên có `loan_id` bền vững và không phụ thuộc địa chỉ bộ nhớ, thứ tự row trong kết quả query hay vị trí của nó trong list Python.

Các identifier có thể là số nguyên được cấp bởi DB, UUID hoặc khóa nghiệp vụ theo quy tắc. Mỗi lựa chọn cần xem **tính duy nhất, khả năng tái sử dụng, bảo mật, indexing và định dạng**.

### 25.6. Dữ liệu được migration cũng phải có recovery plan

Migration có thể dài, chứa lỗi hoặc làm mất dữ liệu. Cần có bản backup/mốc phục hồi phù hợp, giám sát tiến trình, khả năng chạy lại an toàn và chiến lược rollback khi có thể.

**Đổi schema là thay đổi trạng thái lâu dài của hệ thống**, không chỉ sửa một class trong source code.

## 26. Vòng đời lưu giữ: tạo, sử dụng, lưu trữ, hết hạn và xóa

**Persistence không có nghĩa phải giữ mọi dữ liệu vĩnh viễn.** Một chính sách tốt trả lời:

- Ai tạo dữ liệu và ai là chủ sở hữu?
- Dữ liệu cần phục vụ chức năng gì?
- Giữ trong bao lâu?
- Ai có quyền xem và sửa?
- Khi nào chuyển sang archive?
- Khi nào phải xóa?
- Có bản sao/backup nào vẫn giữ nội dung sau khi xóa nguồn chính?

### 26.1. State machine dữ liệu nghiệp vụ

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: được sử dụng
    Active --> Closed: nghiệp vụ hoàn tất
    Closed --> Archived: chuyển lưu trữ
    Archived --> Expired: hết retention
    Expired --> Deleted: xóa theo policy
    Deleted --> [*]
```

Đây là ví dụ mô hình hóa, không phải mọi record phải đi qua đúng các trạng thái này. Một record có thể bị xóa sớm vì yêu cầu hợp lệ, hoặc bị giữ lâu hơn theo nghĩa vụ pháp lý/chính sách được phê duyệt.

### 26.2. TTL của cache khác retention của record

Cache item có TTL 10 phút có thể được **tái tạo từ DB** sau khi hết hạn. Phiếu mượn lưu trong DB có thể cần giữ nhiều năm theo yêu cầu nghiệp vụ.

Không nên đặt TTL 10 phút cho **nguồn dữ liệu chính** chỉ vì cache ứng dụng cũng dùng TTL đó.

### 26.3. Xóa bản ghi không bảo đảm mọi bản sao biến mất tức thì

Một thao tác `DELETE` trong DB có thể loại bản ghi khỏi kết quả truy vấn thông thường nhưng:

- Backup cũ có thể còn chứa bản ghi.
- Replica có thể đồng bộ sau.
- Storage engine có thể giữ version/log trong một thời gian.
- Cache hoặc file export khác có thể chứa bản sao.

Nếu ứng dụng có yêu cầu xóa dữ liệu cá nhân, cần thiết kế **quy trình xóa/giữ theo chính sách và luật áp dụng**, thay vì hứa rằng một câu SQL đơn lẻ đã xóa hoàn toàn mọi byte vật lý.

### 26.4. Audit trail và quyền riêng tư

Log lịch sử có thể cần cho truy vết giao dịch, nhưng giữ vô hạn mọi payload nhạy cảm làm tăng rủi ro. Hãy phân biệt:

- Thông tin cần để kiểm toán.
- Thông tin cần để khôi phục.
- Thông tin có thể được ẩn danh hoặc giảm bớt.
- Thông tin phải xóa khi hết mục đích giữ hợp lệ.

### 26.5. Retention policy cũng phải được kiểm thử

Cần kiểm tra:

- Bản ghi nào phải giữ và đến hạn nào?
- Có xóa nhầm dữ liệu đang được dùng?
- Archive có còn đọc được không?
- Xóa/expire có xử lý cache, replica và backup theo chính sách không?
- Có log kiểm toán thao tác xóa mà không làm lộ dữ liệu nhạy cảm không?

## 27. Mã hóa, xác thực và quyền truy cập dữ liệu lưu lâu

Lưu dữ liệu bền vững làm tăng khả năng **dữ liệu tiếp tục tồn tại sau khi phiên làm việc kết thúc**, vì vậy phải thiết kế an ninh xuyên toàn vòng đời.

### 27.1. Mã hóa khi truyền và khi lưu

- **In transit:** TLS hoặc đường truyền bảo vệ phù hợp giúp bảo vệ dữ liệu khi trao đổi với DB/storage server.
- **At rest:** mã hóa lưu trữ hoặc mã hóa cấp ứng dụng có thể giảm rủi ro khi bản sao vật lý/thiết bị bị truy cập trái phép.

Mã hóa không tự thay thế **authentication, authorization và audit**. Một ứng dụng đã được cấp quyền đọc có thể giải mã dữ liệu; lỗi phân quyền của ứng dụng vẫn có thể làm lộ thông tin.

### 27.2. Quyền tối thiểu

Service chỉ cần đọc báo cáo không nên có quyền xóa toàn bộ DB. Tài khoản chạy backup có thể cần đọc/snapshot nhưng không nhất thiết có quyền sửa dữ liệu sản xuất.

Giới hạn quyền giúp thu nhỏ tác hại của lỗi ứng dụng và sự cố tài khoản.

### 27.3. Secrets không nên bị lưu trong source và log

Tránh commit mật khẩu DB, token hoặc key vào repo, hình chụp màn hình và log có thể tồn tại rất lâu. Dùng cơ chế quản lý secret phù hợp và có chính sách rotate/revoke.

Một file log “tạm” được backup nhiều lần có thể tạo đường rò rỉ không ai dự tính.

### 27.4. Integrity và checksum

Checksum có thể giúp phát hiện thay đổi hoặc corruption theo phạm vi thuật toán; chữ ký số/MAC mật mã giúp xác minh tính xác thực trong mô hình có khóa bí mật/công khai thích hợp.

**Checksum thông thường không tự xác thực người gửi**, còn hash dữ liệu cũng không chứng minh source chính đáng nếu kẻ tấn công có thể thay đồng thời cả dữ liệu và hash.

### 27.5. Mất khóa là một lỗi khôi phục

Hệ thống có thể backup hoàn hảo hàng terabyte ciphertext nhưng không đọc được nếu mất khóa giải mã. Khóa cần có vòng đời riêng với kiểm soát truy cập và phương án khôi phục hợp pháp, phù hợp mức độ nhạy cảm và thiết kế.

### 27.6. Không dùng pickle từ nguồn không tin cậy

Để lưu dữ liệu Python nội bộ, một số người dùng `pickle` vì thuận tiện. Tuy nhiên dữ liệu pickle **không an toàn khi deserialize từ nguồn không tin cậy**: có thể thực thi hành vi nguy hiểm trong quá trình nạp object.

Đối với dữ liệu trao đổi lâu dài hoặc giữa các thành phần khác nhau, thường nên chọn **định dạng có schema và quy trình kiểm tra đầu vào** rõ ràng.

## 28. Hiệu năng: không thể ghi mọi thứ theo cách giống nhau

Lưu trữ bền vững thường phải cân bằng:

- Độ trễ của một thao tác ghi.
- Thông lượng ghi/đọc.
- Mức độ dữ liệu có thể mất khi có sự cố.
- Mức độ nhất quán của các bản ghi.
- Khả năng khôi phục và chi phí hạ tầng.

### 28.1. Bộ nhớ và storage có độ trễ rất khác nhau

Một phép truy cập cache/DRAM, một system call, một lần sync SSD, một truy vấn DB qua mạng và một thao tác object storage có **mô hình chi phí khác nhau**. Không nên đặt một con số “RAM nhanh hơn disk 100 lần” như định luật bất biến; độ trễ phụ thuộc thiết bị, workload, cache, batching, concurrency và cấu hình.

### 28.2. Ghi theo lô

Thay vì sync sau từng record nhỏ, DB có thể gom nhiều thay đổi vào một nhóm commit/log sync theo chính sách. Batching thường cải thiện throughput nhưng có thể tăng thời gian chờ của từng record và thay đổi rủi ro mất dữ liệu nếu acknowledgment được đưa ra trước khi các yêu cầu durability đã hoàn tất.

**Phải biết điểm acknowledgment:** người dùng nhận “đã lưu” sau lúc request được xếp queue, sau khi DB transaction commit, hay sau khi bản sao từ xa xác nhận?

### 28.3. Write-through, write-back và cache

Theo mô hình khái quát:

- **Write-through:** thay đổi được chuyển tới tầng dữ liệu có thẩm quyền theo giao thức trước khi xem là hoàn tất tại tầng đang xét.
- **Write-back:** tầng cache có thể giữ thay đổi và đẩy xuống storage sau; cần chính sách flush, evict, crash recovery.

Các thuật ngữ được dùng trong nhiều hệ thống với chi tiết khác nhau. Không được suy “cache nằm trên SSD” thì write-back tự trở thành durable.

### 28.4. Index cũng cần được duy trì

DB index giúp truy vấn theo `loan_id` hoặc `book_id` nhanh hơn trong nhiều workload, nhưng mỗi lần ghi có thể phải cập nhật thêm index; index chiếm storage và cần được giữ nhất quán.

Tạo mọi index có thể nghĩ tới thường không tối ưu. Cần đo mẫu query, kích thước dữ liệu và tradeoff write/read.

### 28.5. Compaction và dọn dữ liệu

Một log hoặc DB dùng nhiều phiên bản có thể tích lũy record cũ, tombstone và file segment. Các hoạt động như compaction, vacuum hoặc retention có thể giảm storage usage nhưng tiêu tốn I/O và CPU.

**Giữ dữ liệu bền vững** cần có kế hoạch **quản lý dung lượng và chi phí dài hạn**, không chỉ chọn API ghi ban đầu.

### 28.6. Đọc dữ liệu cũng có vấn đề consistency

Sau một lần ghi thành công, đọc từ cache/replica khác có thể trả trạng thái cũ nếu thiết kế chấp nhận eventual consistency. Không thể đánh giá độ tin cậy bằng **chỉ thời gian hoàn tất ghi**; phải đặc tả quan hệ giữa acknowledgment và những lần đọc tiếp theo.

### 28.7. Benchmark phải đo đúng việc đã cam kết

So sánh “10.000 lần gọi `write` trong RAM” với “10.000 transaction `COMMIT` sync xuống storage” không phải một benchmark cùng độ bền. Nếu thay durability mode để tăng tốc, phải công bố rõ **bảo đảm đã thay đổi**.

Nên đo cả latency p50/p95/p99, throughput, kích thước write, cache hit, checkpoint duration, lỗi/quota và những scenario tải ghi/đọc cạnh tranh.

## 29. Quan sát hệ thống lưu trữ bền vững

Một dịch vụ không nên chỉ theo dõi “HTTP 200 bao nhiêu lần” để suy dữ liệu đã được bảo toàn.

### 29.1. Chỉ số kỹ thuật hữu ích

| Tầng | Metric hoặc tín hiệu |
| --- | --- |
| Ứng dụng | Số yêu cầu ghi đã nhận, đã xác nhận, thất bại, bị hủy; số lần retry. |
| File I/O | Write/flush/fsync errors, thời gian đồng bộ, dung lượng/quota. |
| Database | Commit/rollback, transaction latency, lock contention, WAL/journal size. |
| Connection pool | Connections active/idle/waiting, timeout khi mượn. |
| Replication | Replica lag, số bản sao xác nhận, failover trạng thái. |
| Backup | Backup cuối thành công, tuổi backup, checksum, kết quả restore drill. |
| Storage | Dung lượng còn lại, I/O errors, latency và tình trạng thiết bị theo hệ thống. |
| Lifecycle | Số record quá hạn retention, orphan files/objects, migration progress. |

### 29.2. Gắn một yêu cầu ghi với một identifier

Nếu request mượn sách có `request_id` hoặc idempotency key, log có thể liên hệ:

```text
REQ-202 received
REQ-202 validation passed
REQ-202 DB transaction committed
REQ-202 response sent
```

Nhưng cần lưu ý **log record không phải nguồn sự thật thay thế DB** nếu nó chỉ được ghi vào buffer, có thể thiếu khi crash hoặc không đồng bộ với transaction.

### 29.3. Log lỗi không được làm lộ dữ liệu nhạy cảm

Log một lỗi query có thể vô tình chứa tên người dùng, thông tin đăng nhập hoặc payload. Hãy lưu những trường cần cho chẩn đoán theo nguyên tắc tối thiểu và quyền truy cập tương ứng.

### 29.4. Alert khi không còn đường phục hồi

Backup job có thể thất bại liên tiếp trong khi giao diện quản trị vẫn cho thấy DB hoạt động bình thường. Nếu không cảnh báo về **tuổi của backup thành công gần nhất** và restore drill, sự cố chỉ lộ ra khi đã cần khôi phục.

### 29.5. Kiểm tra thường xuyên năng lực phục hồi

Một quy trình vận hành có thể định kỳ:

1. Lấy backup từ nguồn được kiểm soát.
2. Khôi phục ở môi trường độc lập.
3. So sánh checksum/record count và invariant nghiệp vụ.
4. Chạy smoke test trên dữ liệu đã phục hồi.
5. Ghi RTO thực đo và khoảng dữ liệu có thể khôi phục.

Đó là cách biến tuyên bố “chúng tôi có backup” thành **bằng chứng khả năng khôi phục**.

## 30. Tình huống tổng hợp: phiếu mượn sách phải tồn tại sau deploy

Một nhóm triển khai phiên bản mới cho API thư viện. Phiếu mượn cũ không được biến mất, request trùng không được tạo phiếu mới, và client phải nhận trạng thái đúng.

### 30.1. Thiết kế ban đầu có lỗi

```python
LOANS: dict[str, str] = {}


def borrow(book_id: str) -> str:
    loan_id = str(len(LOANS) + 1)
    LOANS[loan_id] = book_id
    return loan_id
```

Những vấn đề:

- Restart tạo `LOANS` mới → mất khả năng đọc lại phiếu cũ.
- Hai process có hai dict khác nhau → trạng thái phân kỳ.
- `len(LOANS) + 1` không phải chiến lược cấp ID bền vững qua restart, xóa record hoặc concurrency.
- Không có invariant tồn kho và transaction.
- Không có chỗ để backup/khôi phục trạng thái đã xác nhận.

### 30.2. Yêu cầu nghiệp vụ

Định nghĩa hợp đồng:

1. Mỗi ý định mượn có **request key** duy nhất theo phía client/service.
2. Hệ thống có record **`loan_id`** bền vững và trạng thái mượn.
3. Tồn kho không âm.
4. Sau khi API trả success, tiến trình mới phải truy vấn được phiếu theo DB đã cấu hình.
5. Hai request trùng key trả cùng kết quả nghiệp vụ thay vì tạo hai phiếu.
6. Nếu timeout làm client không biết commit đã xảy ra chưa, client có cách kiểm tra.
7. Có backup, restore test và retention phù hợp.

### 30.3. Phân lớp trách nhiệm

```mermaid
flowchart TD
    U["HTTP client"] --> API["Ứng dụng xử lý request"]
    API --> VALID["Kiểm tra quyền và dữ liệu"]
    VALID --> TX["Transaction tại DB có thẩm quyền"]
    TX --> STOCK["Cập nhật tồn kho có điều kiện"]
    TX --> LOAN["Ghi phiếu + request key"]
    TX --> COMMIT["Commit / acknowledgment theo cấu hình"]
    COMMIT --> RES["Trả response hoặc truy vấn lại theo request key"]
    TX --> REPL["Replication / backup theo policy"]
    REPL --> RESTORE["Quy trình phục hồi đã kiểm thử"]
```

Trong sơ đồ, replication và backup **không nhất thiết cùng xảy ra bên trong transaction**, và acknowledgment có thể đòi các mốc khác nhau tùy hệ DB. Chúng được vẽ như các trách nhiệm vận hành liên quan, không phải một lời hứa rằng mọi thao tác tự trở thành atomic.

### 30.4. Transaction bảo vệ điều gì?

Một transaction cần đảm bảo việc:

- Kiểm tra/giảm tồn kho theo điều kiện.
- Tạo phiếu mượn.
- Ghi idempotency key/kết quả nếu thiết kế yêu cầu.

được phối hợp đúng với nguồn dữ liệu có thẩm quyền, để không xuất hiện trạng thái “đã trừ sách nhưng không có phiếu” ở những điểm đã cam kết.

### 30.5. Process mới cần gì?

Khi deploy:

1. Nhận cấu hình kết nối DB/storage bên ngoài vòng đời process.
2. Đảm bảo schema version tương thích.
3. Đọc lại những record đã xác nhận bằng `loan_id`.
4. Không phụ thuộc cache heap trong process cũ.
5. Chạy smoke test theo quyền và điều kiện dữ liệu hợp lệ.

### 30.6. Một request mất response sau commit

Client gửi request key `REQ-202`. DB có thể đã commit, nhưng kết nối mạng bị reset trước response.

Client không nên tự tạo key mới và gửi lại vô hạn; thay vào đó retry bằng **cùng key** hoặc dùng API tra trạng thái, với xử lý server bảo vệ key ở DB. Như vậy có thể tránh tạo tác dụng phụ trùng theo hợp đồng.

### 30.7. Mất một instance DB

Nếu DB nằm trên một ổ duy nhất và ổ hỏng hoàn toàn, dù transaction có commit chuẩn, dữ liệu có thể mất nếu không có replica hoặc backup hữu dụng theo thiết kế.

Kế hoạch vận hành phải xác định **mức sự cố cần chịu**, RPO/RTO, backup, và cách chuyển dịch vụ sang trạng thái phục hồi.

### 30.8. Một record cần xóa theo chính sách

Khi phiếu mượn hết nghĩa vụ lưu giữ hợp lệ, hệ thống cần quy trình archive/delete phù hợp. Không nên giữ mãi mọi thông tin cá nhân chỉ vì “đã đầu tư hệ thống persistent storage”.

### 30.9. Kiểm thử tổng hợp

| Trường hợp | Kết quả cần kiểm tra |
| --- | --- |
| API mượn sách thành công. | Phiếu + tồn kho được commit đúng. |
| Restart process ngay sau success. | Đọc lại được phiếu từ storage. |
| Đổi phiên bản code. | Schema cũ được đọc/migrate an toàn. |
| Hai request cùng mượn bản cuối. | Tối đa một ý định mượn hợp lệ thành công theo invariant. |
| Retry cùng request key. | Không có tác dụng phụ trùng. |
| Client mất response sau commit. | Có cách tra đúng trạng thái theo key. |
| Hết dung lượng / DB bị khóa. | Báo lỗi thích hợp, không trả success giả. |
| Backup và khôi phục. | Các record cần thiết và invariant còn đúng sau restore. |
| Xóa record theo retention. | Dữ liệu được xử lý đúng các nơi có bản sao theo policy. |

## 31. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Biến global tồn tại mãi.” | Nó thường chỉ sống trong tiến trình/runtime tương ứng. |
| “Object còn reachable nghĩa là đã persistent.” | Reachability trong heap không đồng nghĩa storage. |
| “`del` xóa object là xóa bản ghi DB.” | Xóa một tên Python không tự gửi `DELETE` tới DB. |
| “JSON tự bền vững.” | JSON là encoding; cần thao tác lưu và recovery. |
| “Gọi `write` xong là qua mất điện chắc chắn còn.” | Có nhiều tầng buffer và failure model. |
| “`flush` chắc chắn ghi xuống chip lưu trữ.” | Flush của stream thường mới đẩy dữ liệu xuống tầng bên dưới. |
| “`fsync` là bảo đảm chống mọi hỏng phần cứng.” | Nó phụ thuộc OS/filesystem/device và không thay thế backup. |
| “`with file` là một transaction.” | Nó quản lý vòng đời file; không tự atomic nhiều bước ghi. |
| “Đổi tên file nguyên tử nên chắc chắn bền qua crash.” | Atomicity và durability metadata/data là hai bảo đảm khác nhau. |
| “Tạo file tạm rồi replace ngăn mọi lost update.” | Hai writer vẫn có thể ghi đè snapshot của nhau. |
| “Append text log tự giống DB WAL.” | Cần framing, ordering, sync, recovery và concurrency control. |
| “SQLite connection context manager tự đóng connection.” | Context manager của `sqlite3.Connection` không tự đóng; cần close riêng. |
| “File DB không thể bị mất trong container.” | Còn phụ thuộc volume và vòng đời deployment/storage. |
| “DB commit đồng nghĩa mọi replica đã nhận.” | Tùy replication/acknowledgment policy. |
| “Transaction mặc định luôn serializable.” | Isolation phụ thuộc engine và cấu hình. |
| “ACID tự đảm bảo mọi quy tắc nghiệp vụ.” | Invariant phải được mô tả và bảo vệ đúng. |
| “Timeout nghĩa là DB chưa commit.” | Có thể commit đã thành công và phản hồi bị mất. |
| “Retry với ID mới luôn an toàn.” | Có thể tạo tác dụng phụ trùng. |
| “Có replica nghĩa là không cần backup.” | Replica có thể sao chép xóa nhầm và lỗi logic. |
| “Có backup nghĩa là chắc chắn restore được.” | Phải thử restore, kiểm tra consistency và khóa giải mã. |
| “Dữ liệu bền vững đồng nghĩa dịch vụ luôn online.” | Durability khác availability. |
| “Sao chép file DB đang ghi là backup hợp lệ.” | Có thể cần API snapshot/backup riêng để nhất quán. |
| “Địa chỉ file không thay đổi dù chạy ở đâu.” | Relative path phụ thuộc cwd; container mount/volume có thể khác. |
| “Record có ID dạng `0x...` là tìm được ở process khác.” | Pointer là địa chỉ bộ nhớ theo ngữ cảnh; cần ID bền vững. |
| “Thêm cột mới thì mọi bản ghi cũ có dữ liệu hợp lệ.” | Cần migration/default và tương thích schema. |
| “Xóa một row nghĩa là xóa sạch mọi backup/log.” | Xóa logic và xóa tất cả bản sao khác nhau. |
| “Mã hóa storage là đủ bảo mật mọi thứ.” | Còn phân quyền, khóa, log, runtime và ứng dụng. |
| “Dữ liệu lưu lâu thì phải giữ vĩnh viễn.” | Retention/xóa theo mục đích và chính sách hợp lệ. |
| “Storage càng nhanh thì correctness càng cao.” | Hiệu năng và tính đúng là các trục đánh giá riêng. |

## 32. Bài tập thực hành có đáp án

Các câu hỏi tập trung vào **mô hình lỗi và ranh giới bảo đảm**, không yêu cầu chạy lệnh làm thay đổi dữ liệu thật. Nếu thực hành code file/DB, hãy dùng thư mục hoặc database test riêng, không dùng dữ liệu sản xuất.

### Bài 1 — Biến còn hay dữ liệu còn?

Xét:

```python
LOANS = []
LOANS.append("LN-001")
```

Sau khi Python process kết thúc và khởi động một process mới, có thể tin `LOANS` vẫn chứa `"LN-001"` không?

**Đáp án:** không. List trong heap của process cũ không được tự chuyển sang process mới. Muốn dùng lại phải ghi vào nguồn lưu trữ có hợp đồng tồn tại qua restart rồi nạp lại.

### Bài 2 — Local scope khác object lifetime

```python
def f():
    value = {"id": "LN-001"}
    return value


saved = f()
```

Vì sao dict vẫn có thể được dùng qua `saved` sau khi `f()` kết thúc, nhưng vẫn chưa là persistent data?

**Đáp án:** `saved` giữ tham chiếu tới dict trong process đang chạy. Phạm vi local `value` kết thúc không hủy ngay dict; nhưng chưa có thao tác ghi storage để một process khác tìm lại sau restart.

### Bài 3 — GC và database

Bạn xóa tên Python `loan` bằng `del loan`. Một row trong bảng `loans` có tự biến mất không?

**Đáp án:** không. Xóa tên Python thay đổi tham chiếu trong process; muốn xóa row trong DB phải thực hiện thao tác phù hợp với quyền, transaction và chính sách lưu giữ.

### Bài 4 — Serialize chỉ trong RAM

`json.dumps({"id": "LN-001"})` tạo một chuỗi JSON. Điều gì còn thiếu để phiếu có thể được tìm lại ở lần chạy sau?

**Đáp án:** cần lưu biểu diễn vào storage có vòng đời phù hợp, có khóa/đường dẫn để tìm lại và cơ chế xác nhận ghi/khôi phục theo yêu cầu. JSON encoding không tự ghi file.

### Bài 5 — Ghi file bằng `"w"`

Một file đang chứa JSON hợp lệ bản A. Chương trình mở file với `"w"` rồi crash trước khi ghi hết bản B. Điều gì có thể xảy ra?

**Đáp án:** file đã bị truncate hoặc chứa nội dung B không hoàn chỉnh, mất bản A. Muốn giảm rủi ro thay thế snapshot, cần giao thức ghi file tạm, sync/replace phù hợp và backup, cùng kiểm soát nhiều writer.

### Bài 6 — `flush` và `fsync`

Giải thích ngắn sự khác nhau giữa `stream.flush()` và `os.fsync(stream.fileno())` trong Python.

**Đáp án:** `flush` đẩy buffer của lớp stream xuống tầng dưới; `fsync` yêu cầu OS đồng bộ dữ liệu/metadata cần thiết theo API filesystem. Không cơ chế nào là lời hứa chống mọi hỏng thiết bị; và nếu đang thay tên file, có thể còn vấn đề directory metadata.

### Bài 7 — Close có nghĩa an toàn tuyệt đối?

Một file được đóng đúng bằng `with`. Có thể kết luận file đã được backup và còn sau khi ổ bị phá hỏng không?

**Đáp án:** không. `with` quản lý vòng đời handle; backup và khả năng chịu lỗi thiết bị cần cơ chế riêng.

### Bài 8 — Atomic rename và durability

`os.replace(temp, target)` có thể giúp người đọc thấy file cũ hoặc file mới trong điều kiện phù hợp. Có tự bảo đảm file mới tồn tại sau mất điện không?

**Đáp án:** không thể suy chung như vậy. Atomicity của thao tác tên file và đồng bộ dữ liệu/metadata bền vững qua crash là các thuộc tính khác nhau, phụ thuộc OS/filesystem và bước sync.

### Bài 9 — Hai writer và lost update

Process A và B cùng đọc snapshot version 1. A ghi snapshot mới có phiếu A; B ghi snapshot mới có phiếu B, đều dùng file tạm rồi replace. Có thể mất phiếu nào?

**Đáp án:** có thể mất cập nhật của A nếu B thay snapshot bằng phiên bản không chứa A (hoặc ngược lại). Atomic replace không tự cung cấp optimistic concurrency control hoặc transaction nhiều writer.

### Bài 10 — Transaction nhiều file

Bạn phải cùng lúc thay `books.json` và `loans.json`. Hai lệnh replace riêng có đảm bảo crash giữa hai lần không để trạng thái lệch không?

**Đáp án:** không. Cần giao thức recovery/multi-file transaction riêng hoặc một DB có transaction phù hợp để bảo vệ invariant qua nhiều record.

### Bài 11 — Append-only log

Ứng dụng chỉ thêm các dòng JSON vào file. Sau crash, dòng cuối chỉ còn `{"seq":103,"event":`. Có nên parse mọi dòng như bản ghi đã commit không?

**Đáp án:** không. Cần framing/validation, ranh giới record hoàn tất và recovery policy. Có thể bỏ/sửa phần đuôi không hoàn chỉnh theo giao thức được thiết kế, nhưng không được tự ý áp quy tắc lên mọi log.

### Bài 12 — Snapshot và replay

Snapshot ghi trạng thái đến event sequence 100; log có các event 101–130. Khi restart, phải áp log từ đâu để không nhân đôi những event đã nằm trong snapshot?

**Đáp án:** thông thường từ **101** trở đi theo mốc được snapshot xác nhận, với cơ chế kiểm tra sequence, checksum và quy tắc replay phù hợp. Không replay mù 1–130 vào snapshot seq=100.

### Bài 13 — SQLite khác dict

Bạn tạo row `LN-001` trong SQLite rồi đóng kết nối. Sau đó chạy Python script khác trên cùng DB file và truy vấn theo `loan_id`. Cái gì tạo khả năng đọc lại?

**Đáp án:** dữ liệu được DB lưu vào storage có vòng đời phù hợp, row có khóa bền vững và DB có cơ chế đọc/transaction. Dict ở process trước không cần còn sống.

### Bài 14 — Context manager của sqlite3

```python
with sqlite3.connect("test.db") as conn:
    conn.execute("INSERT INTO ...")
```

Giả sử câu lệnh hợp lệ và connection có transaction thích hợp. Khi rời `with`, `conn` chắc chắn bị đóng không?

**Đáp án:** không. Context manager của `sqlite3.Connection` quản lý kết thúc transaction theo chế độ tương ứng, **không tự đóng connection**. Cần gọi `close` hoặc dùng `contextlib.closing` khi muốn đóng có cấu trúc. Đoạn SQL minh họa không chạy được vì thiếu bảng/cột; câu hỏi chỉ xét vòng đời context manager.

### Bài 15 — Parameter binding

Vì sao ví dụ dùng:

```python
conn.execute("SELECT * FROM loans WHERE loan_id = ?", (loan_id,))
```

thay vì ghép trực tiếp input vào SQL string?

**Đáp án:** parameter binding cho phép driver xử lý dữ liệu như **giá trị tham số**, giúp tránh SQL injection do nối chuỗi giá trị. Không thay thế kiểm tra quyền và validation, và không thể dùng placeholder thay thế mọi định danh bảng/cột.

### Bài 16 — Atomicity

Transaction giảm tồn kho rồi tạo phiếu. Nếu tạo phiếu thất bại trước commit, điều gì cần xảy ra?

**Đáp án:** rollback các thay đổi trong transaction theo DB contract để không giữ phần giảm tồn kho. Không được trả success khi chưa hoàn tất ranh giới nghiệp vụ.

### Bài 17 — Consistency

DB cho phép `available=-1` vì không có check/conditional update đúng. Có được nói “DB sẽ tự ngăn vì ACID có chữ C”?

**Đáp án:** không. Consistency đòi các invariant được **mô tả và bảo vệ** bằng schema, logic transaction và điều kiện phù hợp. DB không suy ra mọi quy tắc kinh doanh từ tên trường.

### Bài 18 — Isolation

Hai request cùng đọc `available=1` rồi đều tạo phiếu. Chỉ bọc mỗi request trong một transaction mặc định có chắc ngăn được mọi xung đột không?

**Đáp án:** không thể bảo đảm chung; còn phụ thuộc isolation level, loại truy vấn và cơ chế DB. Cần thao tác điều kiện/locking/constraint phù hợp và test tình huống cạnh tranh thực tế.

### Bài 19 — Durability

Một transaction được DB xác nhận theo chế độ sync bình thường. Có bảo đảm nó còn qua mọi sự cố kể cả toàn bộ vùng lưu trữ mất và không có backup không?

**Đáp án:** không. Durability được hiểu theo **mô hình lỗi và hợp đồng DB/OS/storage**. Disaster recovery thường cần bản sao/backup khác failure domain.

### Bài 20 — WAL

DB dùng write-ahead logging. Có được tự xóa file WAL đang hoạt động chỉ vì DB file chính đã tồn tại không?

**Đáp án:** không. WAL có thể chứa thông tin cần thiết cho recovery hoặc trạng thái chưa checkpoint. Dùng API/quy trình quản trị chính thức, không thao tác file phụ tùy tiện.

### Bài 21 — Commit response bị mất

Server đã gửi COMMIT tới DB nhưng connection reset trước khi server nhận kết quả. Có được kết luận chắc chắn commit thất bại không?

**Đáp án:** không. Có thể commit đã thành công hoặc chưa. Cần idempotency key, truy vấn trạng thái và xử lý kết quả không chắc chắn, không retry với một ý định nghiệp vụ mới mà không kiểm tra.

### Bài 22 — Idempotency

Client gửi lại yêu cầu mượn sách `REQ-202` vì timeout. Server nên tạo hai phiếu khác nhau chỉ vì đã nhận hai lần không?

**Đáp án:** không, nếu hợp đồng yêu cầu idempotent theo request key. Ghi nhận key/kết quả bằng transaction và ràng buộc chung để retry trả kết quả tương ứng mà không tạo tác dụng phụ trùng.

### Bài 23 — Cache có thể mất

Một cache chỉ giữ danh mục sách đọc từ DB. Khi cache hết hạn hoặc restart, ứng dụng đọc lại DB. Có cần cache phải bền vững như nguồn dữ liệu chính không?

**Đáp án:** không nhất thiết. Nếu cache có thể tái tạo, mất cache có thể chỉ ảnh hưởng hiệu năng. Nhưng cần xem sự cố stampede/tải DB và bảo vệ dữ liệu tạm nhạy cảm.

### Bài 24 — Hai nguồn sự thật

Ứng dụng vừa ghi tồn kho trong `stock.json` vừa ghi bảng `book_stock`, không có transaction chung. Vì sao nguy hiểm?

**Đáp án:** lỗi giữa hai thao tác hoặc writer cạnh tranh có thể khiến hai nơi phân kỳ. Cần chỉ định nguồn có thẩm quyền, phần nào là cache/copy và một giao thức đồng bộ/recovery phù hợp.

### Bài 25 — Container và writable layer

Ứng dụng ghi SQLite DB vào `/app/data/loans.db` bên trong writable layer của container A, rồi hệ thống xóa A và tạo container B mới từ image gốc. Có chắc B có dữ liệu cũ không?

**Đáp án:** không. Cần xác định vị trí ấy có nằm trên persistent volume/mount hoặc dịch vụ storage tách khỏi container không. Recreate khác với restart process bên trong cùng một container.

### Bài 26 — Volume

Ứng dụng chuyển DB sang một persistent volume rồi cho rằng “không cần backup nữa”. Lập luận sai ở đâu?

**Đáp án:** volume có thể bị xóa nhầm, corrupt, mất dữ liệu do lỗi thiết bị hoặc sự cố khu vực. Volume giải quyết một số ranh giới vòng đời container nhưng không thay thế backup/restore hoặc replication theo yêu cầu.

### Bài 27 — Hai DB server dùng chung volume

Hai container DB độc lập cùng mount một thư mục data, mỗi container tự cho mình là primary writer. Có an toàn chỉ vì chúng truy cập cùng volume không?

**Đáp án:** không. Cần giao thức cluster/lock/replication mà hệ DB hỗ trợ. Chia sẻ block/filesystem không tự tạo transaction concurrency an toàn giữa nhiều DB server.

### Bài 28 — Object metadata

Process upload báo cáo dưới key `reports/LN-001.pdf` rồi kết thúc, nhưng object key chỉ nằm trong biến local không được lưu. Object có thể vẫn tồn tại; vấn đề nghiệp vụ nào còn?

**Đáp án:** không còn cách đáng tin để tìm đúng báo cáo theo `loan_id` nếu không có metadata/index/quy ước tìm kiếm phù hợp. Persistence của bytes không tự tạo **khả năng tra cứu và liên kết định danh**.

### Bài 29 — Orphan object

Upload object thành công nhưng ghi row tham chiếu trong DB thất bại. Tình trạng nào có thể xảy ra?

**Đáp án:** orphan object không có record nghiệp vụ tham chiếu. Cần workflow cleanup/bù trừ hoặc trạng thái tạm + retry đối soát, không mặc định hai hệ hỗ trợ transaction chung.

### Bài 30 — Replica lag

Ứng dụng ghi một record vào primary, ngay sau đó đọc replica chưa kịp nhận thay đổi nên không thấy record. Có nhất thiết DB đã làm mất dữ liệu không?

**Đáp án:** không. Có thể là đọc dữ liệu stale do asynchronous replication. Phải biết consistency model và lựa chọn nơi đọc để đảm bảo read-your-writes khi cần.

### Bài 31 — Replication khác backup

Admin vô tình xóa bảng `loans` và thay đổi được replicate tới mọi node. Có ba replica thì có chắc phục hồi được bảng không?

**Đáp án:** không. Replication có thể đồng bộ lỗi logic; backup/version/history và restore plan phù hợp mới tạo đường quay lại trạng thái trước khi xóa.

### Bài 32 — Mất primary trước khi replica nhận write

Primary trả success cho một ghi nhưng replication bất đồng bộ chưa chuyển write ấy sang replica. Primary bị mất hoàn toàn. Điều gì có thể xảy ra?

**Đáp án:** khi failover sang replica, transaction vừa xác nhận có thể không còn ở replica nếu hợp đồng acknowledgment cho phép trường hợp ấy. Cần xét synchronous/quorum mode hoặc chiến lược giảm RPO theo yêu cầu.

### Bài 33 — Có backup nhưng không restore test

Nhóm vận hành thấy job backup mỗi đêm trả status SUCCESS. Có được kết luận chắc chắn sẽ khôi phục DB được trong một giờ không?

**Đáp án:** không. Cần restore drill, kiểm tra dữ liệu, khóa giải mã, version compatibility và đo thời gian phục hồi. Trạng thái backup job không chứng minh RTO.

### Bài 34 — Tính RPO

Hệ thống chỉ backup một lần mỗi 24 giờ; không có log hoặc replica để phục hồi những thay đổi mới hơn. Nếu lỗi xảy ra ngay trước backup tiếp theo, dữ liệu có thể mất của khoảng thời gian bao lâu?

**Đáp án:** gần 24 giờ thay đổi kể từ backup thành công gần nhất, trong giả định backup liên tục thành công đúng lịch. Nếu backup đã thất bại/trễ, mất mát còn có thể lớn hơn.

### Bài 35 — RTO

Bạn có backup đầy đủ nhưng cần 12 giờ để khôi phục dịch vụ; RTO được cam kết là 2 giờ. Hệ thống có đạt RTO không?

**Đáp án:** không. Dữ liệu có thể phục hồi nhưng **thời gian phục hồi** vượt mục tiêu. Cần cải thiện cơ sở hạ tầng, quy trình và thử nghiệm.

### Bài 36 — RPO khác RTO

Hãy phân loại:

- “Cho phép mất tối đa 5 phút thay đổi.”
- “Phải mở lại dịch vụ trong vòng 30 phút.”

**Đáp án:** câu đầu là mục tiêu **RPO**; câu sau là mục tiêu **RTO**.

### Bài 37 — Schema v1 → v2

Bản ghi cũ không có `borrowed_at`. Code mới truy cập `row["borrowed_at"]` mà không kiểm tra. Nguy cơ?

**Đáp án:** lỗi đọc record cũ; cần migration/backfill/default hoặc code đọc tương thích, cùng kế hoạch rollback nếu triển khai nhiều phiên bản.

### Bài 38 — Stable identifier

Một chương trình dùng `id(object)` của Python làm khóa phiếu mượn lưu vào DB để đọc ở process sau. Vì sao không phù hợp?

**Đáp án:** đó là định danh/địa chỉ object theo runtime/process, không phải khóa nghiệp vụ có tính ổn định xuyên restart. Dùng ID do DB hoặc cơ chế cấp phát bền vững hỗ trợ.

### Bài 39 — Retention khác cache TTL

Cache danh mục có TTL 10 phút, còn phiếu mượn phải lưu nhiều năm. Có nên để record trong DB tự xóa sau 10 phút để “đồng bộ TTL” không?

**Đáp án:** không. Cache và nguồn sự thật có vòng đời khác nhau; retention phải xuất phát từ yêu cầu nghiệp vụ/pháp lý, không sao chép TTL cache.

### Bài 40 — Xóa một record có đủ không?

Ứng dụng chạy `DELETE FROM loans ...` thành công. Có thể nói mọi backup và mọi exported file cũ chứa bản ghi đã được xóa cùng lúc không?

**Đáp án:** không. Backup/log/replica/cache/export có vòng đời riêng. Cần chính sách xử lý/xóa dữ liệu ở toàn bộ nơi lưu phù hợp với nghĩa vụ và hợp đồng.

### Bài 41 — Mã hóa và khóa

Nhóm backup dữ liệu đã mã hóa nhưng không backup/khôi phục được khóa giải mã hợp pháp. Backup có hữu ích không?

**Đáp án:** về mặt byte có thể vẫn tồn tại, nhưng **không đọc lại được nội dung** nếu không có khóa. Khóa cần có chính sách lưu giữ, quản lý quyền và phương án khôi phục an toàn.

### Bài 42 — Một kiểu benchmark không công bằng

Nhóm A đo một triệu lần ghi vào list RAM; nhóm B đo một triệu transaction có sync xuống DB. Kết luận “RAM bền hơn DB vì nhanh hơn” sai ở đâu?

**Đáp án:** benchmark so **hai mức độ bảo đảm khác nhau**. Tốc độ không chứng minh durability; phải so cùng yêu cầu và đo latency/throughput cùng failure model.

### Bài 43 — File báo cáo tạm

Một pipeline tạo file trung gian để chuyển đổi ảnh, và có thể tạo lại từ file nguồn. Có bắt buộc file trung gian phải nằm trên storage được backup nhiều năm không?

**Đáp án:** không. Nếu có thể tái tạo và hợp đồng cho phép, file tạm có thể nằm trên scratch/ephemeral storage; cần giới hạn dung lượng và dọn đúng lúc.

### Bài 44 — Process restart và crash test

Bạn chạy thử: ghi DB, thoát chương trình bình thường, mở lại và đọc được. Điều gì **chưa được chứng minh**?

**Đáp án:** chưa chứng minh chịu mất điện, lỗi storage, write contention, corruption, backup/restore hoặc mọi điều kiện crash. Test chỉ xác nhận một đường vòng đời có ý nghĩa.

### Bài 45 — Một lần ghi thành công nhưng HTTP response mất

API đã commit phiếu mượn và gửi response, nhưng kết nối TCP đứt. Client không thấy thành công. Điều gì cần thiết kế để tránh phiếu trùng nếu client thử lại?

**Hướng giải:** client dùng cùng idempotency key; server lưu và kiểm tra key/kết quả ở DB theo ranh giới transaction, có thể cung cấp API truy vấn theo request ID. Không chọn ID mới rồi tạo phiếu mới khi chưa xác minh.

### Bài 46 — Consistency khi khôi phục nhiều storage

DB backup từ 10:00, object storage snapshot từ 09:30. DB có row từ 09:45 trỏ tới object được upload 09:45. Sau restore, điều gì có thể sai?

**Đáp án:** DB trỏ tới object chưa tồn tại trong snapshot object storage. Cần phối hợp mốc nhất quán hoặc quy trình đối soát, tái tải/bù trừ theo thiết kế.

### Bài 47 — Chọn nơi lưu

Ghép ba loại dữ liệu với nơi lưu phù hợp:

- Kết quả tính trung gian có thể tái tạo ngay.
- Phiếu mượn cần transaction và tra cứu nhiều năm.
- Tệp ảnh bìa lớn và metadata tìm kiếm.

**Hướng giải:** kết quả tạm trong RAM/cache; phiếu mượn trong DB transactional; ảnh trong object/file storage phù hợp với metadata trong DB. Quyết định thực tế còn phụ thuộc quy mô và cơ chế backup.

### Bài 48 — Sự khác nhau giữa tồn tại và dùng được

File bytes của một bản ghi năm trước vẫn nằm trên SSD, nhưng ứng dụng mới đã bỏ decoder, mất schema và không có khóa giải mã. Có nên coi dữ liệu đã được bảo toàn đủ theo yêu cầu nghiệp vụ?

**Đáp án:** không. Dữ liệu tồn tại về mặt vật lý nhưng **không truy xuất/diễn giải hợp lệ**. Persistence có ích đòi định danh, schema, tương thích và quyền giải mã/đọc phù hợp.

### Bài 49 — Định nghĩa mức cam kết

Một API trả `202 Accepted` ngay khi request được đưa vào queue RAM; worker ghi DB sau. Có được nói 202 bảo đảm DB đã commit không?

**Đáp án:** không. `202 Accepted` thường chỉ cho biết request đã được chấp nhận để xử lý theo giao thức ứng dụng, không tự hứa commit. Nếu queue RAM có thể mất, cần nói rõ hợp đồng và cung cấp trạng thái theo ID hoặc dùng durable queue nếu nghiệp vụ yêu cầu.

### Bài 50 — Phân biệt bốn trường hợp

Hãy phân loại:

1. Chưa ghi DB, dữ liệu chỉ trong list RAM.
2. Đã commit DB theo cấu hình phù hợp, process restart đọc lại được.
3. DB còn nguyên nhưng service bị dừng.
4. DB đã bị xóa nhầm; có backup lịch sử và restore đã kiểm thử.

**Đáp án:** (1) trạng thái tạm, chưa persistent; (2) dữ liệu đã có cơ chế tồn tại qua restart theo hợp đồng; (3) durability có thể còn nhưng availability đang mất; (4) có đường recoverability nếu backup đủ và quy trình restore thành công.

## 33. Bảng kiểm khi phát triển hệ thống lưu trữ dữ liệu

| Câu hỏi | Điều cần xác định |
| --- | --- |
| Dữ liệu nào thực sự cần sống qua process restart? | Tách state tạm/cache với nguồn sự thật bền vững. |
| Sự cố nào nằm trong hợp đồng durability? | Restart process, OS crash, mất điện, disk/host/vùng hỏng? |
| Điểm ứng dụng được phép báo success ở đâu? | Sau write queue, flush, sync, DB commit hay replica ack? |
| Dữ liệu có định danh bền vững không? | ID/key/đường dẫn ổn định, không dùng pointer/row position. |
| Schema và encoding đã định nghĩa chưa? | Kiểu, trường bắt buộc, đơn vị, timezone, version. |
| Có đọc được dữ liệu cũ không? | Migration, backward compatibility, rollout/rollback. |
| File được ghi qua những buffer nào? | Biết `write`, `flush`, `fsync` và giới hạn phần cứng. |
| Có cần thay snapshot nguyên tử không? | File tạm + replace theo đúng OS/filesystem. |
| Có nhiều writer không? | Lock/version/transaction chống lost update. |
| Nghiệp vụ có thay đổi nhiều record không? | Transaction bảo vệ tất cả bước cần thiết. |
| DB isolation có đủ cho invariant không? | Kiểm tra concurrent requests, unique/check/conditional update. |
| Connection context manager có đóng connection không? | Đọc API; riêng `sqlite3.Connection` context manager không tự close. |
| Journal/WAL được quản lý đúng không? | Không tự xóa file phụ hoặc copy DB đang ghi sai cách. |
| Dữ liệu nằm trên volume nào? | Không nhầm container writable layer với persistent volume. |
| Có dùng nhiều hệ storage không? | Đối soát giao dịch liên hệ DB–object store–queue. |
| Có đọc replica không? | Chọn consistency model và xử lý replica lag. |
| Acknowledgment ghi có đòi nhiều bản sao không? | Xác định synchronous/asynchronous replication và RPO. |
| Có backup độc lập không? | Failure domain khác, bảo vệ quyền và version/history. |
| Đã thử restore chưa? | Kiểm tra dữ liệu, schema, ứng dụng và thời gian phục hồi. |
| RPO/RTO đã rõ chưa? | Mức mất dữ liệu và thời gian ngừng dịch vụ chấp nhận. |
| Có idempotency key cho retry không? | Không nhân đôi tác dụng phụ khi mất response sau commit. |
| Có giới hạn dung lượng, quota, queue không? | Tránh disk full, runaway log và backlog vô hạn. |
| Có retention/expiry/delete không? | Dữ liệu không được giữ vô hạn ngoài mục đích hợp lệ. |
| Có bản sao chứa dữ liệu cá nhân không? | Backup/cache/log/export nằm trong chính sách lưu giữ. |
| Có mã hóa và quản lý key an toàn không? | Không để backup không thể đọc vì mất key hoặc lộ key. |
| Có metrics ghi/commit/sync/backup không? | Quan sát lỗi và khả năng phục hồi trước khi sự cố xảy ra. |
| Có test restart/crash/concurrency không? | Không chỉ test một đường thoát bình thường. |
| Có tài liệu giới hạn bảo đảm không? | Không hứa “không bao giờ mất” nếu chưa có failure model rõ. |

## 34. Tổng kết

**Dữ liệu tạm thời** phục vụ một lần thực thi; **dữ liệu bền vững** có hợp đồng để tồn tại, được định danh, được tìm lại và được sử dụng qua những ranh giới vòng đời đã định. Hai loại dữ liệu thường phối hợp trong cùng một ứng dụng.

Những kết luận quan trọng:

1. **Biến, object và process không phải là kho dữ liệu nghiệp vụ dài hạn.** Một object còn reachable trong RAM không tự trở thành record sống qua restart. Cần một nơi lưu và cơ chế tra cứu bền vững.
2. **Serialization không phải persistence.** JSON, binary format hay schema quyết định cách biểu diễn, còn file/DB/storage và giao thức ghi/khôi phục quyết định khả năng lưu qua vòng đời.
3. **Một lệnh `write` không tự đồng nghĩa dữ liệu đã chịu được mất điện.** Runtime buffer, OS page cache, filesystem và thiết bị có các ranh giới riêng. `flush`, `fsync`, close và atomic rename/replace có những bảo đảm khác nhau.
4. **Ghi nguyên tử khác ghi bền vững và khác đồng bộ nhiều writer.** Thay file tạm giúp giảm rủi ro ghi dở theo điều kiện tương ứng, nhưng không tự chống lost update hay tạo transaction nhiều file.
5. **Database transaction bảo vệ những bất biến đã được thiết kế.** ACID giúp nhóm thao tác, quản lý đồng thời và cam kết dữ liệu theo mức bảo đảm, nhưng DB không tự suy mọi luật nghiệp vụ và không tự thay thế backup.
6. **Commit không chắc chắn khi mất kết nối là vấn đề phải thiết kế.** Timeout không chứng minh rollback; retry cần idempotency key, định danh và khả năng kiểm tra trạng thái để tránh tác dụng phụ trùng.
7. **Storage vượt khỏi vòng đời container/process mới có ý nghĩa persistence cho ứng dụng triển khai lại.** Volume và object store có hợp đồng riêng; mọi loại storage vẫn cần xem failure domain và khả năng xóa/hỏng.
8. **Replication, backup, durability, availability và recoverability không đồng nghĩa.** Nhiều replica có thể cùng nhận lệnh xóa nhầm; có backup nhưng không restore được vẫn chưa đáp ứng yêu cầu khôi phục.
9. **Dữ liệu sống lâu cần tiếp tục hiểu được và bảo vệ được.** Khóa bền vững, schema migration, timezone/đơn vị, quyền truy cập, encryption key, retention và chính sách xóa là một phần của thiết kế.
10. **Độ tin cậy phải được kiểm thử theo sự cố cụ thể.** Restart process chỉ là một phép thử; còn cần xem crash, concurrent writes, disk full, restore, replica lag, schema upgrade và các tình huống timeout.

Một chuỗi tư duy phù hợp:

```text
Yêu cầu nghiệp vụ
      |
      v
Dữ liệu nào cần giữ qua ranh giới nào?
      |
      v
Định danh + schema + nguồn dữ liệu có thẩm quyền
      |
      v
Giao thức ghi + transaction + điểm xác nhận thành công
      |
      v
Khôi phục sau lỗi + backup/replica theo failure model
      |
      v
Kiểm thử restart/crash/restore + theo dõi + retention
```

Khi quyết định lưu một thông tin, hãy hỏi năm câu: **“Nó còn cần tồn tại sau khi tiến trình dừng không? Điểm nào cho phép nói đã lưu thành công? Nếu ghi nửa chừng hoặc nhận timeout thì trạng thái nào là hợp lệ? Khi triển khai phiên bản mới hoặc mất một nơi lưu, ai và bằng cách nào đọc lại được? Khi hết thời hạn cần giữ, dữ liệu cùng các bản sao được xử lý ra sao?”**

Trả lời tường minh những câu hỏi này giúp chuyển từ tư duy “biến còn trong RAM” sang thiết kế dữ liệu có **vòng đời, định danh, tính đúng và khả năng phục hồi**, liên kết trực tiếp kiến thức lập trình, hệ điều hành, mạng và cơ sở dữ liệu.
