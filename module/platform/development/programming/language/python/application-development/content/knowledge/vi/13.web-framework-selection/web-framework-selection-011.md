# Kiểm chứng tải tệp, streaming hoặc WebSocket với giới hạn tài nguyên và vòng đời kết nối

> **Trọng tâm bài học:** Kiểm chứng đường dữ liệu và vòng đời tài nguyên của upload, streaming HTTP hoặc WebSocket trên đúng stack Python dự kiến triển khai. **Nguyên tắc cốt lõi:** Chỉ kết luận đạt khi có giới hạn đo được, chủ sở hữu tài nguyên rõ ràng và bằng chứng thu hồi cả ở đường thành công lẫn khi phiên bị ngắt.

## Mục tiêu học tập

- Phân biệt đọc toàn bộ body, spool có ngưỡng và tiêu thụ dữ liệu dần để xác định lớp cần giới hạn.
- Lập ngân sách byte, hàng đợi, số phiên và thời hạn dọn dẹp cho một đường đi cụ thể.
- Thiết kế vòng đời có chủ sở hữu và nhánh thu hồi khi vượt trần, timeout hoặc mất kết nối.
- Kiểm chứng xử lý dần, backpressure và cleanup bằng fixture hữu hạn cùng các bộ đếm phù hợp.
- Chuyển bằng chứng trên tuyến framework/server/proxy thành kết luận chọn stack, tách phần đã đạt khỏi phần chưa kiểm chứng.

## 1. Chọn đúng đường đi cần kiểm chứng

Một framework trả đúng JSON chưa chắc phù hợp với ứng dụng nhận tệp, xuất dữ liệu theo luồng hoặc giữ kết nối WebSocket lâu dài. Những đường đi này giữ bộ nhớ, tệp tạm, socket, kết nối cơ sở dữ liệu và tác vụ lâu hơn một request thông thường. Lựa chọn sai thường chỉ lộ ra khi người dùng tải chậm, đóng trình duyệt giữa chừng hoặc nhiều kết nối cùng tồn tại.

Trong phát triển ứng dụng Python, cần kiểm chứng **cả đường đi từ client đến tài nguyên bên trong ứng dụng**, không chỉ tên framework hay nhãn “async”. Mục tiêu của bài là xây dựng một phép thử nhỏ, có giới hạn, để trả lời ba câu hỏi:

- Dữ liệu có thực sự được xử lý dần, hay đã bị gom vào RAM hoặc đĩa trước đó?
- Khi đạt giới hạn hoặc mất kết nối, hệ thống có dừng việc không còn cần thiết và trả lại tài nguyên không?
- Các bảo đảm đó đến từ framework, máy chủ WSGI/ASGI, proxy hay mã ứng dụng, và đã được chứng minh bằng dấu hiệu nào?

Mọi phép thử dưới đây chỉ dành cho môi trường kiểm thử do nhóm kiểm soát, dùng tệp và thông điệp vô hại, số kết nối nhỏ và thời gian hữu hạn. Không dùng chúng để gây tải lên hệ thống bên ngoài.

Không nhất thiết xây đủ ba tính năng trong mỗi dự án. Hãy chọn đường đi mà sản phẩm thực sự cần, sau đó thêm các đường đi còn lại nếu đó là yêu cầu dự kiến có căn cứ.

| Đường đi | Ví dụ nghiệp vụ | Điều phải chứng minh |
| --- | --- | --- |
| Tải tệp lên | Nhận tài liệu phục vụ một công việc nội bộ | Chặn kích thước và số phần; không giữ toàn bộ tệp trong RAM; xóa dữ liệu dở dang |
| Streaming HTTP | Xuất báo cáo từng phần | Client nhận phần đầu trước khi tạo xong toàn bộ nội dung; client chậm không làm hàng đợi tăng vô hạn |
| WebSocket | Theo dõi trạng thái một công việc đang chạy | Giới hạn kết nối/thông điệp/hàng đợi; nhận biết kết nối chết; thu hồi tác vụ khi ngắt |

“Tải tệp” ở đây là upload. Nếu sản phẩm cần tải tệp xuống, hãy kiểm tra thêm đường đi streaming HTTP và cơ chế phục vụ tệp của máy chủ hoặc kho đối tượng.

### WSGI và ASGI thay đổi điều gì?

- WSGI có thể phục vụ response theo iterable, nhưng không có nghĩa mọi middleware hoặc proxy đều chuyển từng phần ngay. Một response dài cũng có thể chiếm worker hoặc luồng suốt thời gian đó, tùy mô hình máy chủ.
- WSGI chuẩn không định nghĩa WebSocket. Nếu một hệ thống WSGI cung cấp WebSocket bằng extension hoặc thành phần khác, phải đánh giá chính đường đi bổ sung ấy, không xem đó là bảo đảm của WSGI.
- ASGI có giao thức sự kiện cho HTTP và WebSocket. Điều này cho phép xử lý bất đồng bộ, nhưng không tự giới hạn RAM, kích thước thông điệp hay số kết nối.
- Gọi API đọc toàn bộ body trong một endpoint async vẫn có thể tạo một đối tượng lớn. Gọi thư viện đồng bộ chậm ngay trong event loop vẫn có thể trì hoãn các kết nối khác.

Đơn vị lựa chọn vì vậy là **framework + server + middleware + proxy + thư viện I/O + cấu hình triển khai**. Nếu chỉ thay framework còn những thành phần khác khác nhau, kết quả so sánh rất khó giải thích.

## 2. Vẽ vòng đời và đánh dấu chủ sở hữu tài nguyên

Trước khi viết mã, ghi rõ một request hoặc kết nối đi qua những trạng thái nào.

```mermaid
flowchart TD
    A["Nhận yêu cầu hoặc bắt tay"] --> B["Kiểm tra quyền và ngân sách phiên"]
    B -->|Không đạt| C["Từ chối trước khi mở nguồn"]
    B -->|Đạt| D["Mở sink, nguồn hoặc subscription có chủ sở hữu"]
    D --> E["Đọc hoặc gửi từng phần trong giới hạn"]
    E -->|Còn dữ liệu, phía nhận theo kịp| E
    E -->|Đạt trần hoặc timeout| F["Dừng producer và ghi nhận lý do"]
    E -->|Client ngắt| F
    E -->|Hoàn tất| G["Finalize upload hoặc kết thúc luồng hợp lệ"]
    F --> H["Abort phần dở, hủy và chờ tác vụ con"]
    G --> I["Đóng handle, trả pool và bỏ subscription"]
    H --> I
    I --> J["Đối chiếu bộ đếm về nền trước hạn cleanup"]
```

Sơ đồ là khung chung; chỉ mở những tài nguyên thực sự cần cho đường đi đã chọn. Nhánh từ chối trước khi mở nguồn không có nghĩa server hoặc parser chưa từng cấp phát bộ nhớ, nên vẫn cần kiểm tra giới hạn ở các lớp đó.

```text
Upload:
nhận header -> xác thực/chấp thuận -> đọc từng phần -> lưu tạm
            -> kiểm tra nghiệp vụ -> hoàn tất -> công bố tệp
                  \ lỗi, timeout, disconnect -> đóng + xóa phần dở dang

Streaming HTTP:
kiểm tra quyền + tham số -> mở nguồn -> gửi header -> gửi từng phần
                                            \ hết dữ liệu/lỗi/ngắt
                                               -> đóng nguồn + kết thúc tác vụ

WebSocket:
bắt tay -> xác thực/chấp thuận -> trao đổi có giới hạn
                               -> bắt đầu đóng -> thu hồi tác vụ -> đóng tài nguyên
```

Mỗi tài nguyên phải có một chủ sở hữu và một điểm thu hồi:

