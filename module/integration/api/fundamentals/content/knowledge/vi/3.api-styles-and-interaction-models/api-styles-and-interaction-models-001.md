# So sánh API cục bộ với API qua mạng

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt lời gọi API **trong cùng tiến trình** với lời gọi API **vượt qua ranh giới tiến trình hoặc máy tính**.
- Mô tả cách một yêu cầu được thực hiện, dữ liệu được truyền và lỗi xuất hiện ở mỗi mô hình.
- So sánh tác động đến hợp đồng dữ liệu, hiệu năng, bảo mật, độ tin cậy, phiên bản và vận hành.
- Chọn cách tổ chức API phù hợp với một nhu cầu tích hợp cụ thể, thay vì mặc định mọi chức năng đều phải trở thành dịch vụ qua HTTP.

## 1. Cùng là API, nhưng ranh giới giao tiếp khác nhau

API (*Application Programming Interface*) là giao diện hoặc hợp đồng quy định bên gọi được phép yêu cầu điều gì, truyền dữ liệu nào và nhận kết quả ra sao. Một API có thể là hàm trong thư viện, phương thức của một thành phần phần mềm, hoặc điểm truy cập do hệ thống khác cung cấp. Điểm phân biệt quan trọng ở đây là **lời gọi phải đi qua những ranh giới nào**.

**API cục bộ (local API)**, trong nghĩa chính của bài này, là API được gọi trực tiếp giữa những thành phần đang chạy **trong cùng một tiến trình**. Ví dụ, phần xử lý đơn hàng gọi `calculateShippingFee()` từ thư viện tính phí đã được nạp vào cùng ứng dụng. Bên gọi truyền đối số, nhận giá trị trả về hoặc ngoại lệ theo cơ chế của ngôn ngữ/runtime; thông thường không cần tạo thông điệp mạng.

**API qua mạng (network API)** cho phép một chương trình yêu cầu chức năng hoặc dữ liệu từ một đầu nhận thông qua giao thức truyền thông. Hai bên có thể chạy ở những máy khác nhau, trong cùng máy hoặc trong cùng mạng nội bộ. Ví dụ, ứng dụng đặt hàng gửi yêu cầu HTTP tới dịch vụ tính phí giao hàng và nhận một phản hồi JSON. REST/HTTP, gRPC và các giao thức truyền thông khác có thể được dùng để xây dựng API qua mạng.

```mermaid
flowchart LR
    subgraph P1[Tiến trình ứng dụng đặt hàng]
        A[Thành phần xử lý đơn]
        B[Thư viện tính phí]
        A -->|Gọi hàm trực tiếp| B
    end
    subgraph P2[Dịch vụ tính phí độc lập]
        C[API tính phí]
        D[Logic tính phí]
        C --> D
    end
    A -->|Yêu cầu và phản hồi qua giao thức| C
```

Có hai vùng dễ gây nhầm lẫn:

- **Giao tiếp liên tiến trình trên cùng máy (IPC)** như Unix domain socket, named pipe hoặc shared memory không phải lời gọi hàm trực tiếp trong cùng tiến trình. Nó có chi phí và kiểu lỗi riêng, có thể nằm giữa hai mô hình trên tùy cơ chế sử dụng.
- **HTTP tới `localhost`** vẫn là lời gọi qua giao thức giữa client và server (thường qua ngăn xếp mạng), dù không đi ra Internet. Ngược lại, một **SDK cài trong ứng dụng** có thể chỉ là lớp bọc gọi tới API của máy chủ từ xa; có SDK không đồng nghĩa API cục bộ.

Vì vậy, **API nội bộ** (chỉ dành cho tổ chức), **API công khai** (mở cho đối tác) và **API cục bộ** (vị trí thực thi) là những khái niệm trên các trục khác nhau. API nội bộ vẫn thường chạy qua mạng.

## 2. Một lời gọi diễn ra như thế nào?

### 2.1. API cục bộ: gọi trực tiếp theo hợp đồng của chương trình

Giả sử hệ thống bán hàng có một thư viện tính phí giao hàng. Bên gọi truyền `weightKg` và `zone`; thư viện kiểm tra đầu vào, tính toán và trả về `feeVnd`.

