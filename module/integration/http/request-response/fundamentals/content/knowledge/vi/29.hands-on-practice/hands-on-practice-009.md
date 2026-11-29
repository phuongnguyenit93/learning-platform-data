# Tải tệp theo Range, tiếp tục tải và phát hiện biểu diễn đã thay đổi

> **Thực hành tổng hợp — HTTP request–response.** Bài này theo dõi toàn bộ hành trình client gửi yêu cầu tải một phần tài nguyên, server chọn biểu diễn để trả về, client lưu dữ liệu rồi tiếp tục tải khi kết nối gián đoạn. Trọng tâm là quyết định **khi nào có thể nối các byte đã tải** và **khi nào bắt buộc tải lại từ đầu**.

## 1. Mục tiêu và sản phẩm cuối

Sau bài thực hành, bạn cần có khả năng:

1. Đọc URL, method, request header, status code, response header và response body của một lượt tải tệp.
2. Giải thích ý nghĩa của `Range`, `Accept-Ranges`, `206 Partial Content`, `Content-Range`, `200 OK`, `416 Range Not Satisfiable` và `Content-Length`.
3. Tải một đoạn byte, tiếp tục tải bằng `Range` và xác minh tệp ghép có nội dung giống bản đầy đủ.
4. Dùng **strong ETag** với `If-Range` để phát hiện biểu diễn đã đổi, kể cả khi kích thước tệp không đổi.
5. Quyết định đúng khi server bỏ qua `Range`, khi offset vượt quá kích thước tài nguyên, hoặc khi truyền tải bị ngắt.
6. Nêu ảnh hưởng của chuyển hướng, cache, content negotiation, content coding và phiên bản HTTP đến quy trình tải tiếp.

**Sản phẩm nộp:** một bảng ghi kết quả cho các lượt yêu cầu, hai tệp `part.bin` và `tail.bin`, tệp `resumed.bin` ghép đúng, cùng lời giải cho tình huống biểu diễn thay đổi. Không cần triển khai một trình tải xuống hoàn chỉnh để đạt mục tiêu; phần cuối cung cấp thuật toán đủ chặt để mở rộng thành trình tải thực tế.

## 2. Kiến thức nền cần dùng

### 2.1. Range nói về byte của *biểu diễn được chọn*

Client có thể gửi:

```http
GET /file HTTP/1.1
Host: 127.0.0.1:8765
Range: bytes=0-9
```

`bytes=0-9` lấy **10 byte**: vị trí bắt đầu từ 0, vị trí kết thúc 9 **được tính vào kết quả**. Tương tự, `bytes=10-` nghĩa là từ byte thứ 10 đến hết; `bytes=-5` nghĩa là 5 byte cuối. Các vị trí này áp dụng cho dãy byte của **biểu diễn HTTP được chọn**, không phải số ký tự Unicode, số dòng hay vị trí byte tùy ý của một nội dung đã giải nén.

Một server có hỗ trợ yêu cầu này có thể trả về:

```http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
ETag: "v1"
Content-Type: application/octet-stream
Content-Range: bytes 0-9/26
Content-Length: 10

ABCDEFGHIJ
```

Ở đây, `Content-Range: bytes 0-9/26` cho biết khoảng trả về là 0–9, trong biểu diễn dài tổng cộng 26 byte. `Content-Length: 10` mô tả kích thước **body của phản hồi này**, không phải toàn bộ tệp. Header `Accept-Ranges: bytes` báo server có hỗ trợ đơn vị `bytes`, nhưng chỉ là tín hiệu khả năng; client vẫn phải kiểm tra **status và body thực nhận**.

Những phản hồi quan trọng:

| Tình huống | Status thường gặp | Hành động đúng |
| --- | --- | --- |
| Server chấp nhận một khoảng byte | `206 Partial Content` | Kiểm tra `Content-Range` rồi mới lưu/ghép byte. |
| Không gửi `Range`, server bỏ qua `Range`, hoặc `If-Range` không khớp | `200 OK` | Xử lý body như **một biểu diễn đầy đủ**; tuyệt đối không nối vào phần cũ. |
| Khoảng byte không thỏa mãn, chẳng hạn bắt đầu sau cuối tệp | `416 Range Not Satisfiable` | Đọc `Content-Range: bytes */N` nếu có; kiểm tra lại offset, validator và trạng thái tệp. |
| Lỗi mạng, lỗi máy chủ, kết nối đứt giữa body | Có thể không có phản hồi hoàn chỉnh hoặc là `5xx` | Giữ phần đã được xác minh, kiểm tra số byte thực nhận rồi thử lại an toàn. |