| Tài nguyên | Chủ sở hữu nên được chỉ rõ | Cách kết thúc cần kiểm chứng |
| --- | --- | --- |
| Tệp upload chưa hoàn tất | Handler hoặc dịch vụ lưu trữ | Đóng handle và xóa tệp tạm; hủy phiên upload dở dang nếu dùng kho từ xa |
| Cursor truy vấn xuất báo cáo | Bộ tạo luồng hoặc lớp truy cập dữ liệu | Đóng cursor và trả kết nối về pool khi hoàn tất hoặc bị hủy |
| Tác vụ gửi thông điệp WebSocket | Phạm vi kết nối | Hủy và chờ tác vụ kết thúc khi kết nối đóng |
| Hàng đợi gửi | Phiên hoặc nhóm nhận đã định danh | Giải phóng phần còn lại; không còn producer tiếp tục ghi |
| Subscription nguồn sự kiện | Phạm vi kết nối hoặc dịch vụ dùng chung | Bỏ đăng ký; giảm bộ đếm tham chiếu nếu dùng chung |

Không chỉ hỏi “có `finally` không?”. Cần kiểm chứng `finally` đó có được chạy trong đường đi thực tế hay không và thao tác dọn dẹp có hoàn tất được khi tác vụ đang bị hủy không.

Một số server báo mất kết nối bằng sự kiện nhận, một số đường đi cũng có thể làm thao tác gửi phát sinh lỗi. Đóng client không đảm bảo mọi generator hoặc truy vấn tự dừng tức thì. Hãy đo thời gian thu hồi trên đúng stack triển khai.

## 3. Định nghĩa ngân sách trước khi chạy thử

Giới hạn phải là con số có chủ đích, không phải “đủ lớn”. Ví dụ giả định cho một ứng dụng nội bộ:

| Hạng mục | Ngân sách ví dụ | Ý nghĩa |
| --- | --- | --- |
| Upload | Tối đa 1 tệp, 8 MiB mỗi tệp | Còn cần giới hạn tổng request, trường văn bản và phần multipart |
| Tổng body multipart | 9 MiB | Chừa phần header/phân cách; không thay thế giới hạn từng tệp |
| Upload đồng thời | 3 phiên được nhận xử lý trong toàn dịch vụ thử nghiệm | Cần xét lại khi tăng số process hoặc replica |
| Streaming | Chunk đầu ra mục tiêu 32 KiB, hàng đợi tối đa 2 chunk | Chỉ là một phần bộ nhớ, chưa gồm driver, server và proxy |
| WebSocket | 4 kết nối trong môi trường thử, 16 KiB mỗi thông điệp | Chặn ở server và kiểm tra hợp đồng ở ứng dụng |
| Hàng đợi gửi WebSocket | Tối đa 8 thông điệp, mỗi thông điệp không quá 16 KiB | Không để một client chậm tích lũy không giới hạn |
| Thời gian | Có timeout đọc/ghi không tiến triển và thời gian sống tối đa | Phân biệt với một timeout chung cho toàn request |
| Dọn dẹp | Tài nguyên do phiên sở hữu trở về mức nền trong 2 giây | Đây là tiêu chí thử nghiệm giả định, không phải bảo đảm sẵn của Python |

Các giá trị trên chỉ để minh họa cách lập hợp đồng. Với một phép thử cố ý nhận body nhỏ hơn giới hạn nghiệp vụ, có thể dùng ngưỡng 64 KiB và tệp vô hại 128 KiB để xác nhận từ chối mà không tạo tải đáng kể.

### Ước lượng bộ nhớ và dung lượng tạm

Một mô hình thô giúp phát hiện thiết kế bất hợp lý:

```text
RAM bổ sung ≈ C × (buffer đọc + buffer xử lý + hàng đợi đầu ra + trạng thái phiên)
              + cache/pool dùng chung + chi phí server/thư viện

Đĩa tạm tối đa ≈ số upload đang spool × dung lượng tối đa mỗi upload
                + phần dở dang chờ được thu hồi
```

Với một stream, hai chunk 32 KiB đang xếp hàng tương đương 64 KiB **payload hàng đợi**, không phải 64 KiB cho toàn kết nối. Nếu chunk đang xử lý hoặc đang gửi nằm ngoài hàng đợi, chúng chiếm thêm bộ nhớ. Sao chép, giải mã, nén và buffer socket cũng làm số đo thực khác công thức.

Nếu mỗi process có semaphore 3 upload và có 4 process, tổng mức nhận có thể thành 12. Semaphore trong bộ nhớ không phải hạn mức toàn cụm. Cần chốt giới hạn theo process, container hay toàn dịch vụ, rồi chọn điểm điều phối tương ứng.

Không dựa duy nhất vào một giới hạn ở proxy. Có thể có đường truy cập nội bộ bỏ qua proxy, và parser ứng dụng vẫn cần giới hạn số trường, số tệp hoặc kích thước phần. Ngược lại, chỉ chặn trong handler có thể là quá muộn nếu body đã được parse hoặc spool trước khi handler chạy.

## 4. Kiểm chứng upload: từ header đến nơi lưu cuối cùng

### 4.1 Đọc đường đi thật của body

Phân biệt ba hành vi dễ bị gọi chung là “streaming upload”:

1. **Đọc toàn bộ vào bộ nhớ:** hàm đọc body hoặc tệp trả về toàn bộ `bytes`.
2. **Spool có ngưỡng:** parser giữ dữ liệu nhỏ trong RAM rồi chuyển sang tệp tạm khi vượt ngưỡng.
3. **Tiêu thụ dần:** ứng dụng nhận từng phần khi client gửi và ghi hoặc xử lý có giới hạn.

Một đối tượng “file-like” không chứng minh parser chưa đọc hết request. Spool giúp giảm RAM nhưng vẫn có thể dùng hết đĩa tạm trước khi endpoint được gọi. Hãy kiểm tra tài liệu/cấu hình của phiên bản đã khóa và quan sát số byte, thời điểm handler bắt đầu, RAM và dung lượng tạm trong phép thử.

Các mốc hữu ích:

```text
u0: request đến ứng dụng
u1: header và quyền được chấp thuận
u2: ứng dụng nhận phần dữ liệu đầu tiên
u3: phần dữ liệu đầu tiên được ghi xuống đích
u4: body kết thúc
u5: kiểm tra thành công và tệp được công bố
u6: tài nguyên tạm được thu hồi
```

Nếu `u2` và `u3` chỉ xảy ra sau `u4`, có thể một lớp trước handler đã đệm toàn bộ body. Điều này không luôn sai, nhưng phải được tính vào ngân sách và yêu cầu sản phẩm.

### 4.2 Phân biệt các loại giới hạn

- `Content-Length` là gợi ý để từ chối sớm khi có giá trị hợp lệ vượt trần. Nó không thay thế việc đếm byte thực tế và có thể không xuất hiện.
- Giới hạn toàn request bao gồm multipart và trường văn bản; giới hạn tệp chỉ áp cho nội dung một tệp.
- Giới hạn số phần và kích thước header/trường cần nằm ở parser hoặc lớp trước parser, không chỉ ở vòng lặp đọc tệp.
- Ngưỡng spool là lựa chọn nơi lưu, không phải mức từ chối upload.
- Quota thư mục tạm, quota người dùng và hạn mức đồng thời là các hàng rào riêng.

Để kiểm chứng đường đếm byte độc lập với header, adapter thử nghiệm có thể bỏ `Content-Length` cho một body nhỏ nếu server hỗ trợ cách truyền đó. Không tự tạo framing HTTP sai hoặc header mâu thuẫn; việc ấy không cần thiết cho mục tiêu này.

### 4.3 Mẫu xử lý có giới hạn

Đoạn dưới mô tả trách nhiệm của lớp nghiệp vụ, **không phải API hoàn chỉnh của framework**. `parts` phải là nguồn async được tạo từ đường đọc thực sự có giới hạn; `sink` là adapter lưu tạm do ứng dụng kiểm soát.

```python
class UploadTooLarge(Exception):
    pass


async def copy_bounded(parts, sink, max_bytes):
    """Chỉ sao chép; bên gọi chịu trách nhiệm finalize hoặc abort sink."""
    total = 0
    async for block in parts:
        if not isinstance(block, bytes):
            raise TypeError("upload adapter must yield bytes")
        if len(block) > max_bytes - total:
            raise UploadTooLarge
        await sink.write(block)
        total += len(block)
    return total
```

