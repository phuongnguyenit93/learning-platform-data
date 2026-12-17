# Lấy dữ liệu API bằng UrlFetchApp và giới hạn phạm vi quyền OAuth

Trong **Business Intelligence (BI)**, dữ liệu thường nằm ở nhiều hệ thống: đơn hàng, CRM, quảng cáo, thanh toán hoặc nền tảng vận hành. Google Apps Script có thể gọi các dịch vụ đó bằng **`UrlFetchApp`**, nhận phản hồi HTTP/JSON, kiểm tra dữ liệu rồi ghi kết quả vào Google Sheets. Cách làm này giúp tự động hóa việc cập nhật báo cáo mà không phải tải CSV và dán thủ công mỗi ngày.

Tuy nhiên, một script có thể gửi yêu cầu ra Internet, đọc/ghi spreadsheet và giữ thông tin xác thực. Nếu yêu cầu quyền quá rộng, lưu token trong ô tính hoặc chạy trigger dưới tài khoản không phù hợp, một quy trình BI nhỏ có thể trở thành điểm rủi ro dữ liệu. Vì vậy, bài học tập trung vào hai việc phải thiết kế cùng nhau: **lấy dữ liệu API đúng cách** và **chỉ cấp những quyền OAuth cần thiết**.

Sau bài học, bạn có thể:

- Gửi yêu cầu HTTP bằng `UrlFetchApp.fetch()` và đọc mã trạng thái, header, JSON response.
- Phân biệt API key, OAuth access token của nhà cung cấp và OAuth token do Apps Script cấp.
- Khai báo OAuth scopes trong `appsscript.json` theo nguyên tắc **least privilege**.
- Lưu thông tin xác thực ở nơi phù hợp, tránh đưa token vào ô tính, URL hoặc log.
- Xử lý phân trang, lỗi tạm thời, giới hạn tốc độ và dữ liệu API không hợp lệ.
- Ghi dữ liệu theo lô vào staging sheet, kiểm tra tổng và khóa trước khi dùng cho dashboard.
- Hiểu danh tính thực thi của trigger và giới hạn quyền của người dùng.

## 1. Luồng dữ liệu từ API vào báo cáo

Một quy trình BI dùng Apps Script thường có các bước:

```mermaid
flowchart TD
    A[API của hệ thống nguồn] --> B[UrlFetchApp: HTTP request]
    B --> C[HTTP status và JSON response]
    C --> D[Kiểm tra schema, khóa, ngày, số tiền]
    D --> E{Dữ liệu hợp lệ?}
    E -- Không --> F[Đánh dấu lỗi / dừng lần nạp]
    E -- Có --> G[Chuẩn hóa bản ghi]
    G --> H[Staging sheet: ghi theo lô]
    H --> I[Đối soát số dòng và tổng]
    I --> J[Pivot / dashboard / báo cáo BI]
```

`UrlFetchApp` là dịch vụ Apps Script gửi yêu cầu HTTP/HTTPS từ máy chủ của Google. Nó không tự xác nhận dữ liệu có đúng nghiệp vụ hay không. Script cần kiểm tra phản hồi, xác thực cấu trúc, chuẩn hóa kiểu dữ liệu và đối chiếu số kiểm soát trước khi công bố.

**Phân biệt ba loại quyền ngay từ đầu:**

1. **Quyền Apps Script:** ví dụ quyền gửi yêu cầu ra ngoài hoặc truy cập spreadsheet hiện tại.
2. **Quyền API của nhà cung cấp:** API key hoặc OAuth scope do hệ thống bên ngoài cấp, ví dụ `sales.read`.
3. **Quyền dữ liệu Google:** quyền của tài khoản đang chạy script đối với spreadsheet hoặc Google API mà script gọi.

Một loại quyền không tự thay thế hai loại còn lại. Có scope `script.external_request` không có nghĩa script đã được nhà cung cấp cho phép đọc dữ liệu bán hàng.

## 2. Tình huống thực hành: nạp doanh số đã thanh toán

Toàn bộ tên API, bản ghi và số liệu dưới đây là **giả định để học**, không đại diện cho một nhà cung cấp thật. Endpoint `api.example.com` chỉ là địa chỉ minh họa; khi triển khai phải thay bằng tài liệu API chính thức của hệ thống được tổ chức phê duyệt.

Nhóm BI cần lấy các đơn bán hàng trong tháng 07/2026 từ một API. Mỗi đơn có mã, ngày nghiệp vụ, khu vực, trạng thái, số tiền gộp, chiết khấu và doanh số sau chiết khấu. Đơn vị tiền trong ví dụ là **triệu VND**.

### 2.1. Dữ liệu nguồn giả định

| `orderId` | `businessDate` | `region` | `status` | Gross | Discount | Net |
|---|---|---|---|---:|---:|---:|
| ORD-001 | 2026-07-01 | North | PAID | 130 | 10 | **120** |
| ORD-002 | 2026-07-02 | South | PAID | 180 | 0 | **180** |
| ORD-003 | 2026-07-03 | North | PAID | 100 | 10 | **90** |
| ORD-004 | 2026-07-04 | South | PAID | 120 | 10 | **110** |
| ORD-005 | 2026-07-05 | North | CANCELLED | 50 | 0 | **50** |
| ORD-006 | 2026-07-06 | South | REFUNDED | 70 | 0 | **70** |

Định nghĩa KPI của báo cáo là **doanh số thuần của đơn có trạng thái `PAID`**. Vì vậy:

- Tổng tất cả 6 đơn: gross **650**, discount **30**, net **620** triệu VND.
- Số đơn `PAID`: **4**.
- Gross của đơn `PAID`: **530** triệu VND.
- Discount của đơn `PAID`: **30** triệu VND.
- Net `PAID`: **500** triệu VND.
- North `PAID`: **210** triệu VND; South `PAID`: **290** triệu VND.
- Hai đơn `CANCELLED` và `REFUNDED` có net cộng lại **120** triệu VND, không thuộc KPI `PAID`.

