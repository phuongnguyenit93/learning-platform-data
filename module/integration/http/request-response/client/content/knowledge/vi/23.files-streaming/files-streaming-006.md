# Range request, tải tiếp và kiểm tra phiên bản tài nguyên

Một dịch vụ tích hợp cần tải file báo cáo 4 GiB từ đối tác. Khi đã tải 3,2 GiB thì kết nối bị reset. Nếu khởi động lại từ byte 0, ứng dụng lãng phí băng thông và thời gian; nhưng nếu nối phần còn lại vào file cũ **mà không kiểm tra phiên bản tài nguyên**, file có thể gồm đầu của báo cáo hôm qua và cuối của báo cáo hôm nay. File vẫn có kích thước 4 GiB nhưng **không phải bất kỳ phiên bản hợp lệ nào**.

HTTP cho phép client yêu cầu một phần representation bằng `Range`, nhận `206 Partial Content` kèm `Content-Range` và kiểm tra phiên bản bằng `ETag`/`If-Range`. Tuy nhiên, bản thân `Range` không làm tải tiếp tự động an toàn. Client còn phải quản lý checkpoint, content coding, kích thước, checksum, connection, deadline, retry và thao tác ghi file theo tính chất nguyên tử.

Bài thuộc chương **File và streaming** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, tập trung vào thiết kế HTTP client tin cậy từ URI, header, phương thức và phản hồi đến timeout, retry, quản lý kết nối, bảo mật và kiểm thử mạng bất thường. Ta sẽ học cách **tải tiếp chính xác phần còn thiếu của cùng một phiên bản tài nguyên**, thực hành Java JDK `HttpClient` và tích hợp Spring `RestClient`/`WebClient`, sau đó mô phỏng file bị đổi giữa hai HTTP attempts.

> **Bất biến quan trọng nhất:** Chỉ được nối dữ liệu vào file tạm khi response thực sự chứa **đúng dải byte được yêu cầu của cùng representation**, có validator mạnh phù hợp. Nếu server trả toàn bộ file hoặc phiên bản đã đổi, phải **bắt đầu lại từ 0 vào file tạm mới**, không append.

Các host `*.example`, hash, ETag, kích thước và thời gian trong bài đều là minh họa. Các giới hạn dung lượng, timeout và download directory cần được điều chỉnh theo hợp đồng API cùng ngân sách tài nguyên của hệ thống.

## 1. Range request giải quyết bài toán nào?

Tải file bằng một GET thông thường:

```http
GET /v1/exports/orders-2026-12.csv HTTP/1.1
Host: files.partner.example
Accept-Encoding: identity
```

Server trả body toàn bộ representation. Nếu connection chết sau 800 MiB của file 1 GiB, client có thể muốn lấy tiếp 224 MiB còn lại bằng một request mới, thay vì tải lại toàn bộ.

```mermaid
sequenceDiagram
    participant C as Download client
    participant S as File API
    participant D as Local storage
    C->>S: GET /exports/report.csv
    S-->>C: 200, ETag "rev-42", total 1 GiB
    S->>D: (mô hình) Không ghi trực tiếp; client ghi
    Note over C,D: Client đã ghi 800 MiB vào .part
    S--xC: Socket đóng giữa body
    C->>D: Đọc checkpoint (offset + strong ETag)
    C->>S: GET Range: bytes=838860800-, If-Range: "rev-42"
    S-->>C: 206, Content-Range: bytes 838860800-1073741823/1073741824
    C->>D: Append đúng 224 MiB; kiểm tra integrity
    Note over C,D: Rename .part thành file hoàn tất
```

*Lưu ý:* Mũi tên giữa server và storage trong sơ đồ chỉ minh họa luồng dữ liệu do client ghi xuống ổ đĩa; server không có quyền ghi trực tiếp vào file local.

### Range phù hợp trong những trường hợp nào?

- Download file lớn: CSV export, backup, media hoặc artifact nhị phân.
- Khôi phục sau mất mạng hoặc restart tiến trình.
- Đọc một vùng file lớn khi có index byte offset đáng tin cậy.
- Tải nhiều phần độc lập, sau đó hợp nhất với kiểm tra tính toàn vẹn.
- Hạn chế lưu lượng tải lại trong mạng chậm hoặc bị tính phí theo bytes.

Range không phù hợp với mọi response: SSE, NDJSON sinh liên tục, output động không có version ổn định, multipart upload và server-generated streaming chưa có random access cần giao thức khác. HTTP Range là đặc tính **tùy chọn**; server có thể bỏ qua dù client yêu cầu hợp lệ. <https://www.rfc-editor.org/rfc/rfc9110#section-14>

## 2. Cú pháp `Range: bytes=...` và offset bắt đầu từ 0

Range byte dùng **offset từ 0, đầu và cuối đều tính vào dải** (inclusive). Nếu toàn bộ resource dài `N` bytes, byte cuối có offset `N-1`.

| Request header | Ý nghĩa với file 1.000 bytes |
| --- | --- |
| `Range: bytes=0-99` | 100 bytes đầu, offsets 0…99 |
| `Range: bytes=100-199` | 100 bytes tiếp theo |
| `Range: bytes=700-` | Từ offset 700 đến cuối (300 bytes) |
| `Range: bytes=-200` | 200 bytes cuối |
| `Range: bytes=0-0` | Chỉ byte đầu |
| `Range: bytes=0-99,200-299` | Hai dải riêng; response có thể là `multipart/byteranges` |
| `Range: bytes=1000-` | Vượt cuối file 1.000 bytes: không thỏa mãn, thường `416` |

Cách tính số byte trong một dải:

```text
start = 700
end   = 999
length = end - start + 1 = 300 bytes
```

Dấu `+1` rất quan trọng. Nếu viết đoạn mã tính `end - start`, file ghép sẽ bị thiếu byte tại ranh giới; nếu lặp lại byte trước offset, file sẽ bị trùng.

### Phân biệt prefix, suffix và open-ended range

```http
Range: bytes=4096-
```

Yêu cầu từ byte thứ 4.097 tính theo ngôn ngữ thông thường, tức **offset 4096** theo lập trình, đến cuối representation. Đây là dạng phù hợp cho resume.

```http
Range: bytes=-4096
```

Yêu cầu 4.096 bytes cuối, **không phải** từ offset 4096. Nhầm hai dạng này có thể ghi đè/append sai.

### Range áp dụng cho phương thức GET

RFC 9110 định nghĩa Range cho `GET`. Không dùng `Range` như cơ chế chung cho POST/PATCH/upload; resumable upload thường có API riêng (upload sessions, Content-Range trong contract riêng, tus hoặc multipart upload của object store).

Nhiều range trong một request dễ làm phức tạp parser và có thể bị server từ chối nhằm phòng chống request amplification. Với bộ tải tiếp tuần tự, chỉ cần **một dải duy nhất**.

## 3. Phải hiểu `200`, `206`, `416` và `Content-Range`

Đừng chỉ kiểm tra "response có status 2xx" rồi nối dữ liệu vào file. Mỗi status kéo theo cách xử lý khác nhau.

| HTTP status | Tình huống thường gặp | Client tải tiếp phải làm gì? |
| --- | --- | --- |
| `200 OK` | Server trả **toàn bộ representation**, bỏ qua Range hoặc validator đã đổi | Không append; reset checkpoint, ghi lại từ byte 0 vào file tạm mới |
| `206 Partial Content` | Server chấp nhận Range | Kiểm tra Content-Range, validator, coding và đếm bytes thực rồi mới append |
| `416 Range Not Satisfiable` | Offset không nằm trong representation hiện tại hoặc Range không thỏa mãn | Đọc Content-Range dạng `bytes */N` nếu có; đối chiếu checkpoint, **không mặc định đã tải xong** |
| `304 Not Modified` | Conditional GET của cache; không mang body mới | Không append; kiểm tra lại logic conditional headers |
| `412 Precondition Failed` | `If-Match`/precondition riêng thất bại | Không append; giải quyết xung đột/version, có thể restart |
| `301/302/307/308` | Resource chuyển URL | Không tự forward Authorization hoặc append qua URL chưa được duyệt |
| `404/410` | Resource không có hoặc đã bị xóa | Dừng hoặc xử lý TTL của export theo contract |
| `429/503` | Throttling/tạm thời lỗi | Retry giới hạn theo deadline và `Retry-After`, giữ cùng identity/version |
| `500/502/504` | Lỗi server/proxy | Không coi response body là file; phân loại và giữ checkpoint an toàn |

### Response `206` hợp lệ

Giả sử file có `N=10.000` bytes, máy đã lưu 4.000 bytes đầu:

```http
GET /v1/exports/report.bin HTTP/1.1
Host: files.partner.example
Range: bytes=4000-
If-Range: "export-v17"
Accept-Encoding: identity
```

Server trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 4000-9999/10000
Content-Length: 6000
ETag: "export-v17"
Accept-Ranges: bytes

<6000 bytes ở offsets 4000…9999>
```

Client chỉ append nếu:

1. Response đúng `206` và range unit là `bytes`.
2. `first-pos = 4000` đúng offset đã yêu cầu.
3. `last-pos ≥ first-pos`, `last-pos < total`.
4. `total` phù hợp checkpoint của representation (nếu total đã biết).
5. Response không phải `multipart/byteranges` khi client chỉ hỗ trợ một range.
6. Content coding phù hợp (để offsets không đổi), phiên bản không xung đột.
7. Số byte **thực nhận** bằng `last - first + 1`, và không vượt disk/response budget.

`Content-Length` có thể giúp fail fast nhưng **không thay kiểm đếm byte thực**, và không được nhầm với tổng kích thước file.

### Response `416` không tự chứng minh file hoàn tất

Nếu client có 10.000 bytes và gửi:

```http
Range: bytes=10000-
```

Server có thể trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */10000
```

Điều này *gợi ý* offset đã bằng chiều dài hiện tại, nhưng không bảo đảm 10.000 bytes local là **cùng phiên bản**. Chỉ kết luận file đã hoàn tất nếu có bằng chứng validator mạnh khớp với checkpoint, dữ liệu đủ kích thước và kiểm tra integrity được yêu cầu. Nếu validator thiếu/đổi hoặc response 416 không rõ, phải refresh metadata hoặc tải lại.

### `Accept-Ranges` chỉ là tín hiệu hỗ trợ

`Accept-Ranges: bytes` cho biết server quảng bá khả năng xử lý ranges; có thể vắng mặt dù server hỗ trợ. Ngược lại, header này **không bảo đảm** request sau sẽ trả 206: server, cache, trạng thái file hoặc config có thể thay đổi. Quyết định nối file phải dựa trên **response thực tế**.