Mẫu này đếm trước khi ghi block vượt trần. Tuy nhiên, block đã được adapter cấp phát trước đó. Nó không chặn được parser gom body hoặc đọc một block quá lớn trước vòng lặp. Hợp đồng adapter phải nêu cả kích thước block tối đa và cơ chế backpressure ở lớp dưới.

Phạm vi quản lý tài nguyên quanh hàm trên nên có ý nghĩa sau:

```text
mở tài nguyên tạm dưới tên do server sinh
try:
    sao chép có giới hạn
    kiểm tra tệp và quyền nghiệp vụ còn hiệu lực
    finalize thành công
    ghi nhận kết quả có thể công bố
finally:
    nếu chưa finalize: abort phần dở dang
    đóng handle và giải phóng suất xử lý
```

Không bắt mọi lỗi rồi trả HTTP 200. Hãy ánh xạ lỗi quá kích thước sang phản hồi từ chối nhất quán, thường là 413 đối với HTTP upload. Các lỗi vượt quota, quá nhiều phiên hoặc tệp không đúng hợp đồng cần mã lỗi và thông điệp riêng theo thiết kế API.

`finally` cũng không bảo vệ được khi process bị dừng cưỡng bức. Dữ liệu tạm nên có dấu thời gian, định danh phiên và chính sách thu gom phần bỏ lại. Không xóa chỉ dựa vào tên từ client hoặc tuổi tệp mà bỏ qua khả năng phiên vẫn đang hoạt động.

### 4.4 Giữ tệp chưa tin cậy ngoài vùng công bố

Tên tệp và `Content-Type` do client gửi không phải bằng chứng loại dữ liệu. Dùng tên lưu do server sinh; giữ tên hiển thị như metadata đã chuẩn hóa. Giới hạn quyền ghi, không ghép đường dẫn đích trực tiếp từ tên phía client, không tự thực thi nội dung tải lên.

Nếu nghiệp vụ yêu cầu kiểm tra định dạng, quét nội dung hoặc giải nén, coi đây là giai đoạn riêng có ngân sách CPU, RAM, thời gian và dung lượng đầu ra. Không công bố tệp trước khi các bước bắt buộc hoàn tất. Bài này chỉ dùng dữ liệu văn bản vô hại, không yêu cầu mẫu độc hại để chứng minh các cơ chế tài nguyên.

Với lưu trữ cục bộ, có thể dùng thao tác đổi tên phù hợp để công bố sau khi đã ghi và kiểm tra, nhưng tính nguyên tử phụ thuộc hệ thống tệp và việc nguồn/đích nằm cùng filesystem. Với kho đối tượng, thiết kế finalize/abort theo hợp đồng của dịch vụ; không coi đổi tên cục bộ là mô hình dùng được ở mọi nơi.

## 5. Kiểm chứng streaming HTTP: thấy phần đầu chưa đủ

### 5.1 Kiểm tra thời điểm và lượng dữ liệu được giữ

Một phép thử tốt quan sát đồng thời:

- Khi nào client nhận header và phần nội dung đầu tiên?
- Khi nào nguồn tạo phần nội dung cuối cùng?
- Producer đã tạo trước bao nhiêu phần so với consumer đã nhận?
- RAM và số kết nối nguồn có ổn định khi client đọc chậm không?

Gọi `yield` không bảo đảm mỗi lần tương ứng một gói mạng hoặc một lần đọc ở client. Server, TLS, HTTP, middleware nén và proxy có thể gộp các phần. Tiêu chí nên là **client nhận được dữ liệu có ích trước khi nguồn kết thúc**, không phải “mỗi chunk Python xuất hiện thành một chunk client”.

Cũng không thể kết luận client đã xử lý dữ liệu chỉ vì `await send(message)` hoàn tất. Điểm chờ thường phản ánh khả năng tiếp nhận của lớp giao tiếp phía dưới, không phải xác nhận nghiệp vụ từ người dùng cuối.

### 5.2 Backpressure phải đi ngược về nguồn

```text
nguồn dữ liệu -> producer -> hàng đợi có trần -> writer -> server/proxy -> client
                         <---- giảm tốc hoặc tạm dừng khi phía sau chậm ----
```

Nếu producer liên tục tạo tác vụ gửi mà không chờ, một client chậm vẫn có thể làm RAM tăng dù server hỗ trợ backpressure. Nếu dùng hàng đợi, cả **số phần tử** lẫn **kích thước phần tử** phải bị chặn. Hàng đợi 10 phần tử không an toàn nếu một phần tử có thể là toàn bộ báo cáo.

Với báo cáo đọc từ cơ sở dữ liệu, kiểm tra driver có fetch theo lô thật không. Một iterator bọc quanh kết quả đã `fetchall()` không giảm mức dùng RAM. Đừng giữ transaction hoặc kết nối pool suốt nhiều phút chỉ để chờ client nếu có thể tách xuất dữ liệu thành công việc nền rồi phục vụ kết quả đã tạo.

### 5.3 Đóng sớm phải dừng việc thừa

Ở đường thành công, generator đóng nguồn sau khi phát hết. Ở đường client bỏ cuộc, cần dừng producer, đóng cursor/tệp và trả kết nối pool. Tác vụ con không được “mồ côi” vì chỉ handler chính đã kết thúc.

Với triển khai async, dùng phạm vi tác vụ có quản lý hoặc cơ chế tương đương: khi một phía kết thúc, các tác vụ phụ thuộc bị hủy và được chờ kết thúc. Không nuốt tín hiệu hủy bằng một khối bắt ngoại lệ quá rộng rồi tiếp tục vòng lặp. Thao tác dọn dẹp phải hữu hạn; nếu cần bảo vệ một đoạn cleanup khỏi hủy, phạm vi đó phải ngắn và có timeout theo thư viện đang dùng.

### 5.4 Lỗi trước và sau khi gửi header khác nhau

Trước khi gửi header, ứng dụng còn có thể trả mã lỗi thông thường. Sau khi bắt đầu response thành công, không thể giả định sẽ đổi thành HTTP 500 hoặc thêm một JSON lỗi ở cuối nội dung tùy ý.

- Với tệp nhị phân, một luồng bị cắt phải được coi là chưa hoàn tất, không phải tệp hợp lệ.
- Với giao thức sự kiện hoặc bản ghi từng dòng, có thể định nghĩa bản ghi lỗi/kết thúc nếu giao thức cho phép và kết nối còn dùng được.
- Log kết thúc cần phân biệt hoàn tất, client ngắt, timeout và lỗi nguồn.

Nếu sản phẩm cần xác nhận “toàn bộ báo cáo đã hợp lệ”, hãy thiết kế dấu hoàn tất hoặc metadata/checksum phù hợp, thay vì chỉ dựa vào status đầu response. Không phải mọi streaming HTTP đều cần một giao thức tự chế.

## 6. Kiểm chứng WebSocket: mỗi kết nối là một phạm vi tài nguyên

Một kết nối mở không nhất thiết có hoạt động. Ngược lại, kết nối yên lặng vẫn có thể giữ một subscription, heartbeat, hàng đợi và xác thực đã hết hạn.

### 6.1 Chốt hợp đồng kết nối

Ghi rõ:

- Ai được mở kết nối? Xác thực thực hiện trước chấp thuận khi stack cho phép, hoặc phải có một giai đoạn xác thực rất ngắn, có trần, trước mọi dữ liệu riêng tư.
- Với client trình duyệt dùng cookie, kiểm tra chính sách `Origin` theo danh sách được phép. Không xem CORS HTTP thông thường là cơ chế bảo vệ đầy đủ cho WebSocket.
- Giới hạn kết nối theo người dùng, toàn dịch vụ và từng process là bao nhiêu?
- Kích thước tối đa tính cho thông điệp logic hay frame, trước hay sau giải nén? Server thường lắp ghép frame trước khi ứng dụng nhận thông điệp, nên giới hạn chỉ ở handler có thể quá muộn.
- Quyền hết hạn hoặc bị thu hồi trong một phiên dài thì xử lý thế nào?
- Client có được tiếp tục sau khi reconnect không? Nếu có, cần định danh sự kiện và quy tắc phát lại rõ ràng.