`416` không đồng nghĩa tệp địa phương chắc chắn đã hoàn tất: phiên bản tài nguyên có thể đã thay đổi hoặc server có thể hành xử khác dự kiến. Ngoài ra, server được phép **bỏ qua** một `Range` hợp lệ và trả về `200`.

### 2.2. Vì sao cần If-Range?

Giả sử client đã lưu 10 byte đầu từ phiên bản A. Trong lúc kết nối gián đoạn, server thay tài nguyên bằng phiên bản B cùng URL. Nếu client chỉ gửi `Range: bytes=10-`, server có thể gửi các byte còn lại của B; nối A + B sẽ tạo ra tệp sai mà **độ dài vẫn hợp lệ**.

`ETag: "v1"` trong bài là một **strong entity tag**: giá trị không có tiền tố `W/`. Client lưu validator này khi nhận phần đầu rồi gửi:

```http
GET /file HTTP/1.1
Host: 127.0.0.1:8765
Range: bytes=10-
If-Range: "v1"
```

- Nếu biểu diễn vẫn khớp validator, server có thể trả `206` cho các byte còn lại.
- Nếu biểu diễn đã đổi, server bỏ qua `Range` và gửi `200` cùng biểu diễn mới đầy đủ. Client phải **thay thế** bản cũ, không nối.
- `If-Range` hỗ trợ strong ETag hoặc HTTP-date đủ điều kiện làm validator mạnh. Client **không được** dùng weak ETag như `W/"v1"` trong `If-Range`. Ưu tiên strong ETag vì mốc thời gian `Last-Modified` đôi khi không phân biệt được các lần cập nhật gần nhau.

`If-Range` có ý nghĩa riêng với `Range`. Đừng nhầm với `If-None-Match`: header đó kiểm tra tính mới của bản cache và có thể dẫn đến `304 Not Modified`, vốn **không có body để nối thêm**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /file + Range: bytes=0-9
    S-->>C: 206 + Content-Range: 0-9/26 + ETag: "v1"
    Note over C: Lưu 10 byte và strong ETag "v1"
    C->>S: GET /file + Range: bytes=10- + If-Range: "v1"
    alt Biểu diễn vẫn là v1
        S-->>C: 206 + Content-Range: 10-25/26
        Note over C: Kiểm tra và ghép phần còn lại
    else Biểu diễn chuyển sang v2
        S-->>C: 200 + toàn bộ 26 byte của v2
        Note over C: Bỏ phần cũ, thay bằng v2
    end
```

## 3. Chuẩn bị môi trường thực hành tái lập được

**Cần có:** Node.js hỗ trợ module built-in `node:http` và `node:fs`, một terminal chạy máy chủ, một terminal chạy client, và `curl`. Các lệnh client dưới đây viết cho **Windows PowerShell**: dùng `curl.exe` để tránh nhầm bí danh `curl` của PowerShell cũ. Trên Linux/macOS có thể thay `curl.exe` bằng `curl` và dùng cú pháp shell tương ứng.

Tạo một thư mục riêng, chẳng hạn `http-range-lab`. Trong thư mục đó, tạo file `range-lab.js` với nội dung:

```javascript
const http = require("node:http");

const versions = [
  Buffer.from("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ascii"),
  Buffer.from("abcdefghijklmnopqrstuvwxyz", "ascii"),
];
let current = 0;