## 4. `Content-Range` là chứng cứ vị trí, không phải chỉ là thông tin trang trí

Với single-range `206`:

```text
Content-Range: bytes 700-999/1000
                       ^   ^   ^
                       |   |   └── tổng representation length
                       |   └────── inclusive end offset
                       └────────── inclusive start offset
```

Các trường hợp cần từ chối khi muốn nối file:

| Header nhận | Vì sao không thể append |
| --- | --- |
| `bytes 800-999/1000` khi đã yêu cầu từ 700 | Thiếu bytes 700…799 |
| `bytes 650-999/1000` khi đã yêu cầu từ 700 | Overlap; append nguyên body sẽ trùng dữ liệu |
| `bytes 700-1000/1000` | End offset ≥ total: giá trị không hợp lệ |
| `bytes 900-800/1000` | End nhỏ hơn start |
| `items 700-999/1000` | Không phải byte range unit mà client hỗ trợ |
| `bytes 700-999/*` | Total không rõ; chỉ chấp nhận nếu policy hỗ trợ, chưa thể chứng minh hoàn tất bằng length |
| Không có Content-Range trong single `206` | Không có vị trí để nối an toàn |
| Body `multipart/byteranges` | Cần multipart parser riêng, không append toàn body vào file |

Một số `206` có thể trả **ít hơn phần được yêu cầu** (ví dụ server chọn một phần dải hoặc total length chưa biết). Hãy kiểm tra thực tế `Content-Range` và checkpoint theo **số byte được xác nhận**, thay vì giả định mỗi 206 hoàn tất toàn bộ phần còn lại. Sau khi nhận một phần hợp lệ, client có thể gửi thêm range tiếp theo trong cùng deadline/budget.

### Tránh overflow và parser lỏng lẻo

`Content-Range` do upstream cung cấp, nên khi parse cần:

- Chỉ nhận cú pháp và range unit đã được hỗ trợ; không dùng `String.split` rồi truy cập mảng thiếu kiểm tra.
- Parse số bằng `long` và bắt `NumberFormatException` (số quá lớn, số âm, ký tự lạ).
- Kiểm tra `start ≥ 0`, `end ≥ start`, `total > end` nếu biết total.
- Tính `length = end - start + 1` sau khi kiểm tra để tránh overflow.
- Giới hạn total, part length và total download bytes theo hợp đồng/chi phí lưu trữ.
- Không dùng response offset để seek vào đường dẫn bất kỳ do URL hoặc header cung cấp.

Một `206` có `Content-Range` hợp lệ về cú pháp nhưng ETag khác checkpoint vẫn không đủ để nối. **Đúng vị trí và đúng phiên bản là hai điều kiện độc lập.**

## 5. ETag mạnh, ETag yếu và `If-Range`

Tài nguyên tải xuống có thể thay đổi giữa các attempts. HTTP cung cấp **entity tag (ETag)** để server mô tả phiên bản representation. ETag là validator, **không bắt buộc là hash nội dung**.

```http
HTTP/1.1 200 OK
ETag: "blob-v42"
Last-Modified: Fri, 11 Dec 2026 02:00:00 GMT
Content-Length: 10000000
Accept-Ranges: bytes
```

- **Strong ETag:** thường có dạng `"blob-v42"`, không có tiền tố `W/`. Dùng cho so sánh byte-for-byte của selected representation theo HTTP semantics.
- **Weak ETag:** `W/"blob-v42"`, nói về semantic equivalence nhưng **không bảo đảm cùng bytes**; không dùng làm `If-Range`.
- **Last-Modified:** timestamp từ server; có thể không đủ độ phân giải để phân biệt hai lần cập nhật trong cùng một giây; chỉ dùng làm `If-Range` nếu là **strong validator** theo điều kiện RFC 9110.

```mermaid
flowchart TD
    A["Có partial file đã ghi N bytes"] --> B{"Có strong ETag đi cùng partial?"}
    B -->|Không| C["Không resume mù; tải mới hoặc flow kiểm tra thay thế"]
    B -->|Có| D["GET Range bytes=N- và If-Range: strong ETag"]
    D --> E{"HTTP status?"}
    E -->|206| F["Validate Content-Range, validator, coding, body length"]
    E -->|200| G["Representation đã đổi hoặc Range bị bỏ qua"]
    E -->|416| H["Kiểm tra tổng length + validator/integrity"]
    E -->|Khác| I["Phân loại lỗi, giữ checkpoint an toàn"]
    F -->|Đạt| J["Append, update checkpoint, verify completion"]
    F -->|Sai| G
    G --> K["Discard/retire partial cũ, bắt đầu download mới từ 0"]
```

### `If-Range` giải quyết race giữa HEAD và GET

Không an toàn khi:

1. Gửi HEAD, nhận `ETag: "v42"`.
2. Sau đó gửi GET với `Range: bytes=N-` **mà không ràng buộc validator**.
3. Server đổi representation sang `"v43"` giữa hai requests.
4. Client nối tail của v43 vào head của v42.

Giải pháp:

```http
GET /v1/artifacts/build-42.zip HTTP/1.1
Range: bytes=5242880-
If-Range: "v42"
Accept-Encoding: identity
```

Nếu selected representation chưa đổi theo **so sánh mạnh**, server có thể trả 206. Nếu không khớp, server **bỏ qua Range** và thường trả 200 với **representation mới đầy đủ**, không phải 412. Client thấy 200 phải **truncate/restart**, tuyệt đối không append. <https://www.rfc-editor.org/rfc/rfc9110#section-13.1.5>

RFC 9110 quy định không được gửi `If-Range` với weak ETag. Với HTTP-date, client cũng không được dùng trừ khi **không có ETag** và ngày đó là strong validator theo nghĩa HTTP. Trong thực tế, đối với tải file có integrity quan trọng, **ưu tiên strong ETag** và chọn restart nếu không có một validator đủ mạnh.

### So sánh `If-Range`, `If-Match`, `If-None-Match`

| Header | Ý định | Khi điều kiện không khớp |
| --- | --- | --- |
| `Range` | Lấy một đoạn representation | Có thể bị bỏ qua → 200 |
| `If-Range` + Range | Nếu cùng phiên bản lấy đoạn; nếu đổi lấy toàn bộ | Bỏ qua Range → 200 |
| `If-Match` + Range | Chỉ lấy dữ liệu nếu ETag match, không muốn representation mới | Thường trả `412` nếu mismatch |
| `If-None-Match` | Cache revalidation, thường trả 304 nếu không đổi | Không phải cơ chế chính để nối bytes |
| `If-Unmodified-Since` + Range | Dùng mốc thời gian để chặn khi resource đã sửa | Thường `412` nếu thay đổi |

**Không gửi cùng lúc tất cả conditional headers chỉ vì muốn “an toàn hơn”**. Phải thiết kế rõ mục tiêu: `If-Range` thuận tiện khi cho phép server trả lại bản mới; `If-Match` phù hợp khi caller yêu cầu đúng phiên bản cũ hoặc thất bại.


## 6. Range tính theo representation bytes: lưu ý `Content-Encoding`

Đây là một trong những lỗi dễ làm hỏng file tải tiếp nhất. `Range: bytes=...` tham chiếu tới **representation data đã chọn**, có thể đang ở dạng nén theo `Content-Encoding`. Nếu client ghi **bytes sau giải nén** vào file nhưng request sau lại xin offset theo **bytes trước giải nén**, hai hệ tọa độ không còn tương ứng.

Ví dụ:

```text
File JSON gốc:             12 MiB (identity representation)
Gzip representation:       1.3 MiB
Client nhận gzip, tự giải nén rồi ghi 5 MiB vào .part
Lần sau gửi Range: bytes=5242880-  (sai nếu server chọn gzip)
                                      ^ offset vượt kích thước gzip!
```

Theo HTTP semantics, Range áp dụng cho **selected representation**, bao gồm content coding đã được chọn. Nếu server nén động, representation có thể thay đổi bytes khi gzip settings hoặc ETag đổi, dù nội dung nghiệp vụ giống nhau.

### Cách đơn giản nhất cho resumable binary download

- Gửi `Accept-Encoding: identity`.
- Kiểm tra response có **`Content-Encoding` vắng mặt hoặc `identity`** (không chấp nhận gzip/br khi lưu raw file theo identity offsets).
- Ghi **chính xác những bytes** mà HTTP stack cung cấp sau loại HTTP transfer framing, **không** chạy extra decoder lên chúng.
- Khi tạo checkpoint, ghi coding policy và resource identity.
- Với Java client/connector có transparent decompression, **xác minh hành vi thực tế** qua test. Đừng giả định tắt một request header là luôn chặn decoder hoặc server tuân thủ negotiation.
- Nếu upstream bắt buộc dùng gzip/br, hãy chọn thiết kế riêng: lưu encoded representation và nối theo encoded byte offsets nếu contract hỗ trợ, hoặc **restart download**/dùng provider-specific resumable protocol. Không nối trực tiếp các phần gzip đã giải nén theo offset encoded.

```http
GET /v1/artifacts/report.csv HTTP/1.1
Host: files.partner.example
Accept-Encoding: identity
Range: bytes=8388608-
If-Range: "identity-v18"
```

Trong trường hợp có CDN, reverse proxy hoặc HTTP cache, cần kiểm tra `Vary: Accept-Encoding` và ETag có phân biệt các variants phù hợp không. Hai representations nén/không nén có thể có **strong ETags khác nhau**. Một server sử dụng cùng strong ETag cho các bytes khác nhau khi content coding thay đổi có thể vi phạm HTTP validator semantics; client vẫn phải phòng thủ bằng cách kiểm tra coding/length/bytes thực nhận.

### `Content-Length` không phải total length

Trong `206` single range:
- `Content-Length` thường bằng **số byte của body response phần này**, ví dụ 2 MiB.
- `Content-Range: bytes 8388608-10485759/10485760` nói **tổng representation dài 10 MiB**.
- Một file part hiện có 8 MiB chỉ được append 2 MiB và xác minh total 10 MiB, không dùng Content-Length=2 MiB để reset expected total.

Ở HTTP/2/HTTP/3, transport framing thay đổi, nhưng client vẫn cần phân biệt representation content coding, HTTP metadata và byte offsets.

## 7. Checkpoint: lưu gì để resume không ghép nhầm phiên bản?

Một file `download.part` đơn lẻ chưa đủ. Client cần biết **những byte hiện có thuộc về resource/representation nào** và đã được ghi bền vững đến đâu.

Ví dụ checkpoint logic:

```json
{
  "downloadId": "d-42",
  "source": "https://files.partner.example/v1/artifacts/report-v17.bin",
  "tenant": "t-42",
  "representation": {
    "method": "GET",
    "contentCoding": "identity",
    "strongETag": "\"release-17\"",
    "expectedTotalBytes": 1073741824
  },
  "local": {
    "partialFile": "/var/lib/app/downloads/d-42.part",
    "committedBytes": 838860800,
    "state": "PARTIAL"
  },
  "integrity": {
    "expectedSha256": null
  }
}
```

Các giá trị là minh họa. Trong triển khai thật, checkpoint là **dữ liệu nội bộ có nguồn tin cậy**, không lấy đường dẫn file từ response bên ngoài. Cần phân biệt:

| Trường | Vì sao cần |
| --- | --- |
| Logical download/operation ID | Một tác vụ có thể có nhiều HTTP attempts |
| Normalized source URI/resource key | Tránh nối bytes từ hai URLs/resources khác nhau |
| Tenant/provider/credential context | Tránh tải chéo tenant và mất kiểm soát quyền truy cập |
| Strong ETag hoặc validator đủ mạnh | Chứng minh các range cùng phiên bản |
| Content coding/variant identity | Byte offsets phải đo trên cùng representation |
| Expected total bytes | Giới hạn disk, phát hiện server đổi length hoặc 416 |
| Committed offset | Byte cuối đã ghi **và được xác nhận**; lần tiếp theo xin từ offset này |
| Partial path và file identity | Tránh path traversal, symlink và ghi nhầm file đích |
| Expected SHA-256/manifest nếu có | Kiểm tra integrity độc lập với ETag |
| State/attempts/deadline | Hỗ trợ restart, retry budget và cleanup |

### Physical file size không luôn bằng committed bytes

Nếu process crash khi đang append, `Files.size(part)` có thể lớn hơn `committedBytes` của checkpoint. Đừng lấy kích thước file một cách mù quáng làm offset tiếp theo. Chỉ resume từ **đoạn prefix đã được cam kết**; phần đuôi chưa xác nhận có thể phải truncate.

Quy trình bền vững cho mỗi chunk/segment:

1. Tải range vào **temporary segment file**, giới hạn bytes và xác minh Content-Range, ETag, body length.
2. Ghi segment vào file part tại **offset được mong đợi**, hoặc kết hợp bằng cách đã khóa vùng ghi.
3. Flush/sync dữ liệu theo yêu cầu durability (ví dụ `FileChannel.force(true)`).
4. Ghi checkpoint có `committedBytes` mới bằng **atomic replace** (trong cùng filesystem khi hỗ trợ); đồng bộ metadata khi cần.
5. Nếu crash trước commit checkpoint, lúc khởi động có thể truncate tail file part về offset đã cam kết rồi thử lại.
6. Nếu crash sau checkpoint nhưng file bytes không tồn tại/không tương ứng, phải phát hiện và **không resume**; báo corrupt checkpoint hoặc restart sạch.

Thứ tự quan trọng: **data trước, checkpoint sau**, nhưng vẫn cần recovery logic cho crash giữa hai bước. Không đánh dấu bytes đã nhận qua mạng là committed trước khi thực sự ghi file.

### Một state machine đơn giản

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> FETCHING: first GET
    FETCHING --> PARTIAL: mạng đứt hoặc cần checkpoint
    PARTIAL --> VALIDATING: khởi động lại / resume
    VALIDATING --> FETCHING: strong ETag và offset hợp lệ
    VALIDATING --> RESTART: validator đổi / 200 / coding sai
    RESTART --> FETCHING: file mới, offset=0
    FETCHING --> VERIFYING: nhận đủ bytes theo total
    VERIFYING --> COMPLETE: checksum/durability pass
    VERIFYING --> FAILED: checksum/body lỗi
    PARTIAL --> EXPIRED: hết hạn retention/TTL
    FAILED --> RESTART: retry sạch theo policy
    COMPLETE --> [*]
    EXPIRED --> [*]
```

**Không được** chuyển `PARTIAL → COMPLETE` chỉ vì `416` với total bằng local size, hoặc vì response headers công bố length đúng nhưng body bị cắt. Complete cần bằng chứng trên **dữ liệu đã ghi**.

## 8. Thuật toán download mới và resume an toàn

Một download có hai luồng gần giống nhưng khác điều kiện.

### 8.1. Download mới từ byte 0

1. Tạo `downloadId` và temp directory/file riêng, bảo đảm không có symlink/ghi đè file người khác; khóa operation.
2. Kiểm tra URI là HTTPS/approved host, account authorization, disk quota, response cap và deadline.
3. Gửi GET với `Accept-Encoding: identity`, thường không cần `Range` cho request đầu. Tắt automatic redirect, hoặc chỉ theo redirect đã kiểm tra chặt.
4. Nếu status không phải `200` hợp lệ, xử lý riêng; không đưa error body vào file.
5. Đọc `ETag`, length/representation metadata và coding; nếu không có strong validator, quyết định policy: vẫn tải được **toàn bộ** nhưng **không hứa resume an toàn** sau gián đoạn.
6. Stream body vào file tạm, đếm byte thực, giới hạn total/disk quota, ghi checkpoint theo khoảng đã cam kết.
7. Nếu body EOF sớm so với length dự kiến, giữ PARTIAL; nếu vượt cap hoặc metadata sai, abort.
8. Khi EOF và total/length hợp lệ, xác minh digest/manifest (nếu có), sync và atomic rename thành final artifact.

Nếu initial response dùng chunked và không có known total, có thể tải đầy đủ và đánh dấu COMPLETE khi stream kết thúc hợp lệ **theo policy và integrity**; không thể lên kế hoạch resume theo expected total chưa biết nếu server không cung cấp validator/metadata phù hợp.

### 8.2. Resume từ committed offset N

1. Đọc checkpoint và file; kiểm tra provider/tenant/URI/variant và trạng thái `PARTIAL`.
2. Khóa download để không có hai workers append cùng file.
3. Nếu file size khác committed offset, truncate tail chưa commit (theo recovery policy) hoặc coi checkpoint hỏng.
4. Nếu `N=0`, đi qua download mới. Nếu `N=total`, kiểm tra checksum/metadata và quyết định finalize hoặc revalidate; không gửi Range ngoài file rồi tự mặc định 416 là thành công.
5. Chỉ khi có **strong validator** đã lưu, gửi:
   - `Range: bytes=N-`;
   - `If-Range: "<strong-etag>"` (giữ nguyên opaque tag);
   - `Accept-Encoding: identity`.
6. Với `206`, **validate** Content-Range/total/ETag/coding/response length và ghi vào segment file có quota.
7. Commit segment và checkpoint; nếu chưa đủ total, lặp từ offset mới trong deadline.
8. Với `200`, **discard/retire partial version cũ**, tải toàn bộ mới từ 0; không append 200.
9. Với `416`, xác minh total và validator/integrity. Nếu không đủ chứng cứ, chọn download mới hoặc báo lỗi.
10. Sau đủ bytes, xác minh whole-file digest hoặc signature (nếu API cung cấp) và atomic move sang file final.

```mermaid
flowchart TD
    A["Load checkpoint N + strong ETag"] --> B{"N và file đã cam kết hợp lệ?"}
    B -->|Không| C["Báo corrupt hoặc restart sạch"]
    B -->|Có, N = total| D["Verify hash + finalize/revalidate"]
    B -->|Có, N < total| E["GET Range N-, If-Range ETag, identity"]
    E --> F{"Status?"}
    F -->|206| G{"Content-Range, ETag, coding, total, length hợp lệ?"}
    G -->|Có| H["Stage segment, verify, append + atomic checkpoint"]
    H --> I{"Đủ total?"}
    I -->|Chưa| E
    I -->|Rồi| D
    G -->|Không| C
    F -->|200| C
    F -->|416| J["Không tự hoàn tất; đối chiếu version/length"]
    J --> D
    F -->|Lỗi khác| K["Retry bounded hoặc giữ PARTIAL"]
```

### Atomic rename và công bố artifact

Chỉ công bố file final sau bước VERIFYING thành công. Ví dụ:

```java
Files.move(verifiedPart, finalPath,
        StandardCopyOption.ATOMIC_MOVE);