Không đặt token dài hạn vào URL hoặc log toàn bộ thông điệp. Kết nối phục hồi không tự bảo đảm exactly-once; nếu có retry cần định danh và xử lý trùng ở cấp nghiệp vụ.

### 6.2 Một người đọc, một người ghi có điều phối

Mẫu dễ kiểm soát là một vòng nhận và một vòng gửi cho mỗi kết nối, có hàng đợi gửi hữu hạn. Chi tiết đồng thời phải theo API framework; không mặc định nhiều tác vụ cùng gọi nhận trên một socket được hỗ trợ.

```text
reader: nhận -> kiểm tra kích thước/hợp đồng -> xử lý có giới hạn
producer: đăng ký nguồn -> đưa sự kiện vào hàng đợi hữu hạn
writer: lấy từ hàng đợi -> gửi có thời hạn
supervisor: một nhánh kết thúc -> dừng các nhánh còn lại -> cleanup
```

Khi hàng đợi đầy, chính sách phụ thuộc ý nghĩa dữ liệu:

| Loại thông điệp | Chính sách hợp lý |
| --- | --- |
| Trạng thái hiện tại, có thể thay thế bản cũ | Gộp thành trạng thái mới nhất theo khóa, nhưng vẫn giới hạn số khóa |
| Kết quả không được phép mất | Dừng nhận thêm hoặc chuyển sang cơ chế lưu bền và xác nhận |
| Cập nhật thời gian thực mà client không theo kịp | Đóng có kiểm soát và hướng dẫn đồng bộ lại theo hợp đồng |

Không âm thầm bỏ thông điệp tài chính hoặc kết quả công việc chỉ vì hàng đợi đã đầy. Cũng không mở hàng đợi vô hạn để né quyết định này.

### 6.3 Heartbeat, timeout và đóng kết nối

Phân biệt:

- Ping/pong ở lớp WebSocket nhằm phát hiện khả năng liên lạc; không chứng minh ứng dụng phía client đang xử lý sự kiện.
- Nhịp kiểm tra ở giao thức ứng dụng chỉ cần khi sản phẩm đòi hỏi xác nhận hoặc trạng thái riêng.
- Timeout không có thông điệp nghiệp vụ không đồng nghĩa socket hỏng. Một người chỉ xem trạng thái có thể im lặng hợp lệ.
- Proxy có idle timeout riêng. Cần đồng bộ heartbeat, thời gian chờ phản hồi và timeout proxy, không chỉ tăng mọi con số.

Khi đóng, ghi nhận lý do có kiểm soát, dừng producer, bỏ subscription, hủy/chờ tác vụ con và giải phóng suất kết nối. Mã đóng như 1000 cho kết thúc bình thường hoặc 1009 cho thông điệp quá lớn có ý nghĩa giao thức; mã ứng dụng riêng phải có tài liệu. Không đưa thông tin bí mật vào lý do đóng.

Đóng sạch không phải lúc nào cũng xảy ra trên mạng thật. Phép thử cần có cả client gửi đóng bình thường và client đơn giản ngừng hiện diện trong phạm vi mô phỏng cục bộ được kiểm soát.

## 7. Thiết kế phép thử nhỏ, vô hại và có thể lặp lại

Để so sánh hai framework, dùng cùng hợp đồng endpoint, nguồn dữ liệu giả, giới hạn, server mục tiêu và số process. Chốt phiên bản phụ thuộc và cấu hình vào kết quả thử nghiệm. Không lấy kết quả của bộ development server để khẳng định hành vi production.

### Fixture không cần dữ liệu thật

```python
BLOCK = b"fixture-only\n" * 256


def inert_payload(total_bytes):
    """Sinh tối đa total_bytes byte, không cấp phát cả tệp trong một lần."""
    remaining = total_bytes
    while remaining:
        block = BLOCK[:min(remaining, len(BLOCK))]
        yield block
        remaining -= len(block)
```

Hàm này chỉ sinh dữ liệu thử, không gửi request và không tạo tệp. Bên gọi phải dùng số byte dương nhỏ, hữu hạn. Có thể dùng 32 KiB cho ca hợp lệ và 128 KiB với endpoint thử có trần 64 KiB cho ca từ chối. Không cần tệp nén, nội dung đặc biệt hoặc khối dữ liệu khổng lồ.

Nguồn streaming giả có thể tạo 6 bản ghi có số thứ tự, chờ một khoảng ngắn hữu hạn giữa các bản ghi rồi kết thúc. Client thử đọc từng phần và đóng sau khi nhận bản ghi thứ hai. WebSocket thử chỉ cần vài thông điệp văn bản có kích thước đã biết. Các thao tác này đủ để quan sát vòng đời mà không phải tạo tình huống tấn công.

### Ma trận kiểm chứng

| Ca | Thiết lập có giới hạn | Kết quả mong đợi | Bằng chứng cần giữ |
| --- | --- | --- | --- |
| Upload hợp lệ | 1 tệp văn bản nhỏ | Byte nhận/lưu khớp; chỉ công bố sau kiểm tra | Bộ đếm byte, định danh tệp thử, số handle/tệp tạm |
| Upload vượt trần thử | 128 KiB, trần riêng 64 KiB | Từ chối có kiểm soát; không công bố phần dở | Lý do từ chối, mức byte quan sát, tệp tạm được xóa |
| Upload bị hủy | Client dừng giữa tệp nhỏ | Dừng ghi; giải phóng suất và sink | Thời gian abort, số phiên hoạt động trở về nền |
| Stream bình thường | 6 bản ghi tạo dần | Bản ghi đầu đến trước khi tạo xong bản cuối | Mốc thời gian phía nguồn và client |
| Stream client chậm | 1 client đọc chậm trong thời gian định trước | Không vượt trần hàng đợi; nguồn giảm tốc | Độ sâu hàng đợi, số phần tạo trước, RAM |
| Stream đóng sớm | Đóng sau bản ghi thứ hai | Producer dừng; cursor/tệp được đóng | Bộ đếm active producer, pool checkout, thời gian cleanup |
| WebSocket bình thường | Mở, trao đổi vài thông điệp, đóng | Phản hồi đúng hợp đồng; không còn subscription | Log vòng đời, số tác vụ/phiên |
| WebSocket chạm giới hạn | Một thông điệp vượt trần nhỏ trong môi trường thử | Từ chối/đóng đúng chính sách, không giữ payload | Mã/lý do đóng, bộ nhớ, không có lỗi dây chuyền |
| WebSocket phía nhận chậm | 1 client, producer hữu hạn | Gộp/chặn/đóng theo chính sách đã chọn | Trần hàng đợi và số thông điệp bị gộp nếu có |
| Ngừng dịch vụ có kiểm soát | Một phiên thử của đường đi được chọn | Ngừng nhận mới; hoàn tất hoặc hủy trong grace period | Không còn tài nguyên bỏ quên sau khi process kết thúc |

Có thể chọn các dòng liên quan thay vì triển khai đủ cả ba tính năng. Với đường đi được chọn, tối thiểu cần ca thành công, chạm giới hạn, client bỏ cuộc và dọn dẹp.

Mỗi ca có thời hạn kết thúc, chỉ một vài kết nối và điều kiện dừng ngay khi CPU, RAM hoặc đĩa chạm ngân sách thử nghiệm. Không dùng số lượng request không giới hạn, vòng reconnect vô tận hoặc mục tiêu production để kiểm tra bảng này.

## 8. Dụng cụ đo phải phản ánh đúng điều cần chứng minh

### Tối thiểu cần quan sát