const server = http.createServer((req, res) => {
  // Endpoint quản trị chỉ dùng trong phòng lab để đổi phiên bản.
  if (req.method === "POST" && req.url === "/flip") {
    current = 1 - current;
    res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Now serving v" + (current + 1) + "\n");
    return;
  }

  if (req.url !== "/file") {
    res.writeHead(404);
    res.end();
    return;
  }
  if (req.method !== "GET" && req.method !== "HEAD") {
    res.writeHead(405, { Allow: "GET, HEAD" });
    res.end();
    return;
  }

  const payload = versions[current];
  const etag = '"' + "v" + (current + 1) + '"';
  const common = {
    ETag: etag,
    "Accept-Ranges": "bytes",
    "Content-Type": "application/octet-stream",
    "Cache-Control": "no-store",
  };

  if (req.method === "HEAD") {
    res.writeHead(200, { ...common, "Content-Length": payload.length });
    res.end();
    return;
  }

  const range = req.headers.range;
  const ifRange = req.headers["if-range"];
  // Lab hỗ trợ một khoảng byte và strong ETag; range nhiều phần
  // hoặc định dạng không hỗ trợ sẽ được bỏ qua (trả 200).
  const match = typeof range === "string"
    ? /^bytes=(\d*)-(\d*)$/.exec(range)
    : null;

  if (
    match &&
    (match[1] !== "" || match[2] !== "") &&
    (!ifRange || ifRange === etag)
  ) {
    const start = match[1] === ""
      ? Math.max(0, payload.length - Number(match[2]))
      : Number(match[1]);
    const end = match[1] === ""
      ? payload.length - 1
      : (match[2] === ""
          ? payload.length - 1
          : Math.min(Number(match[2]), payload.length - 1));

    if (
      !Number.isSafeInteger(start) ||
      !Number.isSafeInteger(end) ||
      start >= payload.length ||
      start > end
    ) {
      res.writeHead(416, {
        ...common,
        "Content-Range": "bytes */" + payload.length,
        "Content-Length": 0,
      });
      res.end();
      return;
    }

    const chunk = payload.subarray(start, end + 1);
    res.writeHead(206, {
      ...common,
      "Content-Range":
        "bytes " + start + "-" + end + "/" + payload.length,
      "Content-Length": chunk.length,
    });
    res.end(chunk);
    return;
  }

  res.writeHead(200, { ...common, "Content-Length": payload.length });
  res.end(payload);
});