```

Atomic move phụ thuộc filesystem và volume. Nếu không hỗ trợ `ATOMIC_MOVE` (ném `AtomicMoveNotSupportedException`), chọn policy rõ: fail closed hoặc fallback có cơ chế publish/manifest phù hợp; **không** coi rename xuyên filesystem tự nhiên atomic. Việc ghi đè file final đang tồn tại cần contract riêng, không mặc định cho phép.

### ETag không phải checksum tin cậy

Một strong ETag đảm bảo so sánh mạnh **theo semantics mà server cam kết cho representation**, giúp tránh ghép khác version. Nó **không** nhất thiết là SHA-256, không tự chứng minh file không bị hỏng trên disk, không thay chữ ký artifact và không chứng minh nội dung đến từ đúng nhà phát hành nếu endpoint/credentials/URL không được xác thực. Với gói phần mềm, backup hoặc file tài chính, nên xác minh SHA-256/signature từ **manifest đáng tin** sau khi hoàn tất.

## 9. Content-Length, tải một phần rồi file đổi: các trường hợp phải thiết kế

| Thời điểm | Hiện tượng | Cách xử lý an toàn |
| --- | --- | --- |
| Trước download | HEAD báo ETag A, nhưng GET đã trả ETag B | Không ghép metadata A với body B; dùng metadata từ response GET hoặc restart |
| Download đầu | HTTP 200 nhưng body ngắt ở 100/300 MiB | PARTIAL nếu đã giữ ETag mạnh và committed bytes, không báo COMPLETE |
| Resume | Server trả 206 đúng offset N và cùng strong ETag | Stage, validate, append theo byte count |
| Resume | Server trả 206 nhưng start=N+1 | Từ chối, không tạo lỗ hổng byte |
| Resume | Server trả 206 nhưng start=N-1 | Từ chối/không append body overlap như nguyên bản |
| Resume | Server trả 200 với ETag mới | Không append; restart tại 0 |
| Resume | Server bỏ Range dù ETag không đổi, trả 200 | Cũng không append; restart tại 0 |
| Resume | Server trả 416 và total=local size | Chưa đủ chứng cứ COMPLETE; kiểm tra version/hash/metadata |
| Resume | Server trả 206 nhưng Content-Encoding=gzip | Không nối vào identity representation |
| Resume | Body 206 ngắn hơn Content-Range | Không commit đoạn thiếu, retry đúng vị trí đã cam kết |
| Resume | Body dài hơn Content-Range | Chặn quota; không append bytes dư |
| Resume | ETag `W/"v42"` | Không gửi If-Range với weak tag; restart hoặc flow khác |
| Resume | ETag v42 nhưng URI đổi sang tài khoản khác | Không ghép; resource identity/context khác |
| Sau hoàn tất | Digest khác manifest | Quarantine/delete artifact, báo integrity error |
| Khi app restart | File part lớn hơn checkpoint | Truncate/khôi phục về committed prefix trước khi gửi tiếp |

**Quy tắc vận hành:** Không bao giờ sử dụng `Files.size(part)` làm cơ sở duy nhất để quyết định `Range` khi trạng thái file có thể bị thay đổi bởi một thread/process khác hoặc crash recovery chưa hoàn tất.


## 10. JDK `HttpClient`: tải tiếp một segment có kiểm tra offset và ETag

Mẫu Java 17+ dưới đây minh họa **một lần resume từ checkpoint đã được xác thực**. Hàm không tự khởi tạo một download mới hoặc lưu checkpoint xuống DB; nó trả `ResumeResult` để tầng điều phối quyết định commit checkpoint, tải tiếp, restart hoặc đối soát. Giả định:

- File part do ứng dụng quản lý trong download directory an toàn, không có concurrent writers.
- Checkpoint đã được kiểm tra tenant, resource URI, content coding, size, strong ETag và quyền sử dụng provider.
- Kích thước file part **phải bằng committed offset**; nếu lệch do crash, tầng recovery đã truncate/đối soát trước khi gọi.
- `HttpClient` được tái sử dụng cho nhiều operations; không tạo client trong mỗi attempt.
- Provider echo ETag trong response 206. Đây là **policy chặt của ví dụ**: HTTP không yêu cầu mọi 206 phải chứa ETag, nên provider không echo ETag có thể cần validator strategy khác đã kiểm chứng.

### Khai báo model và parser chặt cho `Content-Range`

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.Path;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

record DownloadCheckpoint(
        URI source, Path partFile, String strongEtag,
        long totalBytes, long committedBytes) {

    DownloadCheckpoint {
        if (source == null || partFile == null || strongEtag == null
                || totalBytes <= 0 || committedBytes <= 0
                || committedBytes >= totalBytes
                || !strongEtag.startsWith("\"")
                || !strongEtag.endsWith("\"")
                || strongEtag.startsWith("W/")) {
            throw new IllegalArgumentException("Unsafe resume checkpoint");
        }
    }
}

record ByteRange(long first, long last, long total) {
    long length() {
        return last - first + 1;
    }
}

final class ContentRanges {
    private static final Pattern SINGLE =
            Pattern.compile("^bytes ([0-9]+)-([0-9]+)/([0-9]+)$");

    static ByteRange parseSingle(String header) throws IOException {
        Matcher matcher = SINGLE.matcher(header);
        if (!matcher.matches()) {
            throw new IOException("Unsupported Content-Range");
        }
        try {
            long first = Long.parseLong(matcher.group(1));
            long last = Long.parseLong(matcher.group(2));
            long total = Long.parseLong(matcher.group(3));
            if (first < 0 || last < first || total <= last) {
                throw new IOException("Invalid byte range boundaries");
            }
            return new ByteRange(first, last, total);
        } catch (NumberFormatException invalid) {
            throw new IOException("Content-Range offset overflow", invalid);
        }
    }
}
```

Parser này chủ đích chỉ nhận single `bytes first-last/total` với total dạng số, không nhận `bytes first-last/*`, multipart hoặc một range unit khác. Đây là **quyết định policy** để client có thể chứng minh độ dài file trước khi finalize, không phải tuyên bố mọi dạng khác đều bị RFC cấm.

### Download segment vào file tạm, xác minh rồi mới append

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.List;
import java.util.Locale;

enum ResumeDecision {
    APPENDED, RESTART_FROM_ZERO, REVALIDATE
}

record ResumeResult(ResumeDecision decision, long newCommittedBytes) {}

final class RangeDownloader {
    private final HttpClient client;

    RangeDownloader(HttpClient client) {
        this.client = client;
    }

    ResumeResult resumeOneSegment(DownloadCheckpoint checkpoint)
            throws Exception {
        Path part = checkpoint.partFile();

        // Path và identity đã được authorize/khóa ở tầng điều phối.
        if (!Files.isRegularFile(part)
                || Files.isSymbolicLink(part)
                || Files.size(part) != checkpoint.committedBytes()) {
            throw new IOException("Partial file differs from checkpoint");
        }

        long offset = checkpoint.committedBytes();
        HttpRequest request = HttpRequest.newBuilder(checkpoint.source())
                .header("Range", "bytes=" + offset + "-")
                .header("If-Range", checkpoint.strongEtag())
                .header("Accept-Encoding", "identity")
                .timeout(Duration.ofSeconds(30))
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() == 200) {
                // Server đã bỏ Range: KHÔNG nối full body vào part.
                return new ResumeResult(
                        ResumeDecision.RESTART_FROM_ZERO, offset);
            }
            if (response.statusCode() == 416) {
                // Chưa được kết luận COMPLETE chỉ từ 416.
                return new ResumeResult(
                        ResumeDecision.REVALIDATE, offset);
            }
            if (response.statusCode() != 206) {
                throw new IOException(
                        "Unexpected HTTP status " + response.statusCode());
            }

            List<String> contentRanges =
                    response.headers().allValues("Content-Range");
            if (contentRanges.size() != 1) {
                throw new IOException("Missing or ambiguous Content-Range");
            }

            String type = response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .toLowerCase(Locale.ROOT);
            if (type.startsWith("multipart/byteranges")) {
                throw new IOException("Multipart is not supported");
            }

            List<String> codings =
                    response.headers().allValues("Content-Encoding");
            if (codings.size() > 1
                    || (codings.size() == 1
                        && !codings.get(0).trim()
                                .equalsIgnoreCase("identity"))) {
                throw new IOException("Non-identity representation");
            }

            String etag = response.headers().firstValue("ETag")
                    .orElseThrow(() -> new IOException(
                            "206 must echo strong ETag per API policy"));
            if (!etag.equals(checkpoint.strongEtag())) {
                throw new IOException("ETag changed during resume");
            }

            ByteRange range = ContentRanges.parseSingle(
                    contentRanges.get(0));
            if (range.first() != offset
                    || range.total() != checkpoint.totalBytes()) {
                throw new IOException("Unexpected offset or total length");
            }
            long expectedPartBytes = range.length();

            var declaredPartBytes = response.headers()
                    .firstValueAsLong("Content-Length");
            if (declaredPartBytes.isPresent()
                    && declaredPartBytes.getAsLong() != expectedPartBytes) {
                throw new IOException("Partial Content-Length mismatch");
            }

            // Không append body mạng trực tiếp vào file committed.
            Path segment = Files.createTempFile(
                    part.toAbsolutePath().getParent(), "range-", ".stage");
            try {
                long received = 0;
                try (OutputStream output = Files.newOutputStream(
                        segment, StandardOpenOption.TRUNCATE_EXISTING,
                        StandardOpenOption.WRITE)) {
                    byte[] buffer = new byte[64 * 1024];
                    int count;
                    while ((count = body.read(buffer)) != -1) {
                        if (count > expectedPartBytes - received) {
                            throw new IOException("Excess bytes in HTTP 206");
                        }
                        output.write(buffer, 0, count);
                        received += count;
                    }
                }

                if (received != expectedPartBytes) {
                    throw new IOException("Truncated HTTP 206 body");
                }

                // Checkpoint vẫn giữ offset cũ đến khi append an toàn.
                try (InputStream staged = Files.newInputStream(segment);
                     FileChannel destination = FileChannel.open(
                             part, StandardOpenOption.WRITE,
                             StandardOpenOption.APPEND)) {
                    byte[] block = new byte[64 * 1024];
                    int count;
                    while ((count = staged.read(block)) != -1) {
                        ByteBuffer bytes = ByteBuffer.wrap(block, 0, count);
                        while (bytes.hasRemaining()) {
                            destination.write(bytes);
                        }
                    }
                    destination.force(true);
                } catch (IOException writingFailure) {
                    // Phục hồi về committed prefix nếu append bị lỗi.
                    try (FileChannel destination = FileChannel.open(
                            part, StandardOpenOption.WRITE)) {
                        destination.truncate(offset);
                        destination.force(true);
                    } catch (IOException rollbackFailure) {
                        writingFailure.addSuppressed(rollbackFailure);
                    }
                    throw writingFailure;
                }

                // Caller phải persist checkpoint(newCommittedBytes)
                // bằng atomic write trước attempt tiếp theo.
                return new ResumeResult(
                        ResumeDecision.APPENDED, offset + received);
            } finally {
                Files.deleteIfExists(segment);
            }
        }
    }
}
```

Ở đây `range.last()` có thể **nhỏ hơn** `totalBytes-1`: server chỉ chuyển một phần dù request xin đến cuối. Tầng điều phối nhìn `newCommittedBytes`; nếu nhỏ hơn total, lưu checkpoint rồi tạo attempt tiếp theo ở offset mới.

### Những giới hạn có chủ đích của ví dụ

Đoạn mã chỉ trình bày **range validation và append sau staging**. Để triển khai production cần:

- **Download directory an toàn và file locking:** không cho hai processes ghi chung part file; ngăn symlink/TOCTOU, validate resolved path, permissions và quotas.
- **Checkpoint transaction:** sau `APPENDED`, ghi committed offset + metadata bền vững theo thứ tự data → checkpoint; khi crash, truncate tail chưa được cam kết.
- **Body deadline:** `HttpRequest.timeout` với `BodyHandlers.ofInputStream()` **không nên được coi là giới hạn tuyệt đối cho toàn bộ application read()**. Cần read-progress timeout, cancellation và deadline tổng ở tầng điều phối.
- **Body handler:** không dùng `BodyHandlers.ofFile(...)` trực tiếp để ghi nối vào committed part trước khi phân nhánh status/Content-Range; handler có thể ghi dữ liệu trước khi logic nghiệp vụ xác nhận đó là đúng dải.
- **Không tạo segment vượt disk quota:** xác minh `expectedPartBytes`/total trước khi tạo và trong lúc ghi; file staging + part file có thể cần gần gấp đôi không gian cho đoạn đang tải.
- **Zero-length file và initial 200:** download mới và file rỗng có nhánh riêng; mẫu checkpoint yêu cầu `0 < committed < total`.
- **URI allowlist, TLS, redirects và auth headers:** phải được xác minh trước khi gọi hàm; client factory nên tắt automatic redirects hoặc kiểm tra từng hop.
- **Integrity toàn file:** một strong ETag không phải SHA-256; chỉ publish artifact sau xác minh tổng kích thước/digest theo trusted manifest.
- **Một số provider không echo ETag trong 206:** ví dụ chọn fail closed, cần contract khác mới hỗ trợ được.
- **Runtime và filesystem:** atomic rename/locking/fsync semantics khác nhau giữa OS/filesystem; cần test crash recovery thực tế.

Nếu kết quả là `RESTART_FROM_ZERO`, không xóa/ghi đè part cũ khi body 200 chưa được kiểm tra metadata. Có thể giữ part cũ ở trạng thái không được publish, tạo **download attempt mới** vào file temp riêng, kiểm tra 200 mới rồi mới xóa bản cũ theo retention policy.

## 11. Hoàn tất file: byte count, checksum và atomic publication

Khi downloaded bytes bằng `totalBytes`, chưa nên trả thành công ngay. Cần xác minh:

1. Checkpoint mô tả **cùng source, representation coding, strong ETag** với từng segment đã được ghép.
2. Kích thước file part trên đĩa đúng expected total, không chỉ một con số trong metadata.
3. Tất cả bytes đã được commit, không có gap/overlap, không có concurrent writer.
4. Nếu provider cung cấp SHA-256/signature có tính xác thực, digest của file đúng expected value.
5. File được `force`/sync theo yêu cầu; không đưa một file chưa xác minh thành artifact nghiệp vụ.
6. Rename/move sang final path an toàn, atomically nếu filesystem hỗ trợ.

### Tính SHA-256 theo streaming, không đưa cả file vào RAM

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

static String sha256(Path file) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    try (InputStream input = Files.newInputStream(file)) {
        byte[] block = new byte[128 * 1024];
        int n;
        while ((n = input.read(block)) != -1) {
            digest.update(block, 0, n);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
```