- Số upload/stream/WebSocket đang hoạt động, có nhãn loại kết thúc.
- Số byte vào/ra tại ranh giới ứng dụng, không giả định bằng số byte trên dây.
- Độ sâu và số byte hàng đợi, giá trị cao nhất trong ca thử.
- Số tệp tạm, dung lượng tạm và số file descriptor thuộc tiến trình.
- Số kết nối DB đang checkout và số tác vụ thuộc phiên.
- Thời gian đến phần dữ liệu đầu tiên, thời gian cleanup sau khi client đóng.
- Mức bộ nhớ tiến trình/container và dấu hiệu event loop bị trễ nếu dùng async.

Không tạo nhãn metric có cardinality không giới hạn bằng tên tệp, mã người dùng hoặc ID kết nối. Dùng ID tương quan ở log có kiểm soát truy cập; metric dùng nhóm hữu hạn như loại endpoint, kết quả và nguyên nhân kết thúc. Log không được chứa token, nội dung tệp hoặc toàn bộ thông điệp người dùng.

### RAM không giảm ngay chưa chắc là rò rỉ

RSS có thể giữ mức cao do bộ cấp phát hoặc pool giữ vùng nhớ để tái sử dụng. Đừng đặt tiêu chí duy nhất là “RSS phải bằng đúng trước thử”. Hãy kiểm tra các tài nguyên sở hữu được:

```text
sau cleanup:
active_uploads / active_streams / active_connections = mức nền
open temporary handles = mức nền
temporary artifacts của ca thử = 0
checked-out DB connections = mức nền
session tasks và subscriptions = mức nền
```

Chạy lại một số ít chu kỳ có giới hạn, so với đường nền đã warm-up. RAM phải nằm trong ngân sách và không tăng đều không giải thích được qua các chu kỳ. Nếu công cụ chỉ theo dõi cấp phát Python, nó có thể bỏ sót buffer native hoặc bộ nhớ thư viện C; cần ghép với số đo tiến trình/container.

### Kiểm tra cả trực tiếp và qua tuyến triển khai

Một lượt gọi thẳng vào server cho biết hành vi tầng ứng dụng. Một lượt qua proxy dùng trong triển khai cho biết hành vi người dùng thực sự thấy. Nếu chỉ qua proxy bị đệm, không sửa generator mù quáng. Hãy định vị lớp đệm, middleware nén, giới hạn body hoặc idle timeout tương ứng.

Dữ liệu đo nên ghi tên đường đi, phiên bản, cấu hình buffering, số worker, kích thước fixture và giới hạn. Không so một bên chạy 1 worker với bên kia 4 worker rồi quy chênh lệch cho framework.

## 9. Mẫu hợp đồng adapter và cách đọc bằng chứng

Phần này là khung thiết kế hợp đồng, không phải mã kiểm thử có thể chạy nguyên xi trên mọi framework.

### Dữ kiện cho hợp đồng

Nhóm đang lựa chọn stack Python cho một trong hai nhu cầu:

- A: upload tài liệu nhỏ để xử lý sau; chỉ thử đường upload.
- B: theo dõi một công việc bằng dữ liệu tăng dần; chọn streaming HTTP nếu chỉ cần server gửi, hoặc WebSocket nếu thực sự cần trao đổi hai chiều.

Dùng fixture vô hại. Với A, trần endpoint thử là 64 KiB, một ca 32 KiB và một ca 128 KiB. Với B, nguồn giả chỉ tạo 6 bản ghi và tối đa 2 kết nối đồng thời. Mọi ca phải tự kết thúc trong 10 giây; lấy mức nền sau warm-up. Đây là dữ kiện riêng của khung minh họa, không phải cấu hình khuyến nghị cho production.

Hợp đồng adapter cho framework được chọn cần trả lời:

1. Lớp nào chặn kích thước trước khi cấp phát hoặc parse quá nhiều? Lớp nào đếm byte thực?
2. Tài nguyên nào do từng phiên sở hữu và ai đóng chúng?
3. Dấu hiệu nào chứng minh có xử lý dần, không chỉ đổi tên một API thành “stream”?
4. Sau client đóng, bộ đếm nào phải về mức nền và trong bao lâu?
5. Điều gì thay đổi nếu chạy nhiều process hoặc đặt thêm proxy?

Có thể biểu diễn một ca bằng hợp đồng sau:

```text
GIVEN: stack đã warm-up, không có phiên thử còn sót
WHEN: client gửi fixture hoặc đọc stream theo nhịp đã định
THEN:
  kết quả đúng hợp đồng nghiệp vụ
  số byte/hàng đợi không vượt ngân sách tại ranh giới đã xác định
  tài nguyên sở hữu được trở về mức nền trước hạn cleanup
  ca thử kết thúc trước 10 giây
FINALLY:
  đóng client, hủy/chờ các tác vụ thử, xóa fixture do ca này tạo
```

### Cách đọc bằng chứng

- Với A, ca 32 KiB thành công không chứng minh giới hạn. Cần ca 128 KiB bị từ chối và không để lại tệp công bố hoặc tệp tạm. Xác nhận cả giới hạn parser/server và bộ đếm ở ứng dụng, thay vì chỉ kiểm tra response 413.
- Với B, client nhận bản ghi đầu trước khi producer tạo bản ghi thứ sáu là bằng chứng thời gian quan trọng. Thêm client đọc chậm để kiểm tra hàng đợi, rồi đóng sớm để kiểm tra producer và nguồn được thu hồi.
- Nếu dùng WebSocket, số kết nối về nền nhưng subscription còn tồn tại vẫn là thất bại. Nếu dùng streaming truy vấn, response đã kết thúc nhưng DB pool chưa được trả cũng là thất bại.
- Hạn mức process không tự biến thành hạn mức toàn dịch vụ. Proxy có thể thay đổi buffering và timeout, vì vậy cần ghi rõ tuyến thử.
- Nếu không quan sát được một lớp, đánh dấu “chưa kiểm chứng”, không viết “đạt” dựa trên suy đoán.

## 10. Chuyển kết quả thành quyết định chọn framework

Không cần chọn bên có nhiều tính năng nhất. Ưu tiên bên đáp ứng được yêu cầu tài nguyên và vòng đời với ít cơ chế đặc biệt, dễ kiểm thử và dễ vận hành hơn.

| Tiêu chí | Đạt khi | Dấu hiệu cần cân nhắc loại hoặc đổi thiết kế |
| --- | --- | --- |
| Đọc/lưu upload | Có giới hạn trước và trong xử lý; cleanup rõ | Chỉ giới hạn sau khi toàn body đã vào RAM/đĩa ngoài ngân sách |
| Streaming | Có dữ liệu sớm, backpressure hữu hiệu | RAM tăng theo toàn bộ kết quả hoặc số byte chưa được client nhận |
| Ngắt kết nối | Producer, tệp, cursor và tác vụ được thu hồi trong hạn | Chỉ socket đóng còn tài nguyên tiếp tục sống |
| WebSocket | Có trần payload, phiên, hàng đợi và chính sách đóng | Kết nối mở không giới hạn; không định nghĩa phía nhận chậm |
| Đồng thời | Phân biệt I/O async, I/O chặn và công việc CPU | Endpoint async nhưng event loop bị việc chặn giữ lâu |
| Triển khai | Hành vi được xác nhận trên tuyến server/proxy mục tiêu | Chỉ chạy thử in-process hoặc development server |
| Vận hành | Có metric, log kết thúc và quy trình thu hồi phần dở | Phụ thuộc restart định kỳ để xóa tài nguyên còn sót |

Ghi kết luận bằng bằng chứng thay vì khẩu hiệu. Ví dụ: “Đường upload đạt với fixture và mức đồng thời đã thử; giới hạn tổng body nằm ở proxy và parser; chưa kiểm chứng quota toàn cụm” hữu ích hơn “framework hỗ trợ upload tốt”. Không suy rộng phép thử chức năng nhỏ thành kết luận chịu tải cho hàng nghìn kết nối.