Đây là **số kiểm soát độc lập** để kiểm tra dữ liệu sau khi nạp. Nếu API trả 6 đơn và script cộng thành 620, đó không phải kết quả của KPI `PAID`; nếu API được yêu cầu lọc `PAID`, kết quả cần là 4 đơn và 500.

### 2.2. Phản hồi JSON minh họa

Giả sử endpoint được tài liệu hóa trả về cấu trúc:

```json
{
  "asOf": "2026-08-01T00:00:00Z",
  "data": [
    {"orderId":"ORD-001","businessDate":"2026-07-01","region":"North","status":"PAID","netSales":120,"currency":"VND"},
    {"orderId":"ORD-002","businessDate":"2026-07-02","region":"South","status":"PAID","netSales":180,"currency":"VND"},
    {"orderId":"ORD-003","businessDate":"2026-07-03","region":"North","status":"PAID","netSales":90,"currency":"VND"},
    {"orderId":"ORD-004","businessDate":"2026-07-04","region":"South","status":"PAID","netSales":110,"currency":"VND"}
  ],
  "nextPageToken": null
}
```

Trong hợp đồng dữ liệu của ví dụ, `netSales` tính bằng **triệu VND**, `businessDate` là ngày lịch `yyyy-MM-dd` theo lịch nghiệp vụ và `asOf` là thời điểm UTC. Khi dùng API thật, phải đọc tài liệu để xác nhận đơn vị, múi giờ, ý nghĩa trạng thái, phân trang và cách API biểu diễn số tiền.

## 3. UrlFetchApp và một yêu cầu HTTP cơ bản

Cách gọi cơ bản:

```javascript
const response = UrlFetchApp.fetch(url, options);
```

Các tham số thường dùng:

| Tham số | Ý nghĩa |
|---|---|
| `method` | Phương thức HTTP, thường là `get`, `post`, `put`, `patch` hoặc `delete`. |
| `headers` | Header như `Authorization`, `X-API-Key`, `Accept`. |
| `contentType` | Kiểu nội dung của payload gửi đi. |
| `payload` | Dữ liệu gửi trong request body, ví dụ JSON đã `JSON.stringify()`. |
| `muteHttpExceptions` | Nếu `true`, trả về `HTTPResponse` ngay cả khi server trả mã lỗi HTTP. |
| `followRedirects` | Có theo redirect hay không; chỉ bật theo yêu cầu của API và chính sách bảo mật. |
| `validateHttpsCertificates` | Xác minh chứng thư HTTPS; không tắt để né lỗi chứng thư. |

`HTTPResponse` cung cấp các phương thức quan trọng:

- `getResponseCode()` — mã HTTP như 200, 401, 403, 429 hoặc 500.
- `getContentText()` — nội dung phản hồi dạng chuỗi.
- `getHeaders()` — header trả về.
- `getBlob()` — nội dung nhị phân nếu API trả file.

### 3.1. Ví dụ GET không có thông tin xác thực

```javascript
function testPublicEndpoint() {
  const url = 'https://api.example.com/v1/health';
  const response = UrlFetchApp.fetch(url, {
    method: 'get',
    headers: { Accept: 'application/json' },
    muteHttpExceptions: true
  });

  const status = response.getResponseCode();
  if (status < 200 || status >= 300) {
    throw new Error('Health API returned HTTP ' + status);
  }

  const body = JSON.parse(response.getContentText('UTF-8'));
  if (!body || body.status !== 'ok') {
    throw new Error('Unexpected health response');
  }
  return body;
}
```

`api.example.com` là placeholder, không phải dịch vụ có thật được bảo đảm tồn tại. Khi chạy, thay URL bằng endpoint thử nghiệm của nhà cung cấp và kiểm tra hợp đồng JSON tương ứng.

### 3.2. GET khác POST

Với GET, tham số thường nằm trong query string:

```javascript
const url = 'https://api.example.com/v1/sales?from=2026-07-01&to=2026-07-31';
```

Với POST JSON, đặt dữ liệu trong body:

```javascript
const payload = {
  from: '2026-07-01',
  to: '2026-07-31',
  status: 'PAID'
};

const response = UrlFetchApp.fetch('https://api.example.com/v1/sales/search', {
  method: 'post',
  contentType: 'application/json',
  payload: JSON.stringify(payload),
  headers: { Accept: 'application/json' },
  muteHttpExceptions: true
});
```

Không gửi mật khẩu, API key hoặc bearer token trong query string nếu API hỗ trợ header. URL có thể xuất hiện trong log, lịch sử, proxy hoặc hệ thống theo dõi; header `Authorization` hoặc `X-API-Key` thường phù hợp hơn.

## 4. Ba loại thông tin xác thực không được nhầm lẫn

### 4.1. API key

API key là khóa do nhà cung cấp cấp để nhận diện ứng dụng hoặc dự án. Ví dụ API minh họa yêu cầu:

```http
X-API-Key: <API_KEY>
Accept: application/json
```

API key **không phải OAuth scope** và thường không tự đại diện cho người dùng cụ thể. Nhà cung cấp có thể giới hạn key theo endpoint, IP, dự án hoặc quota. Cần kiểm tra chính sách của API và xoay khóa khi nghi ngờ bị lộ.

### 4.2. OAuth access token của nhà cung cấp bên ngoài

Một API có thể yêu cầu:

```http
Authorization: Bearer <PROVIDER_ACCESS_TOKEN>
Accept: application/json
```