Kết quả digest phải được đối chiếu với một **expected checksum từ manifest hoặc nguồn tin cậy**, không lấy chính `sha256(part)` rồi tự tuyên bố hợp lệ. Nếu API trả header `Digest`/`Content-Digest`, cần kiểm tra đúng **HTTP digest semantics** và tính tin cậy của response đó; một digest do cùng một upstream bị compromise tự công bố không thay publisher signature.

### Atomic move và file naming

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishVerified(Path part, Path finalFile) throws Exception {
    // Caller đã lock download, verify length/digest,
    // xác nhận part và finalFile nằm trong approved directory.
    Files.move(part, finalFile, StandardCopyOption.ATOMIC_MOVE);
}
```

Nhiều hệ thống phải đặt part và final trên **cùng filesystem** để atomic move được hỗ trợ. Nếu trả `AtomicMoveNotSupportedException`, đừng coi fallback `Files.copy` là publish atomic; cần transaction/manifest/temporary final + marker hoặc báo không thể công bố theo policy. Đối với file final đã tồn tại, xử lý replace/versioning riêng; không tự ghi đè data hợp lệ của download trước.

### Vì sao ETag không thay content hash?

| Thuộc tính | Strong ETag | SHA-256 / chữ ký được xác minh |
| --- | --- | --- |
| Kiểm tra server chọn cùng representation qua các Range requests | Phù hợp | Có thể dùng nếu manifest/version API hỗ trợ |
| Phát hiện byte corruption ở file local | Không phải mục tiêu trực tiếp | SHA-256 có thể phát hiện khi so với expected trusted digest |
| Chống giả mạo publisher | Không tự bảo đảm | Digital signature cần root of trust |
| Có thể là opaque string thay đổi khi deploy | Có | Checksum phản ánh bytes theo thuật toán cụ thể |
| Có thể dùng trực tiếp trong `If-Range` | **Có nếu strong** | Không, trừ khi server quy định một HTTP validator phù hợp |

Một quy trình chắc chắn dùng **ETag để giữ cùng phiên bản giữa các HTTP attempts** và **digest/signature để chấp nhận artifact cuối**.


## 12. Spring `RestClient`: đọc stream bên trong `exchange(...)`

Spring `RestClient` tiện cho ứng dụng đồng bộ, nhưng `body(byte[].class)` hay `body(String.class)` có thể buffer toàn bộ response. Với file lớn, hãy dùng `exchange((request,response) -> ...)` để kiểm tra status/headers rồi stream body sang **segment tạm** trong callback.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.web.client.RestClient;

final class SpringRangeSegmentReader {
    private final RestClient rest;

    SpringRangeSegmentReader(RestClient rest) {
        this.rest = rest;
    }

    long stage(DownloadCheckpoint checkpoint, Path approvedStageFile)
            throws IOException {
        return rest.get()
                .uri(checkpoint.source())
                .headers(h -> {
                    h.set("Range",
                            "bytes=" + checkpoint.committedBytes() + "-");
                    h.set("If-Range", checkpoint.strongEtag());
                    h.set("Accept-Encoding", "identity");
                })
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    if (status != 206) {
                        // Caller phải phân nhánh 200/416/retry riêng.
                        throw new IOException(
                                "Unexpected range status " + status);
                    }

                    String header = response.getHeaders()
                            .getFirst("Content-Range");
                    if (header == null) {
                        throw new IOException("Missing Content-Range");
                    }
                    ByteRange range = ContentRanges.parseSingle(header);
                    if (range.first() != checkpoint.committedBytes()
                            || range.total() != checkpoint.totalBytes()
                            || !checkpoint.strongEtag().equals(
                                    response.getHeaders().getETag())) {
                        throw new IOException("Wrong range or version");
                    }
                    var coding = response.getHeaders()
                            .getFirst("Content-Encoding");
                    if (coding != null
                            && !coding.equalsIgnoreCase("identity")) {
                        throw new IOException("Unexpected content coding");
                    }
                    long expected = range.length();
                    long received = 0;

                    try (InputStream input = response.getBody();
                         OutputStream output = Files.newOutputStream(
                                 approvedStageFile,
                                 StandardOpenOption.CREATE,
                                 StandardOpenOption.TRUNCATE_EXISTING,
                                 StandardOpenOption.WRITE)) {
                        byte[] buffer = new byte[64 * 1024];
                        int n;
                        while ((n = input.read(buffer)) != -1) {
                            if (n > expected - received) {
                                throw new IOException("Range body overflow");
                            }
                            output.write(buffer, 0, n);
                            received += n;
                        }
                    }
                    if (received != expected) {
                        throw new IOException("Truncated response");
                    }
                    return received;
                });
    }
}
```

Trong ví dụ, `RestClient` phải được cấu hình với HTTP request factory có **timeout, TLS, proxy, connection pooling và redirect policy phù hợp**. `checkpoint.source()` cũng phải là URI được phê duyệt; không cho caller thay thành host tùy ý rồi gửi Bearer token.

**Quan trọng về response lifecycle:** Callback `exchange` được thực hiện trong khi HTTP response đang được quản lý. Không trả `response.getBody()` ra ngoài callback rồi mới đọc sau vì response có thể đã đóng. Ở đây dữ liệu được tiêu thụ ngay, stream được close và caller chỉ nhận số bytes hợp lệ. Sau `stage(...)`, tầng điều phối **chưa được coi file tải tiếp hoàn tất**: phải commit segment, sync checkpoint, verify hash/total như mục 7–11. Nếu `stage` thất bại, xóa staging file hoặc quarantine theo policy; không append file hỏng.

Spring `RestClient.exchange(...)` **không tự áp dụng các status handlers cấu hình cho `retrieve()`**, vì callback tự chịu trách nhiệm kiểm tra status. Nếu không xử lý nhánh 200/416 rõ ràng, code có thể vô tình coi error body là file.

### RestClient và JDK stream: timeout cuối cùng do ai quản lý?

`ClientHttpRequestFactory` chỉ quyết định behavior của transport cụ thể. Kể cả khi có connect/response timeout, **deadline toàn bộ quá trình đọc file từ HTTP đến disk** cần được đo ở tầng download operation. Với file lớn, thêm cancellation/interrupt có thể đóng stream, read-progress timeout hoặc bounded worker pool; không coi `socketTimeout=5s` là toàn operation deadline.

## 13. Spring `WebClient`: `DataBuffer`, backpressure và file staging

Spring `WebClient`/Reactor Netty phù hợp với streaming, nhưng nếu gọi `bodyToMono(byte[].class)` cho file vài GiB, ứng dụng có thể buffer quá nhiều hoặc bị `DataBufferLimitException`. Với download nên dùng `bodyToFlux(DataBuffer.class)` kết hợp **giới hạn tổng bytes**, file writer và cancellation.

### Ghi single 206 range vào một staging file