Đôi khi quyết định tốt nhất là đổi kiến trúc thay vì đổi framework: chuyển upload trực tiếp vào kho đối tượng có phiên được cấp quyền, xuất báo cáo bằng tác vụ nền, hoặc dùng streaming một chiều thay cho WebSocket. Các lựa chọn ấy vẫn cần kiểm tra quyền, thời hạn, quota và dọn dữ liệu dở dang, nhưng có thể giảm đáng kể thời gian giữ worker và kết nối DB.

Một bản kiểm chứng hoàn tất phải trả lời được: **dữ liệu đang ở đâu, ai đang giữ nó, mức trần là bao nhiêu và ai thu hồi khi người dùng rời đi**. Đó mới là cơ sở chọn stack Python cho ứng dụng có vòng đời kết nối dài.

## Sản phẩm mẫu: bộ kiểm chứng vòng đời upload cục bộ

### Kịch bản và đầu ra

Một nhóm cân nhắc hai framework cho dịch vụ nhận tài liệu. Trước khi nối adapter HTTP, nhóm chốt một hợp đồng nghiệp vụ có thể chạy độc lập: trần 64 KiB, block tối đa 4 KiB, một phiên tại một thời điểm và thư mục tạm riêng. Ba fixture chỉ chứa byte chữ `x`: nhận đủ 32 KiB, từ chối nguồn 128 KiB và nguồn 32 KiB báo mất kết nối sau 8 KiB. Không fixture nào mở socket hoặc gửi tới dịch vụ khác.

Sản phẩm là chương trình thư viện chuẩn Python 3.11 trở lên dưới đây. Lưu thành `verify_upload_lifecycle.py`, chạy bằng `python verify_upload_lifecycle.py` trong thư mục thử do nhóm kiểm soát. Chương trình tạo thư mục tạm, thực hiện từng ca với thời hạn 2 giây, kiểm tra sản phẩm công bố và phần dở dang, in báo cáo JSON rồi xóa toàn bộ thư mục thử. Các lệnh này dành cho người học; kết quả minh họa bên dưới không phải bằng chứng đã chạy trên một framework cụ thể.

```python
import asyncio
import json
import tempfile
from contextlib import aclosing
from pathlib import Path
from uuid import uuid4

LIMIT = 64 * 1024
BLOCK_LIMIT = 4 * 1024


class UploadTooLarge(ValueError):
    pass


class ClientLeft(ConnectionError):
    pass


async def fixture(total_bytes, leave_after=None):
    if not 0 < total_bytes <= 128 * 1024:
        raise ValueError("fixture size outside this demo budget")
    sent = 0
    while sent < total_bytes:
        if leave_after is not None and sent >= leave_after:
            raise ClientLeft("fixture disconnected")
        block = b"x" * min(BLOCK_LIMIT, total_bytes - sent)
        yield block
        sent += len(block)
        await asyncio.sleep(0)


async def receive_upload(root, parts, state):
    pending = None
    published = False
    total = 0
    state["active"] += 1
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=root / "pending", delete=False
        ) as sink:
            pending = Path(sink.name)
            async with aclosing(parts):
                async for block in parts:
                    if not isinstance(block, bytes) or len(block) > BLOCK_LIMIT:
                        raise ValueError("adapter block contract violated")
                    if len(block) > LIMIT - total:
                        raise UploadTooLarge("upload limit reached")
                    sink.write(block)
                    total += len(block)
            sink.flush()
        # Chỉ công bố sau khi nguồn kết thúc bình thường và handle đã đóng.
        target = root / "published" / f"{uuid4().hex}.txt"
        pending.replace(target)
        published = True
        return {"outcome": "ok", "bytes": total}
    finally:
        try:
            if pending is not None and not published:
                pending.unlink(missing_ok=True)
        finally:
            state["active"] -= 1


async def main():
    cases = [
        ("valid", 32 * 1024, None, "ok"),
        ("over_limit", 128 * 1024, None, "too_large"),
        ("disconnect", 32 * 1024, 8 * 1024, "client_left"),
    ]
    rows = []
    with tempfile.TemporaryDirectory(prefix="upload-lifecycle-") as folder:
        root = Path(folder)
        (root / "pending").mkdir()
        (root / "published").mkdir()
        state = {"active": 0}
        for name, size, leave_after, expected in cases:
            before = set((root / "published").iterdir())
            try:
                async with asyncio.timeout(2):
                    result = await receive_upload(
                        root, fixture(size, leave_after), state
                    )
            except UploadTooLarge:
                result = {"outcome": "too_large"}
            except ClientLeft:
                result = {"outcome": "client_left"}
            after = set((root / "published").iterdir())
            pending_count = len(list((root / "pending").iterdir()))
            assert result["outcome"] == expected
            assert state["active"] == 0 and pending_count == 0
            new_files = after - before
            assert len(new_files) == (1 if expected == "ok" else 0)
            if expected == "ok":
                assert next(iter(new_files)).stat().st_size == size
            rows.append({
                "case": name,
                **result,
                "active": state["active"],
                "pending": pending_count,
                "published_delta": len(new_files),
            })
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
```

Báo cáo mong đợi có ba bản ghi sau, không chứa đường dẫn tạm hoặc nội dung người dùng:

```json
[
  {"case": "valid", "outcome": "ok", "bytes": 32768, "active": 0, "pending": 0, "published_delta": 1},
  {"case": "over_limit", "outcome": "too_large", "active": 0, "pending": 0, "published_delta": 0},
  {"case": "disconnect", "outcome": "client_left", "active": 0, "pending": 0, "published_delta": 0}
]
```

### Phân tích thiết kế và nhánh ngoại lệ

1. **Giới hạn tại ranh giới nhận block:** kiểm tra `LIMIT - total` trước khi ghi nên block vượt trần không được ghi xuống đích. `BLOCK_LIMIT` giới hạn hợp đồng adapter, nhưng kiểm tra sau khi nhận block không thể thu hồi cấp phát đã xảy ra ở parser; lớp đó vẫn phải được kiểm chứng riêng.
2. **Công bố tách khỏi nhận dữ liệu:** tên do server sinh, hai thư mục thuộc cùng vùng tạm thử nghiệm, handle đóng trước khi đổi tên. Người sử dụng chỉ xem thư mục `published`; tệp dở dang không được coi là kết quả. Đây là công bố cục bộ, không tuyên bố bảo đảm độ bền khi mất điện hoặc thay thế giao thức finalize của kho đối tượng.
3. **Vòng đời có chủ sở hữu:** `receive_upload` sở hữu handle và tệp dở; `aclosing` đóng async generator; `finally` xóa phần chưa công bố và giảm số handler đang hoạt động. Kiểm tra cả `active` lẫn `pending` tránh kết luận sai chỉ vì handler đã kết thúc.
4. **Bằng chứng hữu hạn, không tạo tải:** ba ca chạy tuần tự, fixture tối đa 128 KiB và có thời hạn. `assert` chỉ là kiểm tra của demo, không phải cơ chế áp giới hạn trong production; các nhánh `raise` mới thực thi hợp đồng byte. Không dùng chế độ bỏ qua assertion khi muốn kiểm chứng đầu ra demo.

Ở nhánh vượt 64 KiB, `UploadTooLarge` đi qua cleanup rồi mới được ánh xạ thành kết quả từ chối. Ở nhánh nguồn báo mất kết nối sau 8 KiB, `ClientLeft` cũng không đi đến công bố. `TimeoutError` hoặc lỗi đĩa không bị đổi thành “đạt”; chương trình dừng để người kiểm thử điều tra. Việc xóa tệp cũng có thể lỗi và phải được xem là thất bại dọn dẹp, không chỉ giảm bộ đếm rồi bỏ qua.