Token này do **nhà cung cấp bên ngoài** phát hành sau một luồng OAuth. Nó có thể mang các quyền như `sales.read`, `orders.read` hoặc quyền hẹp hơn do nhà cung cấp định nghĩa. Những scope đó thuộc **hệ thống bên ngoài**, không phải scope trong manifest Apps Script.

Với OAuth 2.0, cần theo luồng được nhà cung cấp hỗ trợ, thường là Authorization Code (ưu tiên PKCE khi phù hợp), xác minh `state`, xử lý redirect URI, thời hạn access token và refresh token. Dùng thư viện OAuth2 dành cho Apps Script đã được kiểm tra hoặc tích hợp được tổ chức phê duyệt; không tự viết cơ chế mã hóa/token tùy tiện.

### 4.3. OAuth token của Apps Script

`ScriptApp.getOAuthToken()` trả về access token đại diện cho **người dùng đang thực thi script** với những scope Apps Script đã được cấp. Token này thường dùng khi script gọi **Google APIs** bằng `UrlFetchApp`, ví dụ Sheets API:

```javascript
function readGoogleSheetWithRestApi(spreadsheetId) {
  const token = ScriptApp.getOAuthToken();
  const url = 'https://sheets.googleapis.com/v4/spreadsheets/' +
    encodeURIComponent(spreadsheetId);

  const response = UrlFetchApp.fetch(url, {
    method: 'get',
    headers: {
      Authorization: 'Bearer ' + token,
      Accept: 'application/json'
    },
    muteHttpExceptions: true
  });

  if (response.getResponseCode() !== 200) {
    throw new Error('Sheets API returned HTTP ' + response.getResponseCode());
  }
  return JSON.parse(response.getContentText('UTF-8'));
}
```

Chỉ dùng token này với Google APIs và những scope mà người dùng đã cấp. **Không gửi `ScriptApp.getOAuthToken()` đến API bán hàng, CRM hoặc máy chủ bên thứ ba tùy ý.** Token Google không phải token đăng nhập của nhà cung cấp bên ngoài.

Nếu dùng hàm REST API minh họa, hãy bổ sung scope mà Google Sheets API chấp nhận, ví dụ `https://www.googleapis.com/auth/spreadsheets.readonly` để chỉ đọc hoặc `https://www.googleapis.com/auth/spreadsheets` nếu cần ghi. Scope `spreadsheets.currentonly` trong manifest mẫu phía trên phục vụ thao tác `SpreadsheetApp` trên file hiện tại; không tự thay thế scope REST API cần thiết.

## 5. OAuth scopes trong Apps Script là gì?

**OAuth scope** mô tả loại quyền mà Apps Script cần khi chạy. Ví dụ:

| Scope | Mục đích |
|---|---|
| `https://www.googleapis.com/auth/script.external_request` | Cho phép script gửi yêu cầu ra dịch vụ bên ngoài bằng `UrlFetchApp`. |
| `https://www.googleapis.com/auth/spreadsheets.currentonly` | Truy cập spreadsheet hiện tại khi script gắn với tài liệu và chỉ cần làm việc trong file đó. |
| `https://www.googleapis.com/auth/spreadsheets` | Quyền rộng hơn để truy cập spreadsheet theo khả năng của API/Apps Script; chỉ yêu cầu nếu thật sự cần. |
| `https://www.googleapis.com/auth/script.storage` | Dùng Properties Service để lưu cấu hình/thuộc tính script. |
| `https://www.googleapis.com/auth/spreadsheets.readonly` | Scope đọc dữ liệu qua Google Sheets API khi dùng REST API và phù hợp với cách truy cập đó. |

Scope cần dùng phụ thuộc **dịch vụ và cách gọi cụ thể**. Ví dụ, `SpreadsheetApp.getActiveSpreadsheet()` trong script gắn với một file có thể dùng `spreadsheets.currentonly`; gọi REST API hoặc mở spreadsheet khác có thể cần scope khác. Đừng thêm toàn bộ scope trong bảng chỉ vì chúng xuất hiện ở đây.

### 5.1. Đặt scope rõ trong appsscript.json

Mở Apps Script editor → **Project Settings** → bật hiển thị `appsscript.json` trong editor nếu cần. Một manifest minh họa cho script gửi request tới API bên ngoài, đọc API key từ Script Properties và ghi vào spreadsheet hiện tại:

```json
{
  "timeZone": "Asia/Ho_Chi_Minh",
  "exceptionLogging": "STACKDRIVER",
  "runtimeVersion": "V8",
  "oauthScopes": [
    "https://www.googleapis.com/auth/script.external_request",
    "https://www.googleapis.com/auth/script.storage",
    "https://www.googleapis.com/auth/spreadsheets.currentonly"
  ]
}
```

Manifest này là **ví dụ theo đúng chức năng trong bài**, không phải cấu hình mặc định bắt buộc cho mọi Apps Script. Nếu script không dùng Properties Service thì xem xét bỏ `script.storage`; nếu không ghi spreadsheet hiện tại thì không cần scope spreadsheet chỉ vì ví dụ có nó. Nếu script gọi `SpreadsheetApp.openById()` hoặc Google APIs trên các file khác, phải đánh giá scope tương ứng và quyền thực tế trước khi mở rộng.

Nếu không khai báo `oauthScopes`, Apps Script có thể tự xác định một số scope cần thiết từ mã. Khai báo tường minh giúp người quản trị rà soát quyền dễ hơn, nhưng đồng nghĩa bạn phải cập nhật danh sách khi thêm dịch vụ mới. Sau khi thay đổi manifest, chạy lại hàm để người dùng xem và chấp thuận các quyền mới nếu được yêu cầu.

### 5.2. Scope rộng không làm API bên ngoài tự cấp quyền

Scope `script.external_request` chỉ cho phép Apps Script thực hiện HTTP request. Nó **không**:

- Tạo API key cho bạn.
- Cấp quyền `sales.read` ở nhà cung cấp.
- Đăng nhập người dùng vào dịch vụ bên ngoài.
- Cho phép đọc mọi spreadsheet trong Drive.
- Vượt qua chính sách quản trị của Google Workspace hoặc giới hạn của API.

Ngược lại, API key hoặc token `sales.read` của nhà cung cấp không thay thế scope `script.external_request` mà Apps Script cần để gọi `UrlFetchApp`.

## 6. Lưu thông tin xác thực an toàn

Không ghi API key hoặc token vào:

- Ô trong spreadsheet hoặc tab ẩn.
- Mã nguồn công khai hoặc repository dùng chung.
- URL/query string.
- `Logger.log()`, thông báo lỗi, email hoặc nội dung báo cáo.

Với API key dùng chung cho một script có phạm vi editor hạn chế, có thể lưu trong **Script Properties**:

1. Mở Apps Script editor.
2. Chọn **Project Settings**.
3. Tìm **Script Properties**.
4. Thêm khóa `SALES_API_KEY` với giá trị API key do nhà cung cấp cấp.
5. Không dán giá trị khóa vào ô tính hoặc log.

Đọc khóa trong mã:

```javascript
const apiKey = PropertiesService.getScriptProperties()
  .getProperty('SALES_API_KEY');

if (!apiKey) {
  throw new Error('Missing script property SALES_API_KEY');
}
```

**Script Properties không phải kho bí mật chống lại script editor.** Người có quyền chỉnh sửa project có thể thay đổi mã để đọc hoặc gửi thông tin xác thực. Chỉ cấp quyền editor cho người được tin cậy; với credential có giá trị cao, dùng giải pháp quản lý bí mật được tổ chức phê duyệt (ví dụ Google Cloud Secret Manager qua cấu hình IAM phù hợp) hoặc một backend/proxy quản lý credential.

Phân biệt:

| Nơi lưu | Phạm vi | Khi nào cân nhắc |
|---|---|---|
| **Script Properties** | Dùng chung trong project. | Cấu hình hoặc API key dùng chung khi nhóm editor được kiểm soát. |
| **User Properties** | Theo từng người dùng. | Token OAuth riêng của từng người khi mỗi người kết nối tài khoản của họ. |
| **Document Properties** | Theo tài liệu/script gắn với tài liệu, tùy loại project. | Trạng thái cấu hình gắn với tài liệu; không coi là kho bí mật nếu nhiều editor có thể thao tác script. |
| **Secret Manager / backend được quản trị** | Theo IAM và chính sách tổ chức. | Credential nhạy cảm, ứng dụng vận hành quan trọng hoặc cần audit/rotation chặt chẽ. |

## 7. Gọi API có xác thực bằng UrlFetchApp

Giả sử nhà cung cấp dùng header `X-API-Key`. URL và tên header dưới đây là ví dụ; hãy thay bằng tài liệu API thật.

```javascript
function fetchPaidSalesPage_(pageToken, apiKey) {
  let url = 'https://api.example.com/v1/sales' +
    '?from=2026-07-01' +
    '&to=2026-07-31' +
    '&status=PAID' +
    '&pageSize=100';

  if (pageToken) {
    url += '&pageToken=' + encodeURIComponent(pageToken);
  }

  return fetchJsonWithRetry_(url, apiKey);
}
```

Không đưa `apiKey` vào thông báo lỗi. Mã trạng thái thường đủ để xác định bước điều tra tiếp theo; nếu cần thêm chi tiết, chỉ ghi mã yêu cầu (request ID) hoặc thông tin đã được làm sạch, không ghi body có thể chứa dữ liệu cá nhân.

### 7.1. Nếu API dùng Bearer token

Thay header xác thực theo tài liệu của nhà cung cấp:

```javascript
headers: {
  Authorization: 'Bearer ' + providerAccessToken,
  Accept: 'application/json'
}
```

`providerAccessToken` phải được lấy từ luồng OAuth của **nhà cung cấp**, có scope được phê duyệt và còn hiệu lực. Không thay nó bằng `ScriptApp.getOAuthToken()` trừ khi đích là Google API và token Google có đúng scope cần thiết.

## 8. Phân trang, retry và giới hạn tốc độ

Một endpoint có thể chỉ trả tối đa 100 bản ghi mỗi lần. Nếu phản hồi có `nextPageToken`, script phải tiếp tục gọi trang kế tiếp cho đến khi token rỗng. Không giả định trang đầu là toàn bộ tháng.

### 8.1. Thu thập tất cả trang

```javascript
function fetchAllPaidSales_(apiKey) {
  const allRecords = [];
  const seenTokens = Object.create(null);
  let pageToken = '';

  for (let page = 0; page < 100; page++) {
    const payload = fetchPaidSalesPage_(pageToken, apiKey);
    if (!payload || !Array.isArray(payload.data)) {
      throw new Error('Unexpected sales API response schema');
    }

    allRecords.push.apply(allRecords, payload.data);
    const nextToken = payload.nextPageToken || '';
    if (!nextToken) {
      return allRecords;
    }
    if (seenTokens[nextToken]) {
      throw new Error('Repeated pagination token');
    }
    seenTokens[nextToken] = true;
    pageToken = nextToken;
  }

  throw new Error('Sales API exceeded the page safety limit');
}
```

Giới hạn 100 trang là **chốt an toàn cho ví dụ**, không phải quota chính thức của Google hoặc nhà cung cấp. Thay đổi theo quy mô dữ liệu, giới hạn API và thời gian thực thi được phép. Nếu dữ liệu lớn hơn, cân nhắc chia kỳ, chạy theo lô hoặc dùng pipeline dữ liệu phù hợp.