Ví dụ minh họa Spring Framework 6.x với `DataBufferUtils.write(Publisher<DataBuffer>, Path, OpenOption...)`. Phần parser `ContentRanges` và checkpoint giống mục 10.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class ReactiveRangeSegmentReader {
    private final WebClient client;

    ReactiveRangeSegmentReader(WebClient client) {
        this.client = client;
    }

    Mono<Long> stage(DownloadCheckpoint checkpoint, Path stageFile) {
        return client.get()
                .uri(checkpoint.source())
                .headers(h -> {
                    h.set("Range",
                            "bytes=" + checkpoint.committedBytes() + "-");
                    h.set("If-Range", checkpoint.strongEtag());
                    h.set("Accept-Encoding", "identity");
                })
                .exchangeToMono(response -> {
                    if (response.statusCode().value() != 206) {
                        return Mono.error(new IOException(
                                "Cannot append: status "
                                        + response.statusCode().value()));
                    }

                    HttpHeaders h = response.headers().asHttpHeaders();
                    String value = h.getFirst("Content-Range");
                    if (value == null) {
                        return Mono.error(
                                new IOException("Missing Content-Range"));
                    }

                    ByteRange range;
                    try {
                        range = ContentRanges.parseSingle(value);
                    } catch (IOException badHeader) {
                        return Mono.error(badHeader);
                    }

                    if (range.first() != checkpoint.committedBytes()
                            || range.total() != checkpoint.totalBytes()
                            || !checkpoint.strongEtag().equals(h.getETag())) {
                        return Mono.error(new IOException(
                                "Unexpected offset/version"));
                    }
                    String coding = h.getFirst("Content-Encoding");
                    if (coding != null
                            && !coding.equalsIgnoreCase("identity")) {
                        return Mono.error(
                                new IOException("Unexpected compression"));
                    }
                    long declared = h.getContentLength();
                    long expected = range.length();
                    if (declared >= 0 && declared != expected) {
                        return Mono.error(
                                new IOException("Bad Content-Length"));
                    }

                    AtomicLong seen = new AtomicLong();
                    Flux<DataBuffer> bounded = response
                            .bodyToFlux(DataBuffer.class)
                            .<DataBuffer>handle((buffer, sink) -> {
                                int n = buffer.readableByteCount();
                                long already = seen.get();
                                if (n > expected - already) {
                                    DataBufferUtils.release(buffer);
                                    sink.error(new IOException(
                                            "Range body overflow"));
                                    return;
                                }
                                seen.addAndGet(n);
                                sink.next(buffer);
                            })
                            .doOnDiscard(
                                    DataBuffer.class, DataBufferUtils::release);

                    // Path overload sẽ quản lý việc ghi và giải phóng
                    // DataBuffer đã ghi theo implementation hiện hành.
                    // KHÔNG ghi thẳng vào committed .part ở bước này.
                    return DataBufferUtils.write(
                            bounded, stageFile,
                            StandardOpenOption.CREATE,
                            StandardOpenOption.TRUNCATE_EXISTING,
                            StandardOpenOption.WRITE)
                            .then(Mono.defer(() -> {
                                if (seen.get() != expected) {
                                    return Mono.error(new IOException(
                                            "Truncated range body"));
                                }
                                return Mono.just(seen.get());
                            }));
                })
                .timeout(Duration.ofSeconds(30));
    }
}
```

**Điều kiện thực tế cần xác minh:** `DataBufferUtils.write(..., Path, ...)` trả `Mono<Void>`, quản lý file channel và release các buffers được ghi trong implementation Spring hiện hành. Các overload nhận `WritableByteChannel`/`AsynchronousFileChannel` trả Flux và **không tự release** source buffers; người viết code cần đọc tài liệu theo phiên bản để tránh leak. Không áp dụng các hướng dẫn release của một overload cho tất cả overload khác nhau. <https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html>

Trên nhánh status 200/416, mẫu trả lỗi để tầng điều phối xử lý; production cần phân biệt **restart** với **revalidate** và không đọc error body vô hạn. `.timeout(30s)` ở đây bao toàn publisher HTTP+file write cho segment, nhưng tải vài GiB có thể cần deadline lớn hơn và thêm idle-progress timeout. Đừng chạy `Files.move`, `FileChannel.force` hay các thao tác disk blocking kéo dài trên Netty event loop; dùng bounded blocking scheduler hoặc async file APIs phù hợp.

### Khi nào nên dùng một `Mono<Void>` viết file?

Khi file lớn, streaming tránh nạp cả representation vào heap. Tuy nhiên, streaming **không tự bảo đảm**:

- Giới hạn tổng bytes phải đếm trong pipeline (như ví dụ).
- Header validator phải được kiểm tra **trước khi mở stage file và subscribe body**.
- Một part không hợp lệ phải bị xóa hoặc giữ ở trạng thái không được publish.
- Backpressure của file writer không đồng nghĩa có disk quota; cần cap tổng và kiểm soát free space.
- Nhiều downloads đồng thời cần bulkhead, queue hữu hạn và giới hạn connection pool.
- HTTP/2 cancellation không được vô tình hủy các streams hợp lệ của cùng connection khi transport có thể reset từng stream.

Nếu connector tự giải nén response, `DataBuffer` có thể chứa bytes **sau giải nén**, khác byte offsets của selected representation. Với resume identity representation, cần xác nhận transport không áp dụng transparent decompression bất ngờ; `Accept-Encoding: identity` một mình không là bằng chứng đầy đủ.

## 14. Multi-range, tải song song và `multipart/byteranges`

Range cho phép tải nhiều phần, nhưng song song làm rủi ro hợp nhất tăng đáng kể.

### Tải nhiều dải trong một request

```http
GET /big.bin HTTP/1.1
Range: bytes=0-999,2000-2999
If-Range: "v9"
```

Server có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=abc123

--abc123
Content-Type: application/octet-stream
Content-Range: bytes 0-999/10000

<1000 bytes>
--abc123
Content-Type: application/octet-stream
Content-Range: bytes 2000-2999/10000

<1000 bytes>
--abc123--
```

Body response lúc này chứa **MIME boundary và per-part headers**. Không được ghi toàn bộ body vào file tại offset 0 hoặc append nguyên body: boundaries không phải dữ liệu file.

Nếu thực sự cần hỗ trợ multipart, parser phải:

1. Giới hạn số parts và tổng body bytes.
2. Parse boundary/headers an toàn, không dựa vào newline trong file nhị phân.
3. Kiểm tra `Content-Range` **cho từng part**.
4. Xác minh tổng length/ETag/representation của tất cả parts.
5. Reject overlap/gap trái policy và mọi part vượt phạm vi yêu cầu.
6. Ghi từng part vào đúng offset trên file staging, không lộ dữ liệu trước verify.

Trong nhiều hệ thống tích hợp, lựa chọn an toàn nhất là **một range cho mỗi GET**. Không buộc phải triển khai multipart nếu chỉ cần resume từ N.

### Song song nhiều single-range requests

Ví dụ file 1 GiB chia bốn phần:

| Worker | Request | Kích thước kỳ vọng |
| --- | --- | ---: |
| A | `bytes=0-268435455` | 256 MiB |
| B | `bytes=268435456-536870911` | 256 MiB |
| C | `bytes=536870912-805306367` | 256 MiB |
| D | `bytes=805306368-1073741823` | 256 MiB |

**Tất cả workers phải pin cùng strong ETag và content coding**, dùng dải không overlap, kiểm tra per-range bytes và total, ghi bằng positional writes/segment files. File chỉ được publish sau khi **mọi part đầy đủ và whole-file digest đúng**.

Một worker nhận 200 vì ETag đổi phải làm **toàn download thất bại/restart theo version mới**, không giữ ba parts từ version cũ và chèn một phần mới. Nếu dùng positional `FileChannel.write(buffer, offset)`, cần quản lý concurrent writes và completion manifest; việc preallocate file length không biến các vùng chưa tải thành dữ liệu hợp lệ.

### Song song không phải luôn nhanh hơn

- Server có thể giới hạn số connections/ranges trên một account.
- HTTP/2 multiplexing có thể khiến requests chia sẻ cùng TCP connection.
- Mỗi worker tạo retries làm tăng load và khó dự đoán deadline.
- Băng thông/CPU/disk I/O và TCP congestion control có thể là nút thắt.
- CDNs có thể trả các edge versions khác nhau nếu validator/Cache-Control không nhất quán.
- Các tài nguyên động có thể không hỗ trợ strong ETag hoặc random access.

Hãy bật song song chỉ khi đã chứng minh **provider contract ổn định, file đủ lớn và lợi ích đáng kể** qua benchmark; mặc định sequential resumable GET thường đơn giản và đáng tin cậy hơn.

## 15. Bảo mật, timeout, retry và quản lý tài nguyên khi tải file

Tải tiếp là một workflow **nhiều requests**, nên phải giữ an toàn từ request đầu đến final artifact.

### Timeout phải bao phủ cả quá trình ghi xuống đĩa

| Thời gian/ngân sách | Áp dụng cho |
| --- | --- |
| DNS/connect/TLS | Mở kết nối đến provider/proxy |
| Connection acquire | Đợi slot của HTTP client pool |
| Time to first byte | Đợi response đầu tiên |
| Idle read/progress timeout | Đợi thêm dữ liệu trong download stream |
| Per-attempt absolute deadline | HTTP + body read + disk write của một attempt |
| Logical download deadline | Toàn bộ attempts, backoff, restart và verify |
| Disk quota và decoded bytes | Giới hạn file/segments trên đĩa; không chỉ heap |
| Concurrent downloads | Tránh cạn pool/disk/file descriptors |

Một server gửi **1 byte/giây** có thể không vi phạm read-idle timeout 5 giây, nhưng giữ connection hàng ngày. Đặt **deadline tuyệt đối** hoặc minimum sustained throughput trong cửa sổ phù hợp, có grace period theo SLA của file lớn. Với JDK `BodyHandlers.ofInputStream()`, `HttpRequest.timeout` không phải bằng chứng rằng mọi blocking `InputStream.read()` của ứng dụng sẽ dừng theo full-body deadline; cần cơ chế cancellation/close stream đã kiểm thử.

### Retry chỉ khi biết xử lý dữ liệu đã nhận

- Với GET idempotent, retry sau transient network error có thể phù hợp nếu còn deadline/budget.
- **Không** retry một response `206` có start offset sai hoặc ETag mismatch rồi cố append lại; coi là protocol/representation mismatch.
- Khi body nhận một phần và mất kết nối, chỉ commit prefix **đã được đảm bảo** qua checkpoint strategy; không advance offset bằng số bytes mạng báo nếu chưa sync.
- Với 429/503, tôn trọng `Retry-After` và giới hạn attempts; không cho mỗi worker trong parallel downloader retry vô hạn.
- Một lỗi checksum cuối cùng là **integrity failure**, không nên retry tail tùy tiện; có thể restart toàn file và điều tra server/storage.
- Nếu provider tạo export qua POST trước khi trả download URL, **POST tạo export** cần idempotency/operation ID riêng; GET Range sau đó là một giai đoạn khác.

### SSRF, redirects và signed download URLs

Đừng cho người dùng đưa một URL tùy ý vào downloader có Bearer token của provider:

1. Kiểm tra HTTPS scheme, port, hostname/origin allowlist và account ownership.
2. Ngăn internal/loopback/link-local/metadata IP access theo egress policy, kể cả khi DNS có thể thay đổi.
3. Tắt hoặc tự kiểm soát redirect. Một HTTP 302/307 sang host mới có thể chuyển credentials hoặc tải nội dung không thuộc resource ban đầu.
4. Với presigned URL của object store, kiểm tra destination policy và **không** gắn Bearer token nhà cung cấp sang host khác; signed query thường đã là credential.
5. Không log raw presigned URL, Authorization, cookies hoặc response body.
6. Khi URL hết hạn trong lúc resume, cần xin **URL mới cho cùng immutable object/version** từ provider; không tự giả định URL mới trỏ tới cùng bytes.

### Disk và filesystem security

- Download vào một thư mục riêng đã được phê duyệt, khóa theo `downloadId`; không nhận `filename` từ `Content-Disposition` làm path trực tiếp.
- Loại bỏ path traversal, symlink/hardlink abuse và conflicts giữa tenants.
- Đặt max file bytes, max staging bytes, max concurrent downloads và free-space reserve.
- Dùng temporary file, fsync theo durability policy và atomic rename sau verify.
- Dọn dẹp stale segment files khi attempt bị cancel; có retention riêng cho partial files nhằm hỗ trợ resume.
- File checksum thất bại phải quarantine hoặc xóa, không đưa vào downstream parser/import pipeline.
- Phân biệt download thành công với nghiệp vụ xử lý file thành công; downstream import phải có operation ID/idempotency riêng.

### Metrics cần theo dõi