server.listen(8765, "127.0.0.1", () => {
  console.log("Range lab: http://127.0.0.1:8765/file");
});
```

Chạy trong **terminal 1**:

```powershell
node range-lab.js
```

Để tiến trình này tiếp tục chạy. Tất cả lệnh còn lại chạy trong **terminal 2**, tại cùng thư mục. Địa chỉ `127.0.0.1` chỉ máy của bạn; không cần Internet, tài khoản hay dịch vụ bên ngoài.

Fixture cố ý dùng hai phiên bản **cùng 26 byte**:

| Phiên bản | Body | ETag | Số byte |
| --- | --- | --- | ---: |
| v1 | `ABCDEFGHIJKLMNOPQRSTUVWXYZ` | `"v1"` | 26 |
| v2 | `abcdefghijklmnopqrstuvwxyz` | `"v2"` | 26 |

Endpoint `POST /flip` đổi qua lại giữa v1 và v2 để mô phỏng server cập nhật tài nguyên. Mỗi lần khởi động lại `node range-lab.js`, server trở về **v1**. Đây là mô hình dạy học: bộ phân tích `Range` chỉ xử lý một khoảng, và `If-Range` chỉ nhận strong ETag do fixture tạo; ứng dụng thật phải triển khai đầy đủ các quy tắc HTTP liên quan.

## 4. Thực hành A — Kiểm tra biểu diễn và tải 10 byte đầu

**A1 — Xem metadata với HEAD:**

```powershell
curl.exe -sS -I http://127.0.0.1:8765/file
```

Bạn cần nhìn thấy `HTTP/1.1 200 OK`, `ETag: "v1"`, `Accept-Ranges: bytes`, `Content-Length: 26` và `Content-Type: application/octet-stream`. Với `HEAD`, response không có body dù có header mô tả độ dài body sẽ được trả nếu là `GET`.

**A2 — Tải một đoạn và tách riêng header/body:**

```powershell
curl.exe -sS -D first.headers -o part.bin -H "Range: bytes=0-9" http://127.0.0.1:8765/file
Get-Content first.headers
node -e "const f=require('node:fs'); console.log(f.readFileSync('part.bin').toString('ascii'), f.statSync('part.bin').size)"
```

Kỳ vọng:

- Status là `206 Partial Content`.
- `Content-Range` là `bytes 0-9/26`, `Content-Length` là `10`, `ETag` là `"v1"`.
- Kết quả cuối của lệnh Node.js là `ABCDEFGHIJ 10`.

**Ghi vào nhật ký:** method, URL, `Range`, status, `Content-Range`, `Content-Length`, `ETag`, số byte thực lưu. Không dùng riêng `Content-Length` để quyết định bản địa phương đã có đủ nội dung.

**A3 — Đọc kiểu Range khác:**

```powershell
curl.exe -sS -D suffix.headers -o suffix.bin -H "Range: bytes=-5" http://127.0.0.1:8765/file
Get-Content suffix.headers
node -e "console.log(require('node:fs').readFileSync('suffix.bin').toString('ascii'))"
```

Kỳ vọng `206`, `Content-Range: bytes 21-25/26` và body `VWXYZ`. Với khoảng có điểm kết thúc, ví dụ `bytes=0-999`, server có thể cắt điểm kết thúc xuống byte cuối thực có và trả `bytes 0-25/26`.

## 5. Thực hành B — Tiếp tục tải đúng phiên bản

Client hiện có `part.bin` chứa 10 byte đầu của v1 và validator mạnh `"v1"`. Nếu tải phần còn lại, offset bắt đầu phải bằng **số byte đã lưu**: 10.

**B1 — Tạo header If-Range chính xác.** Việc đặt header vào file giúp lệnh chạy ổn định cả trên Windows PowerShell phiên bản cũ, vốn có quy tắc truyền dấu ngoặc kép cho lệnh native khác với Bash:

```powershell
Set-Content -Path if-range-v1.txt -Value 'If-Range: "v1"' -NoNewline -Encoding ascii
Get-Content if-range-v1.txt
```

Nội dung file phải là đúng một dòng `If-Range: "v1"`, bao gồm **hai dấu ngoặc kép** quanh `v1`.

**B2 — Lấy 16 byte còn lại của cùng biểu diễn:**

```powershell
curl.exe -sS -D tail.headers -o tail.bin -H "Range: bytes=10-" -H "@if-range-v1.txt" http://127.0.0.1:8765/file
Get-Content tail.headers
node -e "const f=require('node:fs'); console.log(f.readFileSync('tail.bin').toString('ascii'), f.statSync('tail.bin').size)"
```

Kỳ vọng `206`, `Content-Range: bytes 10-25/26`, `ETag: "v1"`, `Content-Length: 16` và `KLMNOPQRSTUVWXYZ 16`. Nếu không thu được các giá trị này, **dừng trước khi ghép**, kiểm tra request và trạng thái server.

**B3 — Ghép nhị phân rồi so sánh với GET đầy đủ.** Chỉ thực hiện sau khi đã đối chiếu status và header ở B2:

```powershell
node -e "const f=require('node:fs'); f.writeFileSync('resumed.bin', Buffer.concat([f.readFileSync('part.bin'), f.readFileSync('tail.bin')]));"
curl.exe -sS -o reference.bin http://127.0.0.1:8765/file
node -e "const f=require('node:fs'); console.log('bytes=',f.statSync('resumed.bin').size,'equal=',f.readFileSync('resumed.bin').equals(f.readFileSync('reference.bin')))"
```

Kỳ vọng `bytes= 26 equal= true`. Ở đây, so sánh nội dung toàn bộ (byte-for-byte) mới xác minh chính xác kết quả; kiểm tra **chỉ** 26 byte là chưa đủ. Trong hệ thống có checksum chuẩn được công bố, có thể kiểm tra thêm SHA-256 của bản hoàn chỉnh.

> **Câu hỏi B:** Nếu server trả `200` cho yêu cầu `Range: bytes=10-`, liệu có được lấy 16 byte cuối của body rồi nối tiếp không? **Không.** `200` là toàn bộ biểu diễn được trả về. Không tự suy diễn body chỉ chứa đoạn yêu cầu; phải thay tệp hoặc bắt đầu lại tải, sau khi xác minh phản hồi.

## 6. Thực hành C — Tài nguyên đổi nhưng độ dài giữ nguyên

Giữ nguyên `part.bin` (10 byte **v1**) và `if-range-v1.txt`. Đổi server sang v2:

```powershell
curl.exe -sS -X POST http://127.0.0.1:8765/flip
curl.exe -sS -I http://127.0.0.1:8765/file
```

Kỳ vọng `Now serving v2`; `HEAD` mới có `ETag: "v2"` nhưng `Content-Length` vẫn **26**.

**C1 — Thử tiếp tục bằng validator cũ:**

```powershell
curl.exe -sS -D changed.headers -o changed.bin -H "Range: bytes=10-" -H "@if-range-v1.txt" http://127.0.0.1:8765/file
Get-Content changed.headers
node -e "const f=require('node:fs'); console.log(f.readFileSync('changed.bin').toString('ascii'), f.statSync('changed.bin').size)"
```

Kỳ vọng là `200 OK`, `ETag: "v2"`, `Content-Length: 26` và body `abcdefghijklmnopqrstuvwxyz`. Do `If-Range: "v1"` không còn khớp, server trả biểu diễn **v2 đầy đủ**.

**C2 — Quyết định xử lý:**

- **Không** ghép `part.bin` của v1 với bất kỳ đuôi nào của v2.
- Ghi đè một tệp tạm mới bằng **toàn bộ** body `200` đã nhận và xác minh; chỉ khi đủ byte, chuyển tệp tạm thành tệp đích.
- Cập nhật validator đã lưu thành `"v2"` cho các lần tải sau.

Để thấy lỗi mà việc kiểm tra độ dài không phát hiện, giả sử client **không gửi If-Range**:

```powershell
curl.exe -sS -D unsafe.headers -o unsafe-tail.bin -H "Range: bytes=10-" http://127.0.0.1:8765/file
Get-Content unsafe.headers
node -e "const f=require('node:fs'); const mixed=Buffer.concat([f.readFileSync('part.bin'),f.readFileSync('unsafe-tail.bin')]); console.log(mixed.toString('ascii'),mixed.length)"
```

Server trả `206` nhưng nội dung ghép là `ABCDEFGHIJklmnopqrstuvwxyz`, dài đúng **26 byte** mà không giống v1 cũng không giống v2. Đây là lỗi trộn biểu diễn: `Range` chỉ xác định **vị trí**, còn `If-Range` cùng strong validator giúp giữ **đúng phiên bản**.

**Câu hỏi C:** Nếu server chỉ cung cấp weak ETag `W/"v2"` thì có gửi nguyên giá trị đó trong `If-Range` không? **Không.** Client không được phát sinh `If-Range` với weak ETag; khi không có validator đủ mạnh, lựa chọn an toàn là tải lại bản đầy đủ hoặc dùng một cơ chế xác minh khác được thiết kế rõ ràng.

## 7. Thực hành D — Range không thỏa mãn và Range bị bỏ qua

Server đang ở v2 sau thực hành C.

**D1 — Yêu cầu ngoài độ dài tệp:**

```powershell
curl.exe -sS -D invalid.headers -o invalid.bin -H "Range: bytes=50-" http://127.0.0.1:8765/file
Get-Content invalid.headers
node -e "console.log(require('node:fs').statSync('invalid.bin').size)"
```

Kỳ vọng `416 Range Not Satisfiable` và `Content-Range: bytes */26`; body của fixture bằng 0 byte. Với client thật, phải đối chiếu lại số byte đang có, validator, độ dài tổng và khả năng biểu diễn đổi. Không được mặc nhiên xem `416` là một lượt tải thành công.

**D2 — Server bỏ qua Range nhiều khoảng mà fixture chưa hỗ trợ:**

```powershell
curl.exe -sS -D ignored.headers -o ignored.bin -H "Range: bytes=0-1,4-5" http://127.0.0.1:8765/file
Get-Content ignored.headers
node -e "console.log(require('node:fs').statSync('ignored.bin').size)"
```

Fixture trả `200 OK` và 26 byte. Trong thực tế, server hỗ trợ nhiều khoảng có thể trả `206` với `Content-Type: multipart/byteranges; boundary=...`; lúc ấy mỗi phần có `Content-Range` riêng. Bài này chủ đích dùng **một khoảng mỗi lần**. Đừng xử lý body nhiều phần như một đoạn byte liên tục.

**D3 — Kiểm tra tiếp một khoảng hợp lệ của v2:**

```powershell
curl.exe -sS -D small.headers -o small.bin -H "Range: bytes=0-1" http://127.0.0.1:8765/file
Get-Content small.headers
node -e "console.log(require('node:fs').readFileSync('small.bin').toString('ascii'))"
```

Kỳ vọng `206`, `Content-Range: bytes 0-1/26`, body `ab`. Các bài D1–D3 chứng minh server có thể phản hồi **ba hình thức khác nhau** cho những request đều chứa `Range`.

## 8. Nhật ký đối chiếu kết quả

Điền hoặc đối chiếu bảng sau sau khi chạy đủ các bước. Trước bước A, server ở v1; sau lệnh `POST /flip` trong C, server ở v2.

| Bước | Request nổi bật | Status | Content-Range | ETag | Body mong đợi |
| --- | --- | --- | --- | --- | --- |
| A1 | `HEAD /file` | `200` | Không có | `"v1"` | Không có |
| A2 | `GET`, `bytes=0-9` | `206` | `bytes 0-9/26` | `"v1"` | `ABCDEFGHIJ` |
| A3 | `GET`, `bytes=-5` | `206` | `bytes 21-25/26` | `"v1"` | `VWXYZ` |
| B2 | `GET`, `bytes=10-` + `If-Range: "v1"` | `206` | `bytes 10-25/26` | `"v1"` | `KLMNOPQRSTUVWXYZ` |
| C1 | Như B2, server đã là v2 | `200` | Không có | `"v2"` | `abcdefghijklmnopqrstuvwxyz` |
| C (thiếu If-Range) | `GET`, `bytes=10-` | `206` | `bytes 10-25/26` | `"v2"` | `klmnopqrstuvwxyz` |
| D1 | `GET`, `bytes=50-` | `416` | `bytes */26` | `"v2"` | Rỗng |
| D2 | `GET`, nhiều khoảng | `200` | Không có | `"v2"` | 26 byte đầy đủ |
| D3 | `GET`, `bytes=0-1` | `206` | `bytes 0-1/26` | `"v2"` | `ab` |

Nếu kết quả khác bảng, hãy kiểm tra server đang ở phiên bản nào: `POST /flip` **đảo chiều** v1 ⇄ v2; khởi động lại máy chủ để trở về v1 rồi chạy lại theo thứ tự.

## 9. Thiết kế quy trình tải tiếp an toàn cho một ứng dụng thật

Một trình tải thực tế cần lưu **metadata đi kèm tệp tạm**: URL cuối cùng, số byte đã lưu, strong ETag (nếu có), độ dài biểu diễn dự kiến (nếu biết), biến thể nội dung đã yêu cầu và trạng thái xác minh. Ghi tệp theo kiểu atomically replace khi hoàn thành để tránh coi một tệp còn dở là tệp hợp lệ.

Giả mã quyết định:

```text
Đã có tệp tạm n byte cùng strong ETag E?
  Không -> tải GET đầy đủ vào tệp tạm mới.
  Có   -> GET tài nguyên với Range: bytes=n- và If-Range: E.