### 8.2. Retry có chọn lọc

Một số lỗi có thể tạm thời: `429` (rate limit), `500`, `502`, `503`, `504`. Có thể retry với exponential backoff và jitter:

```javascript
function fetchJsonWithRetry_(url, apiKey) {
  const retryable = [429, 500, 502, 503, 504];

  for (let attempt = 0; attempt < 4; attempt++) {
    const response = UrlFetchApp.fetch(url, {
      method: 'get',
      headers: {
        'X-API-Key': apiKey,
        Accept: 'application/json'
      },
      muteHttpExceptions: true
    });

    const status = response.getResponseCode();
    if (status >= 200 && status < 300) {
      try {
        return JSON.parse(response.getContentText('UTF-8'));
      } catch (error) {
        throw new Error('API returned invalid JSON');
      }
    }

    if (retryable.indexOf(status) === -1 || attempt === 3) {
      throw new Error('API returned HTTP ' + status);
    }

    const delayMs = Math.min(8000, 500 * Math.pow(2, attempt)) +
      Math.floor(Math.random() * 250);
    Utilities.sleep(delayMs);
  }

  throw new Error('API retry attempts exhausted');
}
```

Trong production, nếu nhà cung cấp gửi header `Retry-After`, hãy tôn trọng giá trị đó theo tài liệu. Không retry vô hạn. Các lỗi `400` thường là request sai; `401` thường là thiếu/sai/hết hạn thông tin xác thực; `403` có thể là thiếu quyền hoặc scope; `404` thường là endpoint/tài nguyên không tồn tại. Retry liên tục không sửa được những lỗi cấu hình này.

**Chú ý với POST:** không tự retry một yêu cầu ghi/tạo giao dịch nếu API không bảo đảm idempotency. Nếu nhà cung cấp hỗ trợ `Idempotency-Key`, dùng khóa duy nhất cho một thao tác nghiệp vụ để tránh tạo đơn hoặc thanh toán lặp.

### 8.3. Tránh vượt quota

- Chỉ gọi endpoint và khoảng ngày cần thiết.
- Dùng phân trang theo tài liệu, không tải toàn bộ lịch sử trong mỗi lần chạy.
- Ghi dữ liệu vào Sheets bằng `setValues()` theo lô, tránh gọi `setValue()` cho từng ô.
- Chỉ dùng `fetchAll()` cho request độc lập khi API cho phép tải song song; nếu không, có thể vi phạm rate limit.
- Theo dõi quota Apps Script, giới hạn thời gian thực thi và quota riêng của API; các giới hạn thay đổi theo loại tài khoản và chính sách hiện hành.

## 9. Kiểm tra schema và ghi dữ liệu theo lô

Không ghi ngay JSON thô vào dashboard. Trước tiên cần kiểm tra:

- `orderId` có mặt, đúng kiểu chuỗi và duy nhất.
- `businessDate` đúng định dạng và là ngày hợp lệ.
- `region` có giá trị thuộc danh mục cho phép.
- `status` đúng là `PAID` khi endpoint được yêu cầu trả PAID.
- `currency` đúng mã tiền tệ được phép.
- `netSales` là số hữu hạn, không phải `NaN`, `Infinity` hoặc chuỗi tùy ý.
- Số bản ghi và tổng doanh số phù hợp số kiểm soát.

### 9.1. Hàm nhập mẫu hoàn chỉnh

Đoạn mã sau kết hợp API key trong Script Properties, phân trang, xác thực phản hồi, kiểm tra khóa và ghi dữ liệu vào tab `Staging`. Hãy tạo sẵn tab này với quyền truy cập phù hợp.

```javascript
function importPaidSales() {
  const apiKey = PropertiesService.getScriptProperties()
    .getProperty('SALES_API_KEY');
  if (!apiKey) {
    throw new Error('Missing script property SALES_API_KEY');
  }

  const records = fetchAllPaidSales_(apiKey);
  const seenIds = Object.create(null);

  const rows = records.map(function(item) {
    if (!item || typeof item.orderId !== 'string' ||
        !/^ORD-[0-9]+$/.test(item.orderId)) {
      throw new Error('Invalid order ID in API response');
    }
    if (seenIds[item.orderId]) {
      throw new Error('Duplicate order ID in API response');
    }
    seenIds[item.orderId] = true;

    if (item.status !== 'PAID' || item.currency !== 'VND') {
      throw new Error('Unexpected status or currency');
    }
    if (typeof item.region !== 'string' || !item.region) {
      throw new Error('Missing region');
    }

    if (typeof item.businessDate !== 'string' ||
        !/^\d{4}-\d{2}-\d{2}$/.test(item.businessDate)) {
      throw new Error('Invalid business date format');
    }

    const businessDate = Utilities.parseDate(
      item.businessDate,
      'Asia/Ho_Chi_Minh',
      'yyyy-MM-dd'
    );
    const normalizedDate = Utilities.formatDate(
      businessDate,
      'Asia/Ho_Chi_Minh',
      'yyyy-MM-dd'
    );
    if (normalizedDate !== item.businessDate) {
      throw new Error('Invalid business date');
    }

    if (typeof item.netSales !== 'number' ||
        !Number.isFinite(item.netSales) || item.netSales < 0) {
      throw new Error('Invalid net sales amount');
    }
    const netSales = item.netSales;

    return [
      item.orderId,
      businessDate,
      item.region,
      netSales,
      item.currency,
      item.status
    ];
  });

  const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = spreadsheet.getSheetByName('Staging');
  if (!sheet) {
    throw new Error('Missing Staging sheet');
  }

  const headers = [[
    'order_id',
    'business_date',
    'region',
    'net_sales_million_vnd',
    'currency',
    'status'
  ]];

  // Chỉ ghi sau khi tất cả trang và bản ghi đã được kiểm tra.
  sheet.getRange(1, 1, 1, headers[0].length).setValues(headers);
  const oldLastRow = sheet.getLastRow();
  if (oldLastRow > 1) {
    sheet.getRange(2, 1, oldLastRow - 1, headers[0].length)
      .clearContent();
  }

  if (rows.length > 0) {
    sheet.getRange(2, 1, rows.length, headers[0].length)
      .setValues(rows);
    sheet.getRange(2, 2, rows.length, 1)
      .setNumberFormat('yyyy-mm-dd');
  }

  const totalNetSales = rows.reduce(function(sum, row) {
    return sum + row[3];
  }, 0);
  Logger.log('Imported rows: ' + rows.length);
  Logger.log('Validated net sales total: ' + totalNetSales);
}
```