Giới hạn của sản phẩm mẫu rất quan trọng: tín hiệu `ClientLeft` là fixture, **không chứng minh server thực đã phát hiện disconnect**; thời hạn `asyncio.timeout` không ngắt được một thao tác đồng bộ đang chặn event loop. I/O tệp đồng bộ chỉ phù hợp quy mô nhỏ của demo này; adapter triển khai phải chọn cơ chế I/O không làm nghẽn vòng lặp và kiểm chứng lại cleanup/cancellation. Khi ghép framework, giữ nguyên tiêu chí đầu ra nhưng thay nguồn fixture bằng adapter chính thức, thêm ánh xạ HTTP, xác thực, giới hạn parser/server/proxy và phép đo tài nguyên thực. Chỉ lúc đó mới ghi kết luận về toàn stack.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Thấy `UploadFile` hoặc đối tượng file-like rồi ghi “không gom body” | Parser có thể đã spool toàn bộ trước handler; đĩa tạm tăng ngoài dự tính | Ghi mốc handler bắt đầu và byte đến sink, kiểm tra ngưỡng spool cùng giới hạn tổng body/số phần của đúng parser; không dùng tên kiểu dữ liệu làm bằng chứng |
| Chỉ kiểm tra `Content-Length` hoặc chỉ đặt ngưỡng spool | Header có thể vắng; spool chỉ đổi nơi lưu chứ không từ chối byte vượt trần | Từ chối sớm khi header hợp lệ vượt trần, đồng thời đếm byte thực trước ghi và áp trần ở lớp đọc/parser |
| Gọi `yield` rồi kết luận client luôn thấy từng chunk | Proxy hoặc middleware có thể đệm; client thấy phần đầu quá muộn | Đối chiếu mốc tạo dữ liệu và mốc client nhận trên cả tuyến trực tiếp lẫn qua proxy; dùng dữ liệu có ích đến trước khi nguồn kết thúc làm tiêu chí |
| Để producer tạo tác vụ gửi không chờ hoặc chỉ giới hạn số phần tử | Số tác vụ hoặc byte mỗi phần tử không bị chặn; client chậm làm tăng RAM | Giới hạn số phần tử và byte/phần tử, chờ consumer hoặc áp chính sách gộp/đóng; đo mức đỉnh hàng đợi và số tác vụ |
| Socket đóng nhưng cursor hoặc subscription vẫn tồn tại | Chỉ đóng handler chính, không hủy/chờ tác vụ phụ thuộc hoặc bỏ đăng ký | Đặt tài nguyên trong phạm vi phiên, có supervisor; kiểm tra pool checkout, subscription, tệp tạm và tác vụ về nền trước hạn cleanup |
| Đặt semaphore 3 trong mỗi process rồi tuyên bố toàn dịch vụ chỉ có 3 phiên | Mỗi process có bộ đếm riêng; tăng worker làm nhân hạn mức | Ghi rõ phạm vi, tính tổng khả dĩ theo worker/replica và dùng điều phối dùng chung nếu cần trần toàn dịch vụ |
| Sau khi gửi header 200 mới cố trả JSON lỗi với status 500 | Status thành công đã bắt đầu; client có thể hiểu nội dung bị cắt là kết quả đầy đủ | Kiểm tra quyền/tham số trước header; sau đó dùng quy ước kết thúc/lỗi của định dạng hoặc đóng luồng và đánh dấu kết quả chưa hoàn tất |

## Bài thực hành

Các bài độc lập, chỉ dùng dữ liệu giả và mô hình cục bộ. Không cần tạo tải hoặc truy cập dịch vụ bên ngoài.

1. **Tính ngân sách tại một ranh giới.** Một process thử có tối đa 3 upload, mỗi tệp không quá 64 KiB; giả định chỉ payload tệp chiếm đĩa và không có phần dở tồn lưu. Một ca streaming khác, độc lập, có 2 phiên; mỗi phiên có hàng đợi tối đa 2 chunk, mỗi chunk tối đa 32 KiB, cộng thêm 1 chunk đang gửi nằm ngoài hàng đợi. Tính trần payload đĩa upload và trần payload RAM streaming. Nêu ít nhất hai chi phí chưa có trong hai con số này; không cộng ngân sách của hai ca độc lập thành một kết quả.
2. **Xử lý biên upload.** Hợp đồng adapter chỉ nhận một body văn bản không có `Content-Length`, trần 64 KiB, block tối đa 16 KiB. Xét ba ca riêng: bốn block 16 KiB rồi kết thúc; bốn block 16 KiB rồi thêm block 1 KiB; một block 16 KiB rồi nguồn chờ quá thời hạn đọc đã cấu hình. Viết bảng gồm kết quả, số byte tối đa được ghi trước cleanup, có được công bố không và tài nguyên phải thu hồi. Chỉ dùng chuỗi block giả trong bộ nhớ, không tạo framing HTTP đặc biệt.
3. **Đọc bằng chứng streaming.** Hai ca đo độc lập cùng có nền pool checkout bằng 0. Ca bình thường: client nhận bản ghi đầu ở giây 0,15; nguồn tạo xong bản ghi cuối ở giây 0,80. Ca đóng sớm: client đóng ở giây 0,25; producer dừng ở giây 0,30 nhưng pool checkout vẫn bằng 1 ở giây 2,30. Hạn cleanup là 2 giây sau khi client đóng. Chỉ có log gọi `yield`, không có số đo độ sâu/byte hàng đợi khi client chậm. Phân loại ba nhận định thành đạt, không đạt hoặc chưa kiểm chứng: dữ liệu hữu ích đến sớm; cleanup đúng hạn; backpressure giữ hàng đợi trong trần. Nêu phép đo bổ sung cần thiết.
4. **Thiết kế hợp đồng WebSocket.** Dịch vụ thử có 2 process, yêu cầu trần toàn dịch vụ 6 kết nối. Thông điệp logic vào và ra đều không quá 4 KiB; mỗi kết nối có hàng đợi gửi tối đa 3 thông điệp, nguồn chỉ phát trạng thái mới nhất của một công việc. Client có thể đọc chậm, quyền có thể bị thu hồi. Viết một bảng quyết định gồm: cấp suất kết nối, vị trí giới hạn thông điệp, xử lý hàng đợi đầy, xử lý thu hồi quyền và cleanup khi mất kết nối. Tính trần payload hàng đợi của 6 phiên; giải thích vì sao semaphore 4 ở mỗi process không đáp ứng trần 6. Chỉ đề xuất phép kiểm chứng với tối đa 2 client cục bộ, không cần mở đủ 6 phiên để chứng minh logic điều phối.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

1. **Đĩa upload: 3 × 64 = 192 KiB payload. RAM streaming: 2 × (2 + 1) × 32 = 192 KiB payload.** Chunk đang gửi nằm ngoài hàng đợi nên không được bỏ sót. Chưa gồm metadata/filesystem, bản sao buffer, trạng thái phiên, driver, server/proxy và bộ đệm socket. Hai ca độc lập có hai ngân sách riêng; không suy ra tổng RAM hoặc đĩa production từ tổng hai số.
2. Bảng đáp án:

   | Ca | Kết quả | Byte đã ghi tối đa trước cleanup | Công bố | Thu hồi |
   | --- | --- | --- | --- | --- |
   | Đúng 64 KiB rồi EOF | Chấp nhận nếu kiểm tra nghiệp vụ khác đạt | 64 KiB | Có, sau kiểm tra và đóng handle | Đóng nguồn/handle, giải phóng suất; không còn tệp dở |
   | 64 KiB rồi thêm 1 KiB | Từ chối quá kích thước; HTTP adapter thường ánh xạ 413 | 64 KiB, không ghi block vượt trần | Không | Đóng nguồn, abort/xóa toàn bộ phần dở và trả suất |
   | 16 KiB rồi quá hạn đọc | Kết thúc theo chính sách timeout, không coi là hoàn tất | 16 KiB | Không | Dừng chờ/producer phụ thuộc, đóng nguồn/handle, xóa phần dở và trả suất |

   Không có header kích thước không làm mất giới hạn, vì byte thực vẫn được đếm. Timeout cần được thực thi ở adapter có khả năng hủy thao tác chờ; không tự chọn một mã HTTP chung cho mọi loại timeout khi chưa biết hợp đồng server/proxy.