Nếu nhận 206:
  - Phân tích Content-Range; unit phải là bytes, start phải bằng n.
  - Đối chiếu end, tổng độ dài, ETag và biến thể nội dung.
  - Kiểm tra body đã nhận đủ byte theo khoảng trả về.
  - Chỉ nối vào tệp tạm sau khi các điều kiện nhất quán.
  - Khi hoàn thành, kiểm tra tổng byte và checksum nếu có.

Nếu nhận 200:
  - Đây là body đầy đủ của biểu diễn được chọn.
  - Không nối; tải/ghi vào tệp tạm mới, xác minh rồi thay tệp đích.

Nếu nhận 416:
  - Kiểm tra Content-Range: bytes */N và validator hiện hành.
  - Nếu n = N và cùng biểu diễn, xác minh tệp có sẵn.
  - Nếu chưa đủ chứng cứ, làm mới metadata hoặc tải lại từ đầu.

Nếu lỗi kết nối, body thiếu byte, redirect bất thường hoặc 5xx:
  - Không đánh dấu hoàn tất.
  - Giữ checkpoint hợp lệ; thử lại có giới hạn và kiểm tra lại validator.
```

**Các điểm phải kiểm tra trước khi nối dữ liệu:**

1. **Phạm vi:** status đúng là `206`; `Content-Range` sử dụng `bytes` và vị trí bắt đầu khớp chính xác offset. Tệp tạm có đúng số byte đã ghi nhận. Nếu phản hồi mâu thuẫn, bỏ lượt nối.
2. **Phiên bản:** strong ETag phù hợp với checkpoint. Nếu validator khác, thiếu hoặc phản hồi không đủ chứng cứ, không ghép vào checkpoint cũ.
3. **Biểu diễn:** các request phải chọn cùng representation. `Accept-Encoding`, `Accept-Language`, `Accept`, cookie, ủy quyền hoặc cấu hình server có thể khiến cùng URL cho ra byte khác nhau. Khi tải theo byte thông thường, có thể yêu cầu `Accept-Encoding: identity` và kiểm tra phản hồi không áp dụng content coding ngoài mong đợi; không được giả định server luôn làm đúng theo yêu cầu.
4. **Đủ dữ liệu:** nếu biết tổng N, chỉ coi hoàn tất khi đã có đúng N byte **và** nội dung vượt qua kiểm chứng phù hợp. Độ dài hay strong ETag không thay thế cho mã băm kiểm tra tính toàn vẹn khi cần bảo đảm chặt chẽ.
5. **Bộ nhớ đệm và chuyển hướng:** `Cache-Control`, `ETag`, `Vary` và `Location` có thể ảnh hưởng biểu diễn được trả. Khi dùng redirect hoặc CDN, theo dõi URL cuối cùng và validator thực nhận; không giả định hai endpoint luôn phát cùng byte.
6. **Kết nối và framing:** HTTP/1.1 có thể dùng `Content-Length` hoặc truyền theo chunk; HTTP/2 và HTTP/3 có cách đóng khung khác. Dù dùng phiên bản nào, ý nghĩa `Range`, `206`, `200`, `416` và `Content-Range` vẫn là lớp ngữ nghĩa HTTP; cần xác minh lượng **body thực nhận** khi kết nối bị cắt giữa chừng.

**Lưu ý về status khác:** Client có thể gặp `3xx` chuyển hướng, `401/403` do quyền truy cập, `404` tài nguyên mất, `429` giới hạn tốc độ, `5xx` hoặc lỗi TLS/timeout. Không coi chúng là các đoạn byte hợp lệ chỉ vì body của phản hồi có dữ liệu. Nếu gửi thêm điều kiện cache như `If-None-Match`, precondition có thể được xử lý trước `Range` và dẫn đến `304`, nên quy trình phải phân nhánh theo status thực tế.

## 10. Câu hỏi vận dụng và tiêu chí hoàn thành

**Tình huống 1.** Client lưu 1 MiB đầu, gửi `Range: bytes=1048576-`; server trả `206` nhưng `Content-Range: bytes 0-99/5000000`. Có nối không?

**Đáp án:** Không. Phần bắt đầu trong `Content-Range` không khớp offset 1 MiB; phản hồi không đáp ứng checkpoint của client.

**Tình huống 2.** Client nhận `ETag: W/"x7"` sau một `GET`. Có thể dùng `If-Range: W/"x7"` để tiếp tục không?

**Đáp án:** Không. `If-Range` với entity tag phải sử dụng strong ETag; weak validator không bảo đảm tính tương đương byte-for-byte cần cho việc ghép.

**Tình huống 3.** Tệp v1 và v2 đều dài 26 byte; sau resume, tệp ghép cũng dài 26 byte. Vì sao chưa thể kết luận thành công?

**Đáp án:** Kích thước khớp không chứng minh nội dung là một biểu diễn nhất quán. Bài C tạo ra `ABCDEFGHIJklmnopqrstuvwxyz` — đúng độ dài nhưng trộn v1/v2.

**Tình huống 4.** Server trả `416`, `Content-Range: bytes */4096`; client đang có 4096 byte. Tệp đã tải xong chưa?

**Đáp án:** Chưa đủ bằng chứng. Cần xác thực rằng 4096 byte địa phương là của **cùng biểu diễn**, cùng validator và vượt qua kiểm tra toàn vẹn; nếu không hãy lấy metadata lại hoặc tải mới.

**Tình huống 5.** Vì sao `Accept-Ranges: bytes` trong `HEAD` chưa đủ để nối dữ liệu từ một `GET` sau đó?

**Đáp án:** Header đó chỉ thông báo khả năng. Server có thể bỏ qua `Range` hoặc biểu diễn đã đổi giữa hai request. Quyết định cuối cùng dựa vào status, `Content-Range`, validator và body thực nhận của **chính phản hồi GET**.

**Tự đánh giá:** Hoàn thành bài khi bạn (a) chạy được server, (b) chứng minh `resumed.bin` giống `reference.bin` trước khi đổi phiên bản, (c) quan sát `If-Range` không khớp dẫn đến `200`, (d) tạo được ví dụ tệp bị trộn nhưng vẫn đúng độ dài khi bỏ `If-Range`, và (e) giải thích được cách xử lý `206`/`200`/`416` mà không nối nhầm dữ liệu.

**Dọn môi trường:** tại terminal 1 nhấn `Ctrl+C` để dừng server. Các file do bài thực hành tạo ra đều nằm trong thư mục lab của người học.