Hàm mẫu giả định `businessDate` là ngày ISO không kèm giờ và `netSales` tính bằng triệu VND. Nếu API trả timestamp, số tiền theo VND nguyên hoặc có nhiều currency, phải thay đổi quy tắc parse và tên cột cho phù hợp. Không chuyển timestamp thành ngày bằng cách cắt chuỗi nếu nghiệp vụ yêu cầu chuyển múi giờ trước.

Trong hệ thống quan trọng, có thể ghi vào tab staging tạm, xác minh số dòng/tổng, rồi mới công bố dữ liệu mới. Tránh xóa dữ liệu đang dùng trước khi toàn bộ trang API đã tải và xác thực thành công.

### 9.2. Vì sao ghi theo lô?

Gọi `setValue()` từng ô trong vòng lặp tạo nhiều lượt giao tiếp với spreadsheet và làm tăng thời gian thực thi. `setValues()` ghi một ma trận hai chiều trong một lần, nhanh và dễ kiểm tra số dòng/cột hơn. Ma trận phải có **cùng số cột ở mọi hàng** và khớp kích thước vùng đích.

## 10. Phân biệt xác thực người dùng, trigger và custom function

### 10.1. Ai là người thực thi?

Các ngữ cảnh chạy Apps Script có thể khác nhau:

| Cách chạy | Danh tính/quyền đáng lưu ý |
|---|---|
| Người dùng bấm Run trong editor | Chạy theo tài khoản đã cấp quyền khi thực thi. |
| Hàm gắn menu do người dùng chọn | Chạy trong ngữ cảnh người dùng thao tác, với quyền họ đã cấp. |
| **Installable time-driven trigger** | Chạy bằng tài khoản của người đã tạo trigger. |
| **Installable trigger** khác | Thường chạy bằng tài khoản người tạo trigger, không tự đổi sang người sửa ô gần nhất. |
| Simple trigger như `onEdit(e)` | Có giới hạn; không thể dùng tùy ý các dịch vụ yêu cầu cấp quyền như một lần chạy được người dùng ủy quyền. |
| Custom function trong ô | Có hạn chế về dịch vụ cần authorization và tương tác; không dùng làm nơi gọi API cần cấp quyền. |

Vì vậy, một trigger hằng ngày có thể ngừng chạy hoặc mất quyền khi **tài khoản người tạo trigger** bị thu hồi quyền, rời tổ chức hoặc token không còn hợp lệ. Nên có chủ sở hữu vận hành rõ ràng, tài khoản phù hợp theo chính sách tổ chức và quy trình bàn giao trigger.

### 10.2. Không đưa UrlFetchApp vào custom function để tự động gọi mỗi ô

Không thiết kế công thức kiểu `=GET_API(A2)` để mỗi dòng trong spreadsheet tự gọi API. Custom function có giới hạn thời gian, số lần tính lại, khả năng truy cập dịch vụ cần quyền và dễ tạo nhiều request ngoài ý muốn. Dùng một hàm menu hoặc trigger được cấp quyền, tải dữ liệu theo lô, sau đó để công thức/QUERY/Pivot xử lý dữ liệu đã nạp.

### 10.3. Web app chạy dưới quyền ai?

Khi triển khai Apps Script thành web app, có lựa chọn chạy **as the user accessing the web app** hoặc **as the user deploying the web app** tùy loại triển khai. Nếu chạy dưới tài khoản người triển khai, request có thể sử dụng quyền của tài khoản đó. Không tin dữ liệu đầu vào từ trình duyệt; phải xác thực người gọi, kiểm tra quyền đối với từng hành động và không cho người dùng tự truyền một spreadsheet ID hoặc URL tùy ý để script đọc thay họ.

## 11. Các lỗi API và cách điều tra

| Mã/tình huống | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| Apps Script yêu cầu cấp quyền | Scope mới hoặc dịch vụ cần authorization chưa được cấp. | Rà manifest, xác nhận chức năng cần quyền, chạy lại và chấp thuận theo chính sách. |
| `401 Unauthorized` | API key/token sai, thiếu hoặc hết hạn. | Kiểm tra credential và luồng refresh; không log token. |
| `403 Forbidden` | Tài khoản/credential không có quyền hoặc thiếu provider scope. | Kiểm tra quyền tài nguyên, scope API và chính sách nhà cung cấp. |
| `400 Bad Request` | Tham số, định dạng hoặc payload sai. | Kiểm tra tài liệu, ngày, bộ lọc, schema; không retry mù. |
| `404 Not Found` | Sai endpoint hoặc ID tài nguyên. | Xác minh URL, phiên bản API và tài nguyên. |
| `429 Too Many Requests` | Vượt giới hạn tốc độ. | Backoff, tôn trọng `Retry-After`, giảm tần suất và phân trang. |
| `500`/`502`/`503`/`504` | Lỗi máy chủ hoặc gateway tạm thời. | Retry có giới hạn, ghi request ID và theo dõi trạng thái dịch vụ. |
| JSON parse error | Response rỗng, HTML lỗi hoặc schema thay đổi. | Kiểm tra status/content type, không giả định mọi phản hồi đều JSON. |
| Tổng sai nhưng HTTP 200 | Dữ liệu hợp lệ về HTTP nhưng sai phạm vi, trạng thái hoặc thiếu trang. | Kiểm tra filter, phân trang, số bản ghi, currency, kỳ và số kiểm soát. |
| Trigger chạy hai lần | Lịch chạy chồng hoặc có nhiều trigger. | Dùng LockService, idempotency và rà danh sách trigger. |