```ts
type ShippingQuote = { feeVnd: number; currency: "VND" };
type Zone = "HCM" | "OTHER";

function quoteShipping(weightKg: number, zone: Zone): ShippingQuote {
  if (!Number.isFinite(weightKg) || weightKg <= 0) {
    throw new Error("INVALID_WEIGHT");
  }

  const baseFee = zone === "HCM" ? 20_000 : 35_000;
  return {
    feeVnd: baseFee + Math.ceil(weightKg) * 5_000,
    currency: "VND",
  };
}

const quote = quoteShipping(2, "HCM");
// { feeVnd: 30000, currency: "VND" }
```

Trong ví dụ, hợp đồng được thể hiện bởi tên hàm, kiểu tham số, kiểu kết quả và quy tắc lỗi. TypeScript giúp phát hiện một số sai sót trước khi chạy, nhưng dữ liệu tại runtime vẫn cần kiểm tra. Logic và công thức tính tiền chỉ nhằm minh họa, không đại diện cho biểu phí thực tế.

Lời gọi thông thường đi qua các bước: `đối số → thực thi hàm → giá trị trả về/ngoại lệ`. Không có DNS, thiết lập kết nối, mã HTTP hay bước chuyển đối tượng thành JSON chỉ vì việc gọi hàm. Tuy nhiên, nếu chính hàm đó truy cập cơ sở dữ liệu hoặc gọi dịch vụ khác, **toàn bộ thao tác vẫn có thể chậm và thất bại do tài nguyên bên ngoài**; chữ “cục bộ” chỉ mô tả ranh giới gọi API đang xét.

### 2.2. API qua mạng: trao đổi thông điệp theo hợp đồng giao thức

Khi tính phí thuộc một dịch vụ riêng, ứng dụng đặt hàng không gọi trực tiếp hàm trong bộ nhớ của dịch vụ. Nó gửi yêu cầu theo giao thức đã thống nhất, ví dụ:

```http
GET /v1/shipping/quotes?weightKg=2&zone=HCM HTTP/1.1
Host: shipping.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Máy chủ có thể trả về:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"feeVnd":30000,"currency":"VND"}
```

Hoặc phản hồi lỗi đầu vào bằng một cấu trúc có thể dự đoán:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"about:blank","title":"Invalid weight","status":422,
 "detail":"weightKg must be greater than 0"}