Các metric/structured logs hữu ích: `download.bytes_committed`, `download.bytes_retried`, `download.resume_attempts`, `download.range_mismatch`, `download.etag_changed`, `download.checksum_failure`, `download.restart_from_zero`, `download.partial_age`, throughput MiB/s, pool active/pending, disk usage, p95/p99 elapsed. Dùng labels có cardinality thấp như provider/operation/failure class; không gắn raw URLs, ETags tùy ý, tenant user IDs hoặc signed credentials vào metric labels.

**Đo tỉ lệ resume hiệu quả bằng bytes tiết kiệm được**, không chỉ bằng số response 206. Một logic sai có thể báo "resume success" dù file cuối bị ghép nhầm phiên bản.


## 16. Kiểm thử tải tiếp bằng MockWebServer: 206, 200, 416 và file đổi phiên bản

Một bài test đúng cần chạy **HTTP server thật trong tiến trình test**. Chỉ mock hàm parse `Content-Range` sẽ bỏ sót response framing, stream EOF, connection reset và việc server bỏ qua `Range` khi validator thay đổi.

Với JUnit Jupiter, OkHttp MockWebServer 4.x và JDK `HttpClient`, có thể tạo fake server phục vụ một artifact có ETag thay đổi được.

### Dispatcher mô phỏng chính xác `If-Range`

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicReference;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okio.Buffer;

final class VersionedArtifactDispatcher extends Dispatcher {
    record Version(byte[] bytes, String strongEtag) {}

    private final AtomicReference<Version> current =
            new AtomicReference<>(
                    new Version("HELLO-WORLD".getBytes(
                            StandardCharsets.US_ASCII), "\"v17\""));

    void replace(String newBody, String newEtag) {
        current.set(new Version(newBody.getBytes(
                StandardCharsets.US_ASCII), newEtag));
    }

    @Override
    public MockResponse dispatch(RecordedRequest request) {
        Version selected = current.get();
        String range = request.getHeader("Range");
        String ifRange = request.getHeader("If-Range");

        MockResponse base = new MockResponse()
                .addHeader("ETag", selected.strongEtag())
                .addHeader("Accept-Ranges", "bytes")
                .addHeader("Content-Type", "application/octet-stream");

        // Không có Range hoặc If-Range không khớp:
        // gửi TOÀN BỘ representation mới, không phải 206.
        if (range == null
                || !selected.strongEtag().equals(ifRange)) {
            return base.setResponseCode(200)
                    .setBody(new Buffer().write(selected.bytes()));
        }

        if (!range.matches("^bytes=[0-9]+-$")) {
            return base.setResponseCode(400);
        }

        long start;
        try {
            start = Long.parseLong(
                    range.substring("bytes=".length(),
                            range.length() - 1));
        } catch (NumberFormatException invalid) {
            return base.setResponseCode(400);
        }

        int total = selected.bytes().length;
        if (start >= total) {
            return base.setResponseCode(416)
                    .addHeader("Content-Range", "bytes */" + total);
        }

        int begin = Math.toIntExact(start);
        int last = total - 1;
        byte[] slice = Arrays.copyOfRange(
                selected.bytes(), begin, total);

        return base.setResponseCode(206)
                .addHeader("Content-Range",
                        "bytes " + begin + "-" + last + "/" + total)
                .setBody(new Buffer().write(slice));
    }
}
```

Bộ giả lập chỉ dùng **một resource nhỏ** để làm rõ semantics. Nó không giả lập toàn bộ HTTP caching, multi-range, ETag algorithms hoặc intermediary behavior. Nó trả 200 khi `If-Range` khác ETag nhằm mô phỏng hành vi server tuân thủ RFC 9110.

### Test 1: 206 đúng offset và cùng ETag mới được append

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RangeDownloaderTest {
    @Test
    void resumesOnlyTheMissingBytes(@TempDir Path directory)
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.setDispatcher(new VersionedArtifactDispatcher());
            server.start();

            Path part = directory.resolve("artifact.part");
            Files.write(part, "HELLO-".getBytes(
                    StandardCharsets.US_ASCII));

            DownloadCheckpoint checkpoint = new DownloadCheckpoint(
                    server.url("/file").uri(),
                    part, "\"v17\"", 11L, 6L);

            var downloader = new RangeDownloader(
                    HttpClient.newHttpClient());
            ResumeResult result = downloader.resumeOneSegment(checkpoint);

            assertEquals(ResumeDecision.APPENDED, result.decision());
            assertEquals(11L, result.newCommittedBytes());
            assertEquals("HELLO-WORLD",
                    Files.readString(part, StandardCharsets.US_ASCII));

            var captured = server.takeRequest();
            assertEquals("bytes=6-", captured.getHeader("Range"));
            assertEquals("\"v17\"", captured.getHeader("If-Range"));
            assertEquals("identity",
                    captured.getHeader("Accept-Encoding"));
        }
    }
}
```

Trong bộ test nhỏ, segment được stage, kiểm tra độ dài rồi append, kết quả 11 bytes đúng như expected. Ở production, bước tiếp theo là **persist checkpoint ở 11 bytes**, verify digest/finalize theo workflow mục 7–11. Test sử dụng HTTP trên localhost để kiểm tra Range; **production phải sử dụng HTTPS và host allowlist**.

### Test 2: ETag đổi → server trả 200, file cũ không được append

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class VersionChangeTest {
    @Test
    void doesNotAppendAfterVersionChanged(@TempDir Path directory)
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            VersionedArtifactDispatcher dispatcher =
                    new VersionedArtifactDispatcher();
            dispatcher.replace("GOODBYE-WORLD", "\"v18\"");
            server.setDispatcher(dispatcher);
            server.start();

            Path part = directory.resolve("artifact.part");
            Files.write(part, "HELLO-".getBytes(
                    StandardCharsets.US_ASCII));

            var checkpoint = new DownloadCheckpoint(
                    server.url("/file").uri(),
                    part, "\"v17\"", 11L, 6L);

            var result = new RangeDownloader(HttpClient.newHttpClient())
                    .resumeOneSegment(checkpoint);

            assertEquals(ResumeDecision.RESTART_FROM_ZERO,
                    result.decision());
            assertEquals("HELLO-",
                    Files.readString(part, StandardCharsets.US_ASCII));

            // Caller phải tạo download mới với ETag "v18" từ byte 0.
            // Tuyệt đối không append "GOODBYE-WORLD" vào "HELLO-".
        }
    }
}
```

Lần gửi đầu có partial của v17; fake server đã chuyển sang v18. Vì `If-Range: "v17"` không khớp, response `200` mang full body v18. Downloader đóng body và báo `RESTART_FROM_ZERO`; không hủy part cũ trước khi có chính sách restart/retention. Đây là case chủ chốt để ngăn **ghép nhầm file**.

### 416 và truncated response

Các kiểm thử còn lại nên có:

- Local checkpoint ở offset vượt server total → server `416 Content-Range: bytes */N`; downloader trả `REVALIDATE`, **không** tự coi COMPLETE.
- Server trả `206 Content-Range: bytes 7-10/11` khi client yêu cầu từ 6 → phải reject, file part không đổi.
- Response 206 thiếu/mismatch ETag → reject theo policy của ví dụ.
- Response 206 khai báo 5 bytes nhưng body chỉ chứa 3 bytes → reject và xóa staged segment.
- Server gửi body dài hơn `Content-Range` hoặc `Content-Encoding: gzip` trái identity contract → reject.
- Server trả 200 dù `If-Range` khớp vì bỏ qua Range → restart, **không** append.
- Gửi `W/"v17"` làm checkpoint strong ETag → constructor từ chối.
- File part dài hơn `committedBytes` → từ chối cho đến khi crash-recovery/truncate an toàn.

### Test lỗi mạng giữa body bằng SocketPolicy

MockWebServer có các `SocketPolicy` để mô phỏng ngắt connection trước/trong response. Ví dụ:

```java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

// Trong test cụ thể, chọn policy phù hợp với phiên bản MockWebServer.
// Trả headers và một phần body rồi ngắt socket.
MockResponse interrupted = new MockResponse()
        .setResponseCode(206)
        .addHeader("ETag", "\"v17\"")
        .addHeader("Content-Range", "bytes 6-10/11")
        .setBody("WORLD")
        .setSocketPolicy(SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY);