3. **Đến sớm: đạt trong ca bình thường**, vì 0,15 < 0,80. **Cleanup: không đạt**, vì hạn là 0,25 + 2 = 2,25 giây, nhưng tại 2,30 giây pool vẫn còn một kết nối do phiên giữ. **Backpressure: chưa kiểm chứng**, vì gọi `yield` không đo byte xếp hàng hoặc buffer. Bổ sung ca một client đọc chậm trong thời hạn cố định, đo số và byte hàng đợi, phần tạo trước, tác vụ và bộ nhớ; đồng thời tìm chủ sở hữu cursor chưa đóng ở ca ngắt. Không ghép mốc của hai ca thành một chuỗi thời gian.
4. Bảng quyết định mẫu:

   | Điều kiện | Hành động và bằng chứng |
   | --- | --- |
   | Xin suất kết nối | Bộ điều phối dùng chung cấp tối đa 6 lease; nếu hết thì từ chối theo hợp đồng, không chỉ kiểm tra bộ đếm process |
   | Nhận thông điệp | Cấu hình server chặn thông điệp logic 4 KiB trước khi cấp phát ngoài ngân sách; ứng dụng kiểm tra cấu trúc/quyền, ghi lại lớp và phiên bản áp giới hạn |
   | Hàng đợi đủ 3 thông điệp | Vì chỉ cần trạng thái mới nhất của một công việc, gộp bản cũ theo khóa hữu hạn; đo số bản gộp và byte đỉnh, không dùng hàng đợi vô hạn |
   | Quyền bị thu hồi | Dừng cung cấp dữ liệu riêng tư, đóng theo mã/lý do ứng dụng đã công bố, không ghi bí mật vào lý do đóng |
   | Mất kết nối | Dừng producer, bỏ subscription, hủy/chờ tác vụ và trả lease; lease có cơ chế hết hạn/khôi phục khi process chết |

   Payload hàng đợi tối đa: 6 × 3 × 4 = **72 KiB**, chưa gồm thông điệp đang gửi và buffer khác. Hai semaphore 4 có thể cho phép 8 kết nối nên sai trần toàn dịch vụ. Kiểm chứng logic bằng unit test bộ cấp lease với sức chứa giả 1–2 và tối đa 2 client local; mô phỏng đầy/thu hồi lease qua adapter thử, cộng rà soát cấu hình trần 6. Kết quả đó không phải bằng chứng chịu tải ở 6 hoặc hàng nghìn phiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao endpoint `async def` không tự bảo đảm bộ nhớ upload có giới hạn?
2. Ngưỡng spool khác giới hạn từ chối upload ở điểm nào?
3. Một lần `yield` hoặc `await send` thành công có chứng minh client đã xử lý đúng một chunk nghiệp vụ không?
4. Vì sao lỗi nguồn sau khi gửi header thành công cần cách xử lý khác lỗi kiểm tra tham số ban đầu?
5. Ping/pong WebSocket đều đặn có chứng minh quyền người dùng còn hiệu lực và hàng đợi ứng dụng không tăng không?
6. Khi không quan sát được quota toàn cụm hoặc một buffer ở proxy, nên ghi kết luận lựa chọn framework thế nào?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. `async def` mô tả cơ chế thực thi, không đặt trần byte. API đọc toàn bộ body, parser spool, hàng đợi không giới hạn hoặc I/O đồng bộ trong endpoint vẫn có thể làm quá ngân sách hoặc nghẽn các phiên khác; phải giới hạn và đo tại từng ranh giới liên quan.
2. Spool chuyển dữ liệu giữa RAM và đĩa, còn giới hạn từ chối quyết định ngừng nhận khi vượt hợp đồng. Một tệp có thể được spool thành công nhưng vẫn vượt quota đĩa nếu không có trần riêng.
3. Không. `yield` chuyển quyền điều khiển trong ứng dụng; `send` hoàn tất thường chỉ cho biết lớp dưới tiếp nhận được tại thời điểm đó. Buffer và cách chia phần trên mạng khác chunk Python; xác nhận nghiệp vụ phía client cần giao thức riêng nếu sản phẩm yêu cầu.
4. Trước header có thể trả status lỗi thông thường. Sau header, status đã bắt đầu nên phải kết thúc theo định dạng/giao thức đã chọn hoặc coi kết quả bị cắt là chưa hoàn tất; không ghép JSON lỗi tùy ý vào tệp nhị phân.
5. Không. Ping/pong chỉ hỗ trợ phát hiện liên lạc ở lớp WebSocket. Quyền trong phiên dài cần chính sách đánh giá lại/thu hồi; hàng đợi cần giới hạn và metric riêng, vì client trả pong vẫn có thể không xử lý kịp dữ liệu ứng dụng.
6. Ghi rõ đường đi, cấu hình, fixture và phần đã có bằng chứng; đánh dấu lớp chưa quan sát là “chưa kiểm chứng”. Chọn bổ sung phép đo hoặc điều chỉnh kiến trúc trước khi phê duyệt yêu cầu phụ thuộc vào lớp đó, không suy rộng từ nhãn tính năng của framework.

</details>

## Checklist trước khi xuất bản

- [ ] Chọn đúng đường upload, streaming HTTP hoặc WebSocket theo nhu cầu sản phẩm; nêu phạm vi chưa kiểm chứng.
- [ ] Khóa phiên bản framework, server, middleware và cấu hình proxy trong hồ sơ phép thử.
- [ ] Ghi trần byte/request, byte/tệp hoặc thông điệp, số phần, số phiên và phạm vi process/toàn dịch vụ ở nơi áp dụng.
- [ ] Phân biệt ngưỡng spool với ngưỡng từ chối; quan sát nơi dữ liệu được giữ trước khi handler chạy.
- [ ] Giới hạn cả số phần tử lẫn byte mỗi phần tử của hàng đợi và ghi chính sách khi phía nhận chậm.
- [ ] Chỉ công bố upload sau khi nhận và kiểm tra hoàn tất; tên lưu do server sinh, không thực thi fixture.
- [ ] Chạy ca thành công, đúng/chạm trần, vượt trần nhỏ và client bỏ cuộc bằng dữ liệu vô hại có thời hạn.
- [ ] Chứng minh dữ liệu hữu ích đến trước khi nguồn kết thúc đối với đường streaming được chọn; kiểm tra cả tuyến qua proxy.
- [ ] Đối chiếu tác vụ, handle, tệp tạm, DB checkout và subscription về mức nền trước hạn cleanup đã chốt.
- [ ] Phân biệt lỗi trước/sau header hoặc chấp thuận WebSocket, có quy tắc kết thúc để client không hiểu nhầm dữ liệu dở là hoàn tất.
- [ ] Kiểm tra quyền, Origin nếu dùng cookie trình duyệt và chính sách hết hạn/thu hồi quyền cho phiên dài trong phạm vi tính năng đã chọn.
- [ ] Bảo đảm phép thử chỉ chạy trên môi trường được kiểm soát, có điều kiện dừng theo ngân sách và log/metric không chứa bí mật hay payload người dùng.

## Tài liệu tham khảo

- [PEP 3333 – Python Web Server Gateway Interface](https://peps.python.org/pep-3333/): Tra hợp đồng WSGI, iterable phản hồi và trách nhiệm đóng để phân biệt streaming HTTP với hỗ trợ WebSocket.
- [ASGI – HTTP & WebSocket specification](https://asgi.readthedocs.io/en/stable/specs/www.html): Tra sự kiện HTTP/WebSocket, disconnect và các ranh giới gửi/nhận khi thiết kế adapter.
- [Uvicorn – tài liệu chính thức](https://www.uvicorn.org/): Tra mục Settings và Server Behavior để kiểm tra giới hạn, timeout, flow control và backend WebSocket của cấu hình triển khai cụ thể.
- [Python – tempfile](https://docs.python.org/3/library/tempfile.html): Tra vòng đời thư mục/tệp tạm và khác biệt nền tảng trước khi áp dụng mẫu lưu rồi công bố.
- [Python – asyncio tasks](https://docs.python.org/3/library/asyncio-task.html): Tra timeout, cancellation và quản lý tác vụ để thiết kế cleanup hữu hạn thay vì bỏ tác vụ chạy nền ngoài phạm vi phiên.