HTTP 200 chỉ cho biết request thành công theo giao thức. Nó không bảo đảm dữ liệu đúng nghiệp vụ hoặc đầy đủ. Một API có thể trả 200 với `data: []`, trả trang đầu mà chưa có trang tiếp theo hoặc trả số tiền theo đơn vị khác.

## 12. Bảo vệ dữ liệu và credential trong quy trình BI

- Chỉ gọi **HTTPS** với endpoint đã được tổ chức phê duyệt; không bỏ qua xác minh chứng thư.
- Cố định host/API base URL được phép; không cho người dùng không tin cậy nhập URL tùy ý vào ô rồi để script gọi URL đó.
- Gửi credential trong header theo hướng dẫn nhà cung cấp; tránh query string và log.
- Chỉ yêu cầu OAuth scopes cần cho chức năng; tránh scope Drive/Sheets toàn quyền khi chỉ cần spreadsheet hiện tại.
- Chỉ nhập các trường cần thiết; loại bỏ PII không phục vụ KPI trước khi ghi vào bảng chia sẻ.
- Giới hạn editor của Apps Script project và spreadsheet; editor của project có thể đọc/sửa mã, vì vậy có thể ảnh hưởng credential lưu trong Script Properties.
- Kiểm soát quyền của trigger creator và lịch sử triển khai; rà soát khi người vận hành rời tổ chức.
- Không ghi toàn bộ response body vào log nếu có thông tin cá nhân, token hoặc dữ liệu nhạy cảm.
- Với dữ liệu lớn hoặc nhạy cảm, dùng backend/ETL và kho bí mật được quản trị thay vì biến một spreadsheet thành hệ thống tích hợp trung tâm.

## 13. Bộ kiểm thử chấp nhận

Dùng dữ liệu mẫu tại mục 2. Endpoint được yêu cầu lọc `status=PAID`, ngày từ `2026-07-01` đến `2026-07-31`, tiền tệ VND và phân trang theo `nextPageToken`.

| Ca kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 — Xác thực thành công | API key đúng, endpoint trả JSON. | Nhận được 4 đơn PAID. |
| T02 — Thiếu API key | Xóa Script Property `SALES_API_KEY` trong bản thử. | Dừng trước khi gọi API, báo thiếu cấu hình; không ghi dữ liệu mới. |
| T03 — API key sai | Nhà cung cấp trả 401. | Không retry vô hạn; báo HTTP 401, không in key. |
| T04 — Thiếu scope/permission | Nhà cung cấp trả 403. | Kiểm tra quyền API/provider scope, không nhầm với scope Apps Script. |
| T05 — Nhiều trang | Trang đầu có `nextPageToken`, trang sau có dữ liệu. | Gộp đủ trang, không bỏ sót bản ghi. |
| T06 — Token lặp | API trả lại một page token đã dùng. | Dừng với lỗi phân trang để tránh vòng lặp. |
| T07 — ID trùng | Hai bản ghi cùng `orderId`. | Validation thất bại trước khi ghi Staging. |
| T08 — Ngày sai | `businessDate` không parse được hoặc sai định dạng. | Dừng; không công bố dữ liệu chưa chuẩn hóa. |
| T09 — Số tiền sai | `netSales` là text không chuyển được hoặc số âm ngoài quy tắc. | Dừng với lỗi dữ liệu. |
| T10 — Sai tiền tệ/trạng thái | Response có `USD` hoặc `CANCELLED`. | Không nhận vào KPI PAID VND. |
| T11 — Đối soát | Bốn đơn PAID của mẫu. | Tổng **500 triệu VND**, North **210**, South **290**. |
| T12 — Lỗi tạm thời | API trả 429/503 rồi phục hồi. | Retry có giới hạn và backoff. |
| T13 — Lỗi request | API trả 400/404. | Không retry vô ích; kiểm tra endpoint/tham số. |
| T14 — Ghi dữ liệu | Tất cả trang và bản ghi đã hợp lệ. | Ghi theo lô, không để vùng kết quả có dòng cũ lẫn dữ liệu mới. |
| T15 — Trigger | Trigger chạy dưới tài khoản đã tạo và được cấp quyền. | Ghi thành công; lỗi được theo dõi và có người chịu trách nhiệm. |

**Số kiểm soát để tự xác minh:** 4 đơn PAID; gross 530; discount 30; net 500 triệu VND; North 210; South 290. Hai đơn không phải PAID có net 120 triệu VND. Không cộng 120 vào KPI PAID.

## 14. Bài tập thực hành

Tạo một Apps Script gắn với spreadsheet có tab `Staging`. Sử dụng API minh họa ở mục 2, không dùng credential thật của tổ chức trong bài tập. Tự làm trước khi xem đáp án:

1. Viết một hàm `UrlFetchApp.fetch()` gửi GET tới endpoint bán hàng và đọc HTTP status cùng JSON body.
2. Giải thích vì sao phải đặt `muteHttpExceptions: true` khi muốn tự xử lý status 401, 403, 429 và 500.
3. Nêu scope Apps Script tối thiểu cho ví dụ dùng `UrlFetchApp`, Script Properties và ghi vào spreadsheet hiện tại. Vì sao không thêm Drive scope nếu không dùng Drive?
4. Phân biệt `script.external_request`, `sales.read` của nhà cung cấp và `ScriptApp.getOAuthToken()`.
5. API trả 150 bản ghi mỗi trang và `nextPageToken`. Mô tả điều kiện dừng, cách phát hiện token lặp và cách tránh bỏ sót trang.
6. Nêu những trường cần xác thực trước khi ghi dữ liệu JSON vào Staging.
7. Vì sao không nên log API key, bearer token hoặc toàn bộ response body?
8. Nếu một installable time-driven trigger do analyst A tạo, script chạy dưới danh tính nào? Điều gì xảy ra khi A rời tổ chức?
9. Khi API trả 429, đề xuất cách retry. Vì sao không retry 401/403 vô hạn?
10. Tính tổng `PAID` của bộ dữ liệu mẫu và giải thích vì sao tổng tất cả trạng thái khác KPI báo cáo.

### Đáp án tự đối chiếu

1. Dùng `UrlFetchApp.fetch(url, {method: 'get', headers: {Accept: 'application/json'}, muteHttpExceptions: true})`; lấy `getResponseCode()` rồi parse `getContentText('UTF-8')` khi status thành công.
2. Khi `muteHttpExceptions` là `true`, script nhận `HTTPResponse` cho status lỗi và tự quyết định retry, dừng hoặc thông báo. Nếu không, phản hồi lỗi HTTP có thể ném exception trước khi script đọc mã trạng thái theo cách mong muốn.
3. Ví dụ này dùng `script.external_request`, `script.storage` và `spreadsheets.currentonly`. Không thêm Drive scope vì không gọi Drive; nếu đổi cách truy cập file thì đánh giá scope mới riêng.
4. `script.external_request` cho phép gửi request ra ngoài; `sales.read` là scope do nhà cung cấp phát hành cho token của họ; `ScriptApp.getOAuthToken()` là token Google đại diện người đang chạy script với scope đã được cấp, không phải token bán hàng.
5. Tiếp tục đến khi `nextPageToken` rỗng; lưu token đã thấy để phát hiện lặp; giới hạn số trang và báo lỗi nếu vượt; chỉ ghi sau khi thu thập và xác thực toàn bộ trang.
6. ID duy nhất, ngày hợp lệ, vùng có giá trị, status đúng PAID, currency VND, netSales hữu hạn và đúng đơn vị, schema/field đầy đủ, số bản ghi và tổng kiểm soát.
7. Log có thể được nhiều người có quyền project xem hoặc lưu lại; token/API key là thông tin xác thực, response body có thể chứa PII. Chỉ ghi status, request ID và số tổng hợp đã làm sạch.
8. Trigger cài đặt chạy bằng tài khoản **người tạo trigger**. Nếu A rời tổ chức hoặc mất quyền, trigger có thể ngừng hoạt động; phải bàn giao owner/trigger theo quy trình.
9. Retry 429 với backoff, jitter và tôn trọng `Retry-After`; retry giới hạn cho lỗi tạm thời. 401/403 thường cần sửa credential/quyền/scope nên retry liên tục không giải quyết được.
10. PAID = **120 + 180 + 90 + 110 = 500 triệu VND**; North **210**, South **290**. Tổng mọi trạng thái là **620**, cao hơn 120 vì gồm CANCELLED 50 và REFUNDED 70, không thuộc KPI PAID.

## 15. Checklist trước khi vận hành API ingestion

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **API contract** | Endpoint, method, schema, đơn vị, timezone, filter và pagination được xác nhận. |
| **HTTP** | Kiểm tra status, JSON, header và lỗi; không giả định 200 nghĩa là dữ liệu đúng. |
| **Apps Script scopes** | Chỉ yêu cầu `script.external_request`, quyền spreadsheet/storage hoặc scope khác khi tính năng thật sự cần. |
| **Provider authorization** | API key/OAuth token và provider scopes được cấp đúng tài khoản, endpoint và thời hạn. |
| **Credential storage** | Không nằm trong ô tính, URL, mã nguồn chia sẻ hoặc log; editor project được kiểm soát. |
| **Pagination** | Không bỏ trang, phát hiện token lặp, có giới hạn an toàn. |
| **Retry/rate limit** | Chỉ retry lỗi tạm thời, có backoff và giới hạn; POST có idempotency khi cần. |
| **Validation** | ID duy nhất, ngày hợp lệ, currency/status đúng, số tiền hữu hạn và đúng đơn vị. |
| **Batch write** | Ghi theo lô sau khi kiểm tra; không trộn dữ liệu cũ và mới. |
| **Reconciliation** | 4 đơn PAID, tổng 500, North 210, South 290; loại 120 của trạng thái khác. |
| **Execution identity** | Owner trigger, quyền spreadsheet và quy trình bàn giao được xác định. |
| **Monitoring** | Ghi status/request ID/số tổng hợp an toàn; có người nhận xử lý lỗi. |
| **Data protection** | Chỉ lấy trường cần thiết; giới hạn editor; không gửi PII hoặc token cho endpoint không được duyệt. |

**Ghi nhớ:** `UrlFetchApp` là công cụ gửi HTTP request; **OAuth scopes của Apps Script** chỉ định quyền script cần, còn **API key/OAuth scope của nhà cung cấp** quyết định API bên ngoài cho phép truy cập gì. Hãy giữ credential ngoài ô tính và log, phân trang đầy đủ, kiểm tra response trước khi ghi theo lô, đồng thời xác định rõ tài khoản chạy trigger. Khi quyền được giới hạn đúng và số liệu được đối soát độc lập, Apps Script có thể trở thành một mắt xích đáng tin cậy trong quy trình cập nhật báo cáo BI.