```

Kiểm tra expected behavior phải dựa trên **số bytes thực client đọc**, không mặc định disconnect luôn xảy ra tại đúng byte boundary trên mọi transport. Nếu response body mới nhận một phần rồi IOException, downloader phải giữ committed checkpoint cũ, xóa staging file và không publish artifact. Chạy thêm một request lành sau lỗi để chứng minh connection pool phục hồi.

### Ma trận kiểm thử tổng hợp

| Kịch bản | Kết quả cần chứng minh |
| --- | --- |
| GET đầu trả 200, EOF đúng length | File tạm đầy đủ; verify/publish |
| 206 đúng offset/ETag/total | Append đúng bytes, checkpoint tiến lên |
| 200 khi đang resume | Restart từ 0, không append |
| 416 và local size = total | Chỉ finalize nếu validator/hash đủ chứng cứ |
| Weak ETag hoặc không validator | Không dùng `If-Range` mù quáng |
| Content-Range sai, lặp, thiếu hoặc overflow | Reject/không commit |
| 206 body ngắn hoặc dài | Reject, staging cleanup |
| Gzip representation so với identity partial | Không trộn byte offsets |
| Concurrent workers | Khóa file/commit vùng ghi không chồng |
| Crash sau append trước checkpoint | Recovery về last committed offset |
| Crash sau checkpoint nhưng thiếu file bytes | Phát hiện corrupt state |
| Server đổi ETag trong lúc tải | Không ghép segments khác version |
| Signed URL hết hạn và đổi host | Không forward credentials, xác minh cùng version |
| GET 429/503 với Retry-After | Backoff trong deadline/budget |
| TLS/proxy/connection reset | Phân loại lỗi và thử tiếp không mất integrity |
| SHA-256 cuối không khớp | Quarantine/file không được publish |
| Disk đầy hoặc user cancel | Cleanup stage, không làm hỏng committed prefix |
| Multipart/byteranges bất ngờ | Reject nếu không hỗ trợ parser |
| 10 parallel downloads gần disk quota | Không vượt concurrency/quota policy |

## 17. Bài tập tình huống: tải bản sao kê giữa hai lần deploy

Một hệ thống kế toán tải `statement.csv` từ đối tác mỗi đêm. File được sinh lại tại **cùng URI** khi job export của đối tác hoàn tất. Đêm nay file dài 600 MiB.

- 01:00: Client bắt đầu GET, nhận `ETag: "export-2026-12-10-A"` và tải được 350 MiB.
- 01:07: Mất kết nối; client lưu `statement.part`, checkpoint offset `367001600`.
- 01:10: Đối tác deploy lại job, ghi đè file bằng một bản sửa nội dung cùng URI, ETag `"export-2026-12-10-B"`; tổng length có thể vẫn là 600 MiB.
- 01:12: Client restart và muốn nối phần còn lại. Một người đề nghị gửi `Range: bytes=367001600-` mà không có `If-Range` vì "file dài bằng nhau".

### Vì sao đề xuất trên sai?

Hai versions A/B có thể cùng kích thước nhưng khác từng byte. Nếu client dùng Range đơn độc, server có thể trả 206 chứa tail của **B**, và kết quả local trở thành head(A)+tail(B). Kích thước cuối vẫn 600 MiB, parse CSV có thể thành công, nhưng dữ liệu không khớp bất kỳ statement hợp lệ nào.

**Thiết kế đúng**:

1. Checkpoint gắn với identity của report, strong ETag A, coding `identity` và offset đã commit.
2. Resume dùng `Range: bytes=367001600-`, `If-Range: "export-2026-12-10-A"` và `Accept-Encoding: identity`.
3. Server có ETag B, trả `200 OK` bản B đầy đủ theo If-Range semantics.
4. Client **không append**. Tạo file temp mới và checkpoint B, download từ 0.
5. Khi nhận đủ bytes, xác minh tổng length và SHA-256 từ trusted manifest nếu partner cung cấp.
6. Chỉ publish file B sau khi verify và atomic move; file A partial có thể được loại theo retention policy.
7. Ghi audit rằng download A bị superseded; không tự kết luận export bị lỗi nghiệp vụ.
8. Nếu yêu cầu bất biến dữ liệu giữa các jobs, thiết kế partner API cấp **immutable export ID/versioned download URL** thay vì luôn overwrite cùng một URI.

### Một biến thể khó hơn

Server B gửi 206 với `Content-Range: bytes 367001600-629145599/629145600` nhưng **không echo ETag**, mặc dù client đã gửi `If-Range: "A"`. Theo policy chặt trong ví dụ Java, phải **từ chối** vì không đủ xác nhận; không chỉ vì status 206 và offset đúng mà append. Nếu API không echo ETag theo contract, cần chiến lược xác minh thay thế đã được chứng minh (immutable versioned URL, strong validator qua conditional metadata và integrity manifest) hoặc restart, **không** tự hạ chính sách về “tin mọi 206”.

### Câu hỏi tự kiểm tra

1. `Range: bytes=0-99` chứa bao nhiêu byte? Vì sao?
2. `Range: bytes=-200` khác `bytes=200-` thế nào?
3. Khi request từ offset 500, HTTP 206 có `Content-Range: bytes 501-999/1000`, có được append không?
4. Vì sao HTTP 200 trong một resume request **không** được append?
5. Một response 416 kèm `bytes */1000` có chứng minh local file 1000 bytes hợp lệ không?
6. Strong ETag khác weak ETag ở mức bảo đảm nào?
7. Tại sao không được dùng `If-Range: W/"v1"`?
8. `If-Range` khác `If-Match` trong response khi validator đổi ra sao?
9. Vì sao HEAD rồi Range GET riêng có thể bị race?
10. Nếu bật transparent gzip, Range offsets có luôn bằng số bytes JSON đã giải nén không?
11. Khi nào checkpoint đã cam kết có thể khác `Files.size(part)`?
12. Vì sao phải stage/verify segment trước khi append?
13. `Content-Length: 300` và `Content-Range: bytes 700-999/1000` mô tả hai loại độ dài nào?
14. Tại sao không thể dùng `multipart/byteranges` body làm file raw?
15. Khi tải bốn ranges song song, cần những bất biến nào trước khi publish?
16. Vì sao ETag không thay được SHA-256/signature?
17. Khi WebClient trả DataBuffer, phải chú ý gì về backpressure, release và decompression?
18. Nếu signed URL chuyển sang host khác, có được forward Bearer token ban đầu không?
19. Nếu offset đã bằng total, bước tiếp theo phải làm gì?
20. File GET thành công nhưng downstream import tạo side effect, có nên dùng lại downloadId làm idempotency key một cách vô điều kiện không?

**Gợi ý:** (1) 100 byte, end inclusive. (2) Suffix 200 bytes cuối vs từ offset 200. (3) Không, lệch 1 byte. (4) 200 là full representation. (5) Không, cần version/integrity. (6) Strong validator dùng cho byte-equivalence; weak chỉ semantic equivalence. (7) RFC cấm. (8) If-Range thường trả full 200; If-Match thất bại 412. (9) Resource có thể đổi giữa requests. (10) Không. (11) Crash trước commit checkpoint. (12) Tránh ghi bytes sai/chưa đủ vào committed file. (13) Part length và total representation length. (14) Có MIME boundaries/per-part headers. (15) Cùng ETag/variant/total, không overlap, đủ bytes, hash đúng. (16) ETag opaque không phải cryptographic digest. (17) Giới hạn bytes, release buffers, kiểm tra coding. (18) Không. (19) Verify/finalize hoặc revalidate, không suy ra 416 = success. (20) Không; idempotency của download và import là hai hợp đồng riêng.


## 18. Checklist triển khai và tài liệu tham khảo

### Checklist trước khi cho phép resume ở production

- [ ] Xác định download operation/resource identity: tenant, provider, approved URI, credentials và immutable export ID nếu có.
- [ ] Dùng `Range: bytes=N-` với **zero-based inclusive offsets**; không nhầm prefix, suffix và open-ended ranges.
- [ ] Kiểm tra `200`, `206`, `416` riêng; không coi mọi 2xx là response có thể append.
- [ ] Với single 206, validate **Content-Range first/end/total**, start đúng committed offset, part bytes đúng length.
- [ ] Không nối `multipart/byteranges` nếu chưa có parser/limits và logic positional writes riêng.
- [ ] Giữ **strong ETag** của cùng selected representation; tuyệt đối không dùng weak ETag trong `If-Range`.
- [ ] Khi server trả 200 trong resume, **restart từ 0** vào một file temp mới; không append.
- [ ] Khi nhận 416, đối chiếu Content-Range total, checkpoint, validator/hash; không tuyên bố hoàn tất chỉ từ status.
- [ ] Chỉ dùng HTTP-date trong If-Range khi nó là strong validator và không có ETag, theo RFC 9110.
- [ ] Gửi `Accept-Encoding: identity` nếu cần offsets theo raw file; kiểm tra Content-Encoding và transport decompression thực tế.
- [ ] Không mặc định Content-Length là total file size; phân biệt độ dài part trong 206 với tổng Content-Range.
- [ ] Checkpoint bền vững gồm strong validator, source identity, content coding, total, committed bytes và partial file; lưu atomically.
- [ ] Khi crash, phát hiện part size lệch committed offset; truncate tail hoặc reject, không resume ở offset không được cam kết.
- [ ] Download segment vào file tạm, kiểm tra đủ bytes/metadata trước khi append vào committed part.
- [ ] Đặt disk/byte cap, per-attempt và total deadline, idle-progress timeout, retry budget và concurrency bounds.
- [ ] Hủy/đóng stream và xóa staging file khi body EOF sớm, server trả sai header hoặc caller cancel.
- [ ] Trên Spring WebClient, tránh buffer file lớn trong `bodyToMono(byte[].class)`; dùng DataBuffer streaming với release đúng overload.
- [ ] Không để absolute URL/redirect đưa Bearer token sang origin lạ; bảo vệ SSRF, symlinks, filename và signed URLs.
- [ ] Nếu tải nhiều ranges song song, đảm bảo không overlap/gap, cùng strong validator, cùng total/coding và kiểm tra whole-file digest.
- [ ] Sau khi nhận đủ bytes, xác minh checksum/signature từ trusted manifest nếu cần, sync và atomic publish.
- [ ] Với thao tác POST tạo export/job, dùng idempotency riêng; GET Range không giải quyết UNKNOWN outcome của POST.
- [ ] Test 206 chuẩn, 200 khi version đổi, 416, missing/malformed Content-Range, weak ETag, gzip, truncated body, crash-recovery và disk full.
- [ ] Ghi metrics attempts, bytes saved, version conflicts, partial age và checksum failures mà không log raw tokens/presigned URLs.

### Những sai lầm nên nhận ra ngay khi review code

| Anti-pattern | Rủi ro | Cách thay |
| --- | --- | --- |
| `Files.newOutputStream(part, APPEND)` cho mọi 2xx | Append nguyên 200 full response vào part | Chỉ append validated single-range 206 |
| `offset = Files.size(part)` trong mọi trường hợp | Sử dụng bytes chưa commit hoặc do writer khác thêm | Dùng committed checkpoint + recovery/locking |
| Chỉ so sánh length | Hai versions khác bytes nhưng bằng total | Strong ETag/immutable version + checksum |
| Dùng `If-Range: W/"x"` | Weak tag không đủ, không hợp lệ theo RFC | Strong ETag hoặc restart |
| HEAD trước rồi Range GET không có precondition | Race giữa HEAD và GET | If-Range trên chính GET |
| Bật gzip rồi nối decoded chunks theo encoded Range offsets | Representation không còn cùng hệ tọa độ | Identity coding hoặc protocol riêng |
| Trả COMPLETE ngay khi nhận 416 | File local có thể sai version/hỏng | Validator + digest + recovery |
| Bỏ qua Content-Range trong 206 | Gap/overlap/offset mismatch | Parse và validate chặt |
| Download entire file vào `byte[]` | Cạn heap cho artifact lớn | Streaming đến disk quota |
| Retry mọi response 206 sai protocol | Tiếp tục nhận bytes không đáng tin | Abort/restart/điều tra |
| Bỏ kiểm tra `Location` redirect | SSRF và credential exfiltration | Per-origin allowlist và không forward token |
| Ghi file final trực tiếp trước khi verify | Caller đọc file dở hoặc trộn version | Stage, validate, atomic publish |

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — sections 8.8 (validators), 13 (conditional requests), 14 (Range/If-Range/Content-Range), 15.3.7 (206) và 15.5.17 (416).
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — caching, validators và combination of partial responses.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — HTTP message framing và Content-Length.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — streaming/data frames, multiplexing và HTTP semantics ở HTTP/2.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) — `Content-Digest`/`Repr-Digest` và representation/content integrity fields.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP requests, TLS, redirects và connection management.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofInputStream`, `ofFile` và body consumption.
- [Java SE — java.nio.file.Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html) — stream IO, temporary files và atomic file moves.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient `exchange` và request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive client response lifecycle và streaming.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — `DataBufferUtils.write`, pooled buffers và resource release.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — HTTP connection pool, timeout và streaming.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — HTTP fault simulation dùng cho unit/integration tests.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — kiểm soát endpoint và redirects cho outbound downloads.