```

Một client Node.js có thể gọi API này như sau (ví dụ dành cho runtime có `fetch` và `AbortSignal.timeout`):

```ts
async function quoteShippingRemote(weightKg: number, zone: string) {
  const token = process.env.SHIPPING_API_TOKEN;
  if (!token) throw new Error("MISSING_API_TOKEN");

  const url = new URL("https://shipping.example.test/v1/shipping/quotes");
  url.searchParams.set("weightKg", String(weightKg));
  url.searchParams.set("zone", zone);

  const response = await fetch(url, {
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${token}`,
    },
    signal: AbortSignal.timeout(3_000),
  });

  if (!response.ok) {
    throw new Error(`SHIPPING_API_HTTP_${response.status}`);
  }

  return (await response.json()) as {
    feeVnd: number;
    currency: "VND";
  };
}
```

Ở phía client, `fetch` phải chuẩn bị URL, header và deadline; dữ liệu được biểu diễn thành thông điệp; phía server xác thực, kiểm tra đầu vào, xử lý và gửi phản hồi; phía client giải mã phản hồi. Dấu `as` ở cuối chỉ là khẳng định kiểu trong TypeScript, **không xác thực nội dung JSON tại runtime**. Với dữ liệu ngoài biên tin cậy, ứng dụng thực tế nên dùng schema validator, kiểm tra các trường bắt buộc và xử lý lỗi giải mã.

Các điểm khác biệt từ ví dụ:

1. Một hàm cục bộ có thể `throw` ngay cho bên gọi; API HTTP phải quy ước **mã trạng thái** và **body lỗi** để client hiểu.
2. Client có thể nhận `timeout`, mất kết nối hoặc phản hồi không hợp lệ dù logic tính phí của server đúng.
3. Mỗi bên có thể triển khai bằng ngôn ngữ và chu kỳ phát hành khác nhau, miễn vẫn tuân theo hợp đồng đã công bố.
4. Dịch vụ qua mạng phải xác định danh tính, quyền truy cập, cách bảo vệ dữ liệu trên đường truyền và phương án khi dịch vụ không sẵn sàng.

## 3. Bảng so sánh các tiêu chí thiết kế

| Tiêu chí | API cục bộ, gọi trong cùng tiến trình | API qua mạng |
| --- | --- | --- |
| **Ranh giới** | Giữa các module, đối tượng, thư viện cùng tiến trình | Giữa client và đầu nhận qua giao thức; có thể khác tiến trình, máy, môi trường |
| **Cách biểu diễn dữ liệu** | Đối số, kiểu dữ liệu, đối tượng của runtime; thường không cần mã hóa thông điệp | Dữ liệu phải theo định dạng/protocol được thỏa thuận như JSON, Protobuf, HTTP header |
| **Chi phí lời gọi** | Thường thấp hơn vì không cần round trip mạng | Có thêm độ trễ mạng, serialize/deserialize, TLS, proxy hoặc gateway tùy kiến trúc |
| **Lỗi điển hình** | Ngoại lệ, lỗi lập trình, thiếu bộ nhớ, lỗi tài nguyên được hàm dùng | Thêm mất kết nối, DNS/TLS, timeout, HTTP 4xx/5xx, phản hồi trễ/thiếu hoặc khó xác định kết quả |
| **Độ sẵn sàng** | Phụ thuộc vào tiến trình và những tài nguyên mà hàm sử dụng | Phụ thuộc thêm vào dịch vụ đầu nhận, đường truyền và hạ tầng trung gian |
| **Kiểu hợp đồng** | Chữ ký hàm, kiểu, interface, tài liệu thư viện | Đường dẫn/phương thức hoặc RPC method, schema, mã lỗi, quy tắc xác thực, timeout, phiên bản |
| **Triển khai và nâng cấp** | Thường nâng phiên bản thư viện rồi build/deploy ứng dụng sử dụng | Client và server có thể deploy độc lập; phải quản lý tương thích khi nhiều phiên bản cùng tồn tại |
| **Bảo mật** | Giới hạn quyền module, runtime và tiến trình; cần bảo vệ cả dữ liệu nhạy cảm trong bộ nhớ | Thêm xác thực, phân quyền, TLS, bảo vệ endpoint, giới hạn lưu lượng, kiểm soát truy cập mạng |
| **Quan sát và vận hành** | Log, profiler, stack trace trong một ứng dụng | Cần log và metrics hai phía, correlation/request ID, distributed tracing, theo dõi lỗi và độ trễ |
| **Tái sử dụng** | Dùng chung qua package và phụ thuộc runtime/ngôn ngữ hoặc cơ chế binding | Phục vụ nhiều ứng dụng, nền tảng hoặc đối tác qua giao thức công khai |

Các mô tả trong bảng là **xu hướng thường gặp**, không phải bảo đảm tuyệt đối. Một API cục bộ chứa thuật toán nặng vẫn có thể chậm; một API qua mạng trong cùng trung tâm dữ liệu có thể đáp ứng rất nhanh. Cần đo theo tải thực tế và kiểm tra phụ thuộc phía sau mỗi lời gọi.

## 4. Những khác biệt chi phối chất lượng API

### 4.1. Hợp đồng và dữ liệu trao đổi

Với API cục bộ, người phát triển thường có IDE, type checker và unit test hỗ trợ phát hiện lời gọi sai. Kiểu dữ liệu có thể chứa đối tượng phức tạp, tham chiếu hoặc callback trong cùng runtime. Điều này tiện cho lập trình, nhưng việc gọi một thư viện từ ngôn ngữ khác có thể cần lớp tương thích.

Với API qua mạng, hai bên không được giả định chia sẻ bộ nhớ hay cùng hệ kiểu. Hợp đồng cần nói rõ:

- **Đầu vào và đầu ra:** tên trường, kiểu, tính bắt buộc, giá trị mặc định, đơn vị, định dạng thời gian/tiền tệ.
- **Ngữ nghĩa:** `weightKg` tính bằng kilôgam; `feeVnd` là số tiền VND; số nào được phép; trường vắng mặt khác gì `null`.
- **Kết quả và lỗi:** mã lỗi, body lỗi, hành vi khi dữ liệu không hợp lệ hoặc tài nguyên không tồn tại.
- **Điều kiện giao tiếp:** xác thực, quyền truy cập, giới hạn request, thời gian chờ, version và quy tắc tương thích.

Đối tượng JSON trông giống kiểu TypeScript không chứng minh nó hợp lệ. Client và server đều cần kiểm tra đầu vào không đáng tin cậy, và nên có **kiểm thử hợp đồng** để phát hiện thay đổi phá vỡ tích hợp.

### 4.2. Mô hình lỗi và tính không chắc chắn

Lời gọi cục bộ thường dễ khoanh vùng hơn: hàm trả về hoặc ném ngoại lệ trong luồng thực thi, dù bản thân nó vẫn có thể có tác dụng phụ hoặc phụ thuộc I/O. Với API qua mạng, **không nhận được phản hồi không đồng nghĩa server chưa xử lý yêu cầu**.

Ví dụ, client gửi `POST /orders`, server đã tạo đơn nhưng phản hồi bị mất. Nếu client lập tức gửi lại, có thể tạo **hai đơn**. Vì vậy:

- Đặt **timeout/deadline** để client không phải chờ vô hạn; timeout chỉ giới hạn thời gian chờ, không tự hủy mọi tác dụng ở server.
- Chỉ **retry có kiểm soát** khi thao tác an toàn để thử lại hoặc server hỗ trợ cơ chế chống thực hiện trùng, chẳng hạn **idempotency key**. Chú ý giới hạn số lần thử, backoff và jitter.
- Phân biệt **lỗi nghiệp vụ** (ví dụ trọng lượng không hợp lệ), **lỗi HTTP/protocol**, **lỗi truyền tải** và **lỗi quá hạn** để quyết định phản ứng phù hợp.
- Với thao tác quan trọng, thiết kế cách **tra cứu trạng thái** sau timeout để xác định yêu cầu đã được xử lý hay chưa.

Không nên tự động retry mọi yêu cầu `POST`, và cũng không nên cho rằng một request `GET` luôn có thể retry vô hạn: quá tải, giới hạn lưu lượng và ngân sách thời gian vẫn cần được tôn trọng.

### 4.3. Độ trễ, số lượng lời gọi và khả năng mở rộng

Lời gọi trong bộ nhớ thường đủ rẻ để gọi nhiều lần cho từng phần tử. Đối với mạng, chi phí trọn vẹn của một request bao gồm đường truyền đi và về, mã hóa dữ liệu, xử lý tại server và đôi khi cả các tầng trung gian.

Giả sử màn hình danh sách có 100 sản phẩm. Nếu mỗi sản phẩm cần một lời gọi tuần tự đến dịch vụ tồn kho, riêng thời gian chờ mạng đã có thể tích lũy đáng kể. Hướng xử lý phù hợp là tạo endpoint tra cứu **theo lô**, chỉ lấy trường cần thiết, gọi song song trong giới hạn an toàn hoặc dùng cache với chính sách nhất quán rõ ràng. Cache giúp giảm tải nhưng có nguy cơ trả tồn kho cũ; không thể áp dụng bừa bãi cho một quyết định giữ hàng.

Công thức ước lượng đơn giản cho trường hợp **100 lời gọi tuần tự**, mỗi lời gọi mất trung bình 20 ms:

`T ≈ 100 × 20 ms = 2.000 ms` (chưa tính các bước xử lý khác).

Đây chỉ là ví dụ về tác động cộng dồn, không phải số đo hiệu năng chuẩn cho API qua mạng. Hãy đo p50/p95/p99, lưu lượng, tỷ lệ lỗi và chi phí CPU/mạng trên hệ thống thực tế trước khi quyết định tách hoặc gộp dịch vụ.

### 4.4. Bảo mật và ranh giới tin cậy

API cục bộ thường tận dụng quyền của tiến trình đang chạy, nhưng không vì thế mà có thể bỏ qua kiểm tra dữ liệu, kiểm soát thư viện phụ thuộc hoặc nguy cơ rò rỉ thông tin trong log. API qua mạng mở thêm bề mặt truy cập và phải định nghĩa ranh giới tin cậy rõ ràng:

- Dùng **TLS** phù hợp để bảo vệ truyền tải; kiểm tra chứng chỉ và cấu hình an toàn.
- **Xác thực** ai đang gọi, sau đó **phân quyền** hành động nào họ được thực hiện; không chỉ dựa vào việc endpoint nằm trong VPC.
- Bảo vệ token/secret ở nơi lưu trữ và khi truyền, đặt giới hạn lưu lượng, kiểm tra input, tránh log thông tin nhạy cảm.
- Phân biệt **service-to-service authentication** với quyền của người dùng cuối; khi gọi thay người dùng, thiết kế cơ chế chuyển tiếp ngữ cảnh và giới hạn quyền đúng mục đích.

### 4.5. Phiên bản và vòng đời triển khai

Khi đổi tham số của một hàm cục bộ, các caller trong cùng mã nguồn thường được sửa và kiểm thử trong một vòng build; nếu phát hành thư viện dùng chung, vẫn phải duy trì khả năng tương thích với những ứng dụng đang dùng phiên bản cũ.

Với API qua mạng, client và server thường được nâng cấp ở **những thời điểm khác nhau**. Server mới cần xử lý client cũ trong một khoảng thời gian, còn client mới có thể gặp server chưa nâng cấp. Một số quy tắc hữu ích:

- Ưu tiên **thêm trường tùy chọn** với mặc định rõ ràng; tránh đổi nghĩa hoặc đơn vị của trường hiện hữu.
- Không tùy tiện xóa trường, đổi tên endpoint, siết tập giá trị hợp lệ hoặc thay đổi định dạng lỗi.
- Công bố hợp đồng bằng OpenAPI/JSON Schema hoặc Protobuf tùy giao thức; kiểm thử các phiên bản đang thực sự được hỗ trợ.
- Khi buộc phải tạo thay đổi không tương thích, cung cấp chiến lược chuyển tiếp, mốc ngừng hỗ trợ và cách chuyển đổi cho client.

Đánh số `/v1` trong URL là **một lựa chọn** quản lý phiên bản, không thay thế được việc thiết kế tương thích và quy trình chuyển đổi.

## 5. Chọn API cục bộ hay API qua mạng?

Trước khi chọn công nghệ, hãy hỏi: **Ai sở hữu dữ liệu và quy tắc nghiệp vụ? Những ai cần dùng chức năng này? Hai bên phải triển khai độc lập đến mức nào? Mỗi request cần độ trễ, tính sẵn sàng và bảo mật ra sao?**

| Tình huống | Hướng ưu tiên | Lý do và điều kiện |
| --- | --- | --- |
| Chuẩn hóa chuỗi, tính thuế/phí theo quy tắc ổn định dùng trong một ứng dụng | API cục bộ qua module/thư viện | Gọi thường xuyên, ít chi phí giao tiếp, triển khai gọn; cần quản lý phiên bản thư viện nếu nhiều ứng dụng cùng dùng |
| Dịch vụ tồn kho là chủ sở hữu dữ liệu chung cho web, mobile và đối tác | API qua mạng | Một nơi thực thi quy tắc và kiểm soát cập nhật; cần auth, chống truy cập trùng, timeout, quan sát và hợp đồng dữ liệu |
| Nhiều hệ thống khác ngôn ngữ phải truy cập cùng chức năng | API qua mạng hoặc giao thức tích hợp phù hợp | Giao thức/schema trung lập hơn so với việc chia sẻ một thư viện cùng runtime |
| Chức năng tính toán thuần túy nhưng dùng hàng nghìn lần trong vòng lặp | API cục bộ hoặc xử lý theo lô | Tránh tạo quá nhiều round trip; nếu dữ liệu do dịch vụ khác sở hữu, cân nhắc batch/caching có kiểm soát |
| Tác vụ xử lý lâu, không yêu cầu trả kết quả ngay | API qua mạng với job bất đồng bộ hoặc cơ chế thông điệp | Phản hồi mã công việc, cho phép truy vấn trạng thái/callback; cân nhắc retry, duplicate và quy trình đối soát |
| Ứng dụng cần dữ liệu mới nhất từ hệ thống thanh toán bên thứ ba | API qua mạng do bên thứ ba cung cấp | Phụ thuộc hợp đồng và hạ tầng đối tác; cần kế hoạch lỗi, giới hạn lưu lượng, bảo mật và tương thích |

Có thể **kết hợp cả hai**: một API qua mạng nhận yêu cầu của đối tác; trong dịch vụ, các module gọi API cục bộ để tính toán; dịch vụ lại gọi API qua mạng của hệ thống sở hữu dữ liệu. Ranh giới chỉ nên được tách khi lợi ích độc lập về dữ liệu, vận hành, bảo mật hoặc khả năng mở rộng đủ lớn để bù chi phí phân tán.

Một lưu ý quan trọng: **cục bộ/qua mạng** là trục khác với **đồng bộ/bất đồng bộ**. Hàm cục bộ có thể trả `Promise` hoặc thực hiện bất đồng bộ; API qua mạng có thể đợi phản hồi trực tiếp (HTTP request-response) hoặc nhận công việc rồi trả kết quả sau (job, webhook, message/event). Không thể dựa vào từ “async” để kết luận một API chạy ở đâu.

## 6. Những nhầm lẫn thường gặp

| Nhận định | Đánh giá chính xác |
| --- | --- |
| “Cứ dùng HTTP là gọi một API ở Internet.” | HTTP có thể chạy trong cùng máy, mạng nội bộ, VPC hoặc Internet. |
| “API nội bộ luôn là API cục bộ.” | API nội bộ nói về phạm vi người dùng/quyền truy cập; rất nhiều API nội bộ là giao tiếp giữa dịch vụ qua mạng. |
| “Dùng SDK thì không cần thiết kế xử lý lỗi mạng.” | SDK có thể gửi HTTP/gRPC ở bên dưới; timeout, xác thực, retry và lỗi dịch vụ vẫn tồn tại. |
| “API cục bộ không bao giờ gặp lỗi và luôn nhanh.” | Hàm vẫn có thể lỗi logic, làm việc nặng hoặc gọi I/O ở phía sau. |
| “Chia dịch vụ ra mạng luôn giúp hệ thống dễ mở rộng.” | Có thể triển khai độc lập, nhưng đổi lại có độ trễ, phụ thuộc runtime, phân tán dữ liệu và công vận hành lớn hơn. |
| “Bật retry là đủ để khắc phục lỗi mạng.” | Retry sai có thể gây ghi dữ liệu trùng, quá tải hoặc tăng độ trễ; cần thiết kế tính idempotent và ngân sách retry. |

## 7. Bài tập vận dụng: thiết kế luồng đặt hàng

Một hệ thống thương mại điện tử thực hiện các bước: (1) kiểm tra định dạng mã giảm giá; (2) kiểm tra tồn kho do hệ thống kho sở hữu; (3) tạo đơn hàng; (4) gửi email xác nhận. Nhóm phát triển có thể lựa chọn API cục bộ hoặc qua mạng cho từng bước như thế nào?

**Gợi ý phân tích:**

1. **Kiểm tra định dạng mã giảm giá:** có thể là hàm cục bộ vì đây là kiểm tra cú pháp đơn giản. Nếu cần xác định mã có hiệu lực và còn lượt sử dụng, phải hỏi hệ thống sở hữu quy tắc/dữ liệu đó.
2. **Kiểm tra và giữ tồn kho:** thường gọi API qua mạng của dịch vụ kho nếu kho là nguồn dữ liệu chính. Chú ý việc “xem số lượng” và “giữ số lượng” không tương đương; khi giữ hàng phải quản lý cạnh tranh, lỗi không chắc chắn và idempotency.
3. **Tạo đơn hàng:** dùng thành phần cục bộ nếu hệ thống đặt hàng sở hữu dữ liệu đơn; nếu một dịch vụ đơn hàng độc lập sở hữu dữ liệu thì cần hợp đồng qua mạng. Với yêu cầu tạo đơn qua mạng, nên có idempotency key và cách tra cứu trạng thái sau timeout.
4. **Gửi email:** thường chuyển thành job hoặc thông điệp cho dịch vụ gửi email vì không cần chặn phản hồi tạo đơn. Cần chính sách gửi lại và chống gửi trùng theo yêu cầu nghiệp vụ.

**Câu hỏi tự kiểm tra:** Nếu endpoint tạo đơn trả timeout sau 3 giây, client có thể kết luận đơn chưa tồn tại không? **Không.** Server có thể đã ghi đơn và mất phản hồi trên đường truyền. Client cần kiểm tra trạng thái bằng mã yêu cầu/idempotency key trước khi quyết định tạo lại.

## 8. Ghi nhớ khi thiết kế API tích hợp

API cục bộ phù hợp khi các thành phần chia sẻ tiến trình, vòng đời triển khai và cần giao tiếp thường xuyên với chi phí thấp. API qua mạng phù hợp khi các hệ thống cần giao tiếp vượt ranh giới triển khai hoặc quyền sở hữu dữ liệu, nhưng yêu cầu hợp đồng rõ hơn về dữ liệu, bảo mật, lỗi, thời gian chờ và khả năng tương thích.

Quyết định đúng không chỉ dựa trên tốc độ của một lời gọi. Hãy xét **ranh giới trách nhiệm và dữ liệu**, **chi phí vận hành**, **yêu cầu tin cậy** và **cách khôi phục khi giao tiếp thất bại**. Đây là nền tảng để lựa chọn các kiểu API và mô hình tương tác ở những bài tiếp theo.
