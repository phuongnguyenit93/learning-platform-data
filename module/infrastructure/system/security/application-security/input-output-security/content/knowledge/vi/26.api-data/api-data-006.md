# Kiểm tra pagination, sort và filter input

Endpoint trả danh sách thường nhận các tham số phân trang, sắp xếp và lọc qua query string. Những tham số này quyết định số bản ghi được đọc, thứ tự kết quả và tập dữ liệu được truy vấn. Nếu không kiểm tra kiểu, phạm vi và lựa chọn được phép, client có thể tạo truy vấn rất tốn kém, đọc dữ liệu ngoài phạm vi quyền hoặc làm thay đổi cấu trúc SQL.

Trong kiểm soát dữ liệu không tin cậy của API, pagination, sort và filter phải được xem là một hợp đồng đầu vào có schema. Hãy parse tham số theo kiểu rõ ràng, giới hạn kích thước, từ chối giá trị mơ hồ, ánh xạ identifier qua allowlist và bind mọi giá trị truy vấn. Sau đó áp dụng authorization ở server trước khi trả kết quả. Không để client quyết định trực tiếp tên cột, biểu thức SQL hoặc phạm vi tenant.

## 1. Ba nhóm tham số có mục đích khác nhau

| Nhóm | Ví dụ | Điều cần kiểm soát |
|---|---|---|
| Pagination | `page=2`, `pageSize=25`, `cursor=...` | Kiểu số, giá trị tối thiểu/tối đa, overflow, chi phí offset hoặc cursor |
| Sort | `sort=createdAt`, `direction=desc` | Chỉ cho field và direction đã định nghĩa; thứ tự ổn định |
| Filter | `status=active`, `from=...`, `q=...`, `tag=a&tag=b` | Kiểu dữ liệu, enum, độ dài, số phần tử, quan hệ giữa field và quyền truy cập |

Các giá trị này thường đến từ URL và có thể được sửa trực tiếp bằng proxy hoặc client tùy ý. Kiểm tra ở giao diện giúp trải nghiệm tốt hơn nhưng server phải là nơi thực thi hợp đồng.

## 2. Định nghĩa schema query rõ ràng

Trước khi viết handler, hãy xác định danh sách tham số được hỗ trợ và semantics của từng tham số. Ví dụ endpoint danh sách đơn hàng có thể nhận:

| Tham số | Kiểu/hợp đồng | Mặc định | Giới hạn |
|---|---|---|---|
| `page` | Số nguyên dương | `1` | Tối đa theo giới hạn offset |
| `pageSize` | Số nguyên dương | `25` | `1..100` |
| `sort` | Enum field | `createdAt` | Chỉ field trong allowlist |
| `direction` | Enum | `desc` | `asc` hoặc `desc` |
| `status` | Enum | Không lọc | Các trạng thái nghiệp vụ hợp lệ |
| `from` | Ngày ISO-8601 theo hợp đồng | Không lọc | Ngày hợp lệ |
| `to` | Ngày ISO-8601 theo hợp đồng | Không lọc | Không sớm hơn `from` |
| `q` | Chuỗi tìm kiếm | Không lọc | Ví dụ tối đa 100 ký tự và 400 byte UTF-8 |
| `tag` | Danh sách enum/slug | Rỗng | Ví dụ tối đa 10 phần tử |

Hãy quyết định endpoint có từ chối query key không biết hay bỏ qua chúng. Với API nội bộ có hợp đồng chặt, từ chối key lạ giúp phát hiện client sai và tránh các tham số bị tầng khác diễn giải. Nếu cần tương thích ngược, có thể bỏ qua key không dùng nhưng phải đảm bảo gateway, cache và ứng dụng không hiểu khác nhau.

Không cho client gửi một object filter tùy ý rồi chuyển thẳng sang ORM. Schema cần xác định field nào được lọc, toán tử nào được hỗ trợ và kiểu value tương ứng. Ví dụ `status` là enum, `from`/`to` là thời gian, `q` là text có giới hạn; client không được tự chọn toán tử SQL hoặc tên thuộc tính nội bộ.

## 3. Xử lý query parameter lặp và kiểu dữ liệu mơ hồ

Query string có thể chứa cùng một key nhiều lần, ví dụ `page=1&page=999` hoặc `sort=name&sort=createdAt`. Framework và thư viện query parser có thể trả về giá trị đầu tiên, cuối cùng, một mảng hoặc object. Nếu proxy, middleware và handler chọn các giá trị khác nhau, validation có thể bị vượt qua.

Đối với tham số scalar như `page`, `pageSize`, `sort` và `direction`, hãy từ chối key lặp. Với tham số được định nghĩa là danh sách như `tag`, cho phép lặp có giới hạn và validate từng phần tử.

Ví dụ lấy query parameter một cách tường minh trong Express:

~~~js
function readQueryParams(req) {
  return new URL(req.originalUrl, 'https://internal.invalid').searchParams;
}

function getSingleParam(params, name) {
  const values = params.getAll(name);
  if (values.length > 1) {
    throw new Error(`Duplicate query parameter: ${name}`);
  }
  return values.length === 0 ? undefined : values[0];
}
~~~

Nếu framework có API chuẩn để lấy tất cả giá trị của query key, có thể dùng API đó. Mục tiêu là không âm thầm phụ thuộc vào quy tắc chọn first/last của parser. Cần thống nhất cách parse query string giữa reverse proxy, WAF và ứng dụng.

Không tự decode percent encoding nhiều lần. Dùng parser URL chuẩn một lần; từ chối chuỗi sai định dạng theo hành vi của thư viện. Với dấu `+`, nhớ query parser thường dùng quy tắc form URL-encoded nên có thể diễn giải thành dấu cách.

## 4. Validate pagination bằng số nguyên có giới hạn

Không dùng phép ép kiểu rộng như `parseInt(raw)` mà không kiểm tra toàn bộ chuỗi. `parseInt('25abc', 10)` vẫn trả về `25`; `Number('')` lại trả về `0`. Các hành vi này có thể khiến input sai định dạng được chấp nhận ngoài ý muốn.

Hãy yêu cầu chuỗi biểu diễn số nguyên theo grammar đã chọn, chuyển đổi, kiểm tra `Number.isSafeInteger`, rồi kiểm tra phạm vi:

~~~js
function parseBoundedInteger(raw, name, fallback, min, max) {
  if (raw === undefined) return fallback;
  if (typeof raw !== 'string' || !/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new Error(`${name} must be a decimal integer`);
  }

  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new Error(`${name} is outside the allowed range`);
  }
  return value;
}

const page = parseBoundedInteger(pageRaw, 'page', 1, 1, 10000);
const pageSize = parseBoundedInteger(pageSizeRaw, 'pageSize', 25, 1, 100);
~~~

Ví dụ từ chối số âm, số thập phân, exponent notation, chuỗi có ký tự thừa và số vượt miền an toàn của JavaScript. Nếu API muốn cho phép số có số 0 ở đầu hoặc khoảng trắng, hãy định nghĩa rõ và canonicalize nhất quán thay vì để parser tự quyết định.

### Tính offset an toàn

Với offset pagination, công thức thường là `(page - 1) * pageSize`. Dù hai input riêng lẻ hợp lệ, phép nhân vẫn có thể vượt giới hạn số nguyên an toàn hoặc tạo offset rất lớn.

~~~js
const MAX_OFFSET = 100_000;
const offset = (page - 1) * pageSize;
if (!Number.isSafeInteger(offset) || offset > MAX_OFFSET) {
  throw new Error('Requested page is too deep');
}
~~~

Giới hạn `MAX_OFFSET` nên dựa trên hiệu năng database và SLA của API, không chỉ dựa vào kiểu số. Nếu người dùng cần đi sâu qua tập dữ liệu lớn, hãy cân nhắc cursor/keyset pagination.

Không cho `pageSize=0` hoặc một page size cực lớn làm cơ chế lấy toàn bộ dữ liệu. Nếu cần export lớn, thiết kế endpoint export riêng với quyền, quota, job nền và streaming.

## 5. Offset pagination và cursor pagination

### Offset pagination

Offset pagination dễ dùng cho giao diện có số trang: server nhận `page` và `pageSize`, tính `OFFSET` và `LIMIT`. Tuy nhiên, offset lớn thường tốn chi phí vì database phải đi qua hoặc bỏ qua nhiều bản ghi. Khi dữ liệu thay đổi giữa hai request, người dùng có thể thấy bản ghi lặp hoặc bị bỏ sót.

Hãy giới hạn offset, chọn index phù hợp và dùng thứ tự ổn định. Nếu sort theo `created_at`, nhiều bản ghi có cùng timestamp; cần thêm tie-breaker duy nhất như `id` để thứ tự xác định.

### Cursor/keyset pagination

Cursor pagination tiếp tục từ khóa sắp xếp của bản ghi cuối trang trước thay vì bỏ qua một số lượng lớn bản ghi. Ví dụ với thứ tự `created_at DESC, id DESC`, điều kiện trang tiếp theo có thể so sánh cặp `(created_at, id)` với cursor cuối.

Cursor nên là token opaque do server tạo, có thể chứa hoặc tham chiếu:

- Giá trị sort key và tie-breaker.
- Phiên bản cấu trúc cursor.
- Ràng buộc với filter và sort đang dùng.
- Phạm vi tenant/user hoặc query scope.
- Thời hạn hết hạn và chữ ký/MAC nếu token được client gửi lại.

Không tin cursor do client tự tạo hoặc sửa. Nếu cursor được mã hóa/đóng gói, xác thực tính toàn vẹn trước khi dùng. Cursor không thay thế authorization; server vẫn phải áp dụng tenant scope và quyền trên mỗi request.

Không đổi filter hoặc sort giữa một chuỗi cursor nếu cursor được tạo cho query khác. Có thể lưu hash của filter/sort trong cursor và từ chối khi request tiếp theo không khớp. Cũng cần quy định cách xử lý bản ghi bị xóa hoặc cập nhật trong khi người dùng đang phân trang.

## 6. Sort chỉ chọn từ allowlist

Tên cột và hướng sắp xếp thường là SQL syntax, không phải value. Bind parameter không thể biến `ORDER BY ?` thành tên cột động trong phần lớn driver. Không nối trực tiếp `sort` hoặc `direction` từ query vào SQL.

Dùng mapping cố định:

~~~js
const sortColumns = new Map([
  ['createdAt', 'created_at'],
  ['name', 'display_name'],
  ['status', 'status']
]);

const sortDirections = new Map([
  ['asc', 'ASC'],
  ['desc', 'DESC']
]);

const sortColumn = sortColumns.get(sortRaw ?? 'createdAt');
const sortDirection = sortDirections.get(directionRaw ?? 'desc');

if (!sortColumn || !sortDirection) {
  throw new Error('Unsupported sort option');
}
~~~

Chỉ fragment lấy từ mapping do ứng dụng kiểm soát mới được ghép vào SQL. Không chỉ kiểm tra sort field bằng regex cho phép chữ/số/gạch dưới; một identifier hợp lệ về ký tự vẫn có thể trỏ đến cột nhạy cảm hoặc biểu thức ngoài ý muốn.

### Thứ tự ổn định và NULL

Thêm tie-breaker duy nhất vào `ORDER BY`, ví dụ `id ASC`, để các bản ghi có cùng sort key có thứ tự xác định. Xác định rõ cách database sắp xếp `NULL`; nếu API cần semantics giống nhau giữa nhiều database, biểu diễn thứ tự null tường minh trong query builder hoặc mapping cố định.

Không cho client gửi biểu thức `ORDER BY`, hàm SQL, tên JSON path hoặc tên quan hệ ORM tùy ý. Nếu cần nhiều tiêu chí sort, nhận danh sách enum có giới hạn, từ chối field trùng và luôn thêm tie-breaker server-side.

## 7. Filter theo schema, không nhận query language tùy ý

Filter là tập điều kiện nghiệp vụ có kiểu. Một schema đơn giản có thể gồm:

- `status`: enum như `pending`, `active`, `closed`.
- `from` và `to`: ngày/thời gian hợp lệ, có quy định timezone và inclusive/exclusive.
- `q`: chuỗi tìm kiếm có giới hạn độ dài và byte.
- `tag`: tối đa N slug đã chuẩn hóa.
- `minAmount` và `maxAmount`: số thập phân theo kiểu tiền tệ và miền giá trị được phép.

Kiểm tra từng field:

- Kiểu dữ liệu đúng; không chấp nhận object/array ở tham số scalar.
- Độ dài và kích thước byte có giới hạn.
- Enum phải nằm trong danh sách cho phép.
- Ngày phải parse được theo định dạng đã công bố; không dựa vào parser locale mơ hồ.
- Giá trị số phải hữu hạn, đúng scale và trong miền nghiệp vụ.
- Mảng phải giới hạn số phần tử, độ dài mỗi phần tử và loại bỏ/đối xử rõ với duplicate.
- Quan hệ giữa field phải hợp lệ, ví dụ `from <= to`, `minAmount <= maxAmount`.

Không cho client gửi toán tử tùy ý như `$where`, `regex`, `contains`, `raw`, hoặc object có thể được chuyển thẳng vào query builder. Hãy định nghĩa operator theo từng field và map sang hàm query cố định.

## 8. Ví dụ kiểm tra filter bằng schema

Ví dụ dùng Zod để minh họa hợp đồng sau khi query parameter đã được lấy theo quy tắc scalar/list rõ ràng:

~~~js
import { z } from 'zod';

const filterSchema = z.object({
  status: z.enum(['pending', 'active', 'closed']).optional(),
  q: z.string().trim().min(1).max(100).optional(),
  from: z.string().datetime({ offset: true }).optional(),
  to: z.string().datetime({ offset: true }).optional(),
  tag: z.array(
    z.string().regex(/^[a-z0-9-]{1,40}$/)
  ).max(10).optional()
}).strict().superRefine((value, context) => {
  if (value.from && value.to && Date.parse(value.from) > Date.parse(value.to)) {
    context.addIssue({
      code: z.ZodIssueCode.custom,
      path: ['to'],
      message: 'to must be greater than or equal to from'
    });
  }
});

const filters = filterSchema.parse(parsedFilterInput);
~~~

Trong thực tế, `tag` cần được tạo từ `getAll('tag')`; các field scalar cần `getSingleParam` để từ chối key lặp. Không truyền trực tiếp `req.query` vào schema nếu parser có thể tạo nested object hoặc array ngoài hợp đồng. Có thể dùng schema riêng cho toàn bộ query sau bước chuẩn hóa cấu trúc.

Zod `.strict()` từ chối key không khai báo. Nếu API có chính sách bỏ qua key lạ vì tương thích, hãy thay đổi rõ ràng và kiểm thử các tầng khác để tránh parser differential. Schema validation không thay thế authorization hoặc parameterization.

## 9. Query database an toàn

Sau validation, mọi filter value vẫn phải được bind. Sort identifier chỉ được ghép từ allowlist. Ví dụ PostgreSQL:

~~~js
const values = [tenantId];
const predicates = ['tenant_id = $1'];

if (filters.status) {
  values.push(filters.status);
  predicates.push(`status = $${values.length}`);
}

if (filters.from) {
  values.push(filters.from);
  predicates.push(`created_at >= $${values.length}`);
}

if (filters.to) {
  values.push(filters.to);
  predicates.push(`created_at <= $${values.length}`);
}

const whereSql = predicates.join(' AND ');
values.push(pageSize);
const limitPlaceholder = `$${values.length}`;
values.push(offset);
const offsetPlaceholder = `$${values.length}`;

const sql = `
  SELECT id, display_name, status, created_at
  FROM records
  WHERE ${whereSql}
  ORDER BY ${sortColumn} ${sortDirection}, id ASC
  LIMIT ${limitPlaceholder}
  OFFSET ${offsetPlaceholder}
`;

const result = await pool.query(sql, values);
~~~

Trong ví dụ, `tenant_id` đến từ identity đã xác thực trên server, không lấy từ query parameter. `sortColumn` và `sortDirection` đã được ánh xạ từ allowlist. Các giá trị status, ngày, limit và offset được bind. Cú pháp placeholder cần điều chỉnh theo driver/database.

Nếu có filter `IN`, tạo placeholder cho từng phần tử hoặc dùng API array parameter chính thức của database. Giới hạn số phần tử. Nếu dùng `LIKE`, nhớ `%` và `_` vẫn là wildcard dù value đã bind; escape wildcard theo dialect khi nghiệp vụ yêu cầu tìm literal.

## 10. Authorization và tenant scope phải do server quyết định

Filter không phải cơ chế phân quyền. Không cho client tự gửi `tenantId`, `ownerId`, `isAdmin`, `includeDeleted` hoặc field tương tự để quyết định phạm vi dữ liệu nếu server có thể xác định chúng từ principal đã xác thực.

Áp dụng scope bắt buộc từ server vào mọi query, ví dụ `tenant_id = currentPrincipal.tenantId`. Nếu người dùng được phép xem một tập con dữ liệu, lấy phạm vi đó từ authorization service hoặc policy đã kiểm tra. Filter client chỉ được thu hẹp tập dữ liệu trong phạm vi được phép, không được mở rộng.

Các tham số như `includeArchived`, `withSensitiveFields` hoặc `expand` có thể làm lộ dữ liệu nếu không gắn với quyền. Hãy kiểm tra quyền riêng cho từng capability và không trả field nhạy cảm chỉ vì client yêu cầu.

## 11. Giới hạn chi phí và chống lạm dụng

Một query hợp lệ về cú pháp vẫn có thể rất tốn kém. Đặt giới hạn cho:

- `pageSize`, offset tối đa và số trường sort.
- Số filter, số tag/ID trong danh sách và độ dài search text.
- Khoảng thời gian tối đa của truy vấn lịch sử nếu nghiệp vụ cho phép.
- Số lượng join/expand/include mà API hỗ trợ.
- Thời gian thực thi query, số query đồng thời và rate limit theo user/tenant.
- Kích thước response và tổng số bản ghi được trả.

Tạo index phù hợp với filter/sort thường dùng. Không cho client yêu cầu sort theo field không có index nếu có thể gây full scan hoặc sort lớn. Với count tổng, cân nhắc chi phí riêng; không phải endpoint nào cũng cần `COUNT(*)` chính xác trên tập dữ liệu rất lớn.

Nếu cần export, dùng job nền, quota, quyền riêng và streaming. Đừng nới pageSize vô hạn để phục vụ export vì nó có thể làm cạn bộ nhớ và connection pool.

## 12. Canonicalization, defaults và error handling

Canonicalization giúp có một biểu diễn nhất quán trước khi validation. Ví dụ enum sort có thể quy định chỉ nhận chữ thường; slug tag có thể trim và lowercase theo hợp đồng. Không tự sửa mọi input bằng cách cắt hoặc decode lặp; việc biến đổi phải rõ ràng và không làm thay đổi ý nghĩa ngoài dự kiến.

Defaults phải được áp dụng sau khi kiểm tra tham số: nếu thiếu `page`, dùng 1; nếu thiếu `pageSize`, dùng 25; nếu thiếu sort, dùng `createdAt DESC`. Giá trị sai định dạng nên bị từ chối, không âm thầm quay về default vì điều đó che lỗi client và có thể tạo hành vi khác nhau.

Trả `400 Bad Request` cho query parameter sai kiểu, trùng scalar key, enum không hợp lệ hoặc filter mâu thuẫn. Có thể trả `422 Unprocessable Content` nếu API phân biệt lỗi schema sau parse. Không đưa stack trace, câu SQL hoặc thông tin schema nội bộ vào response.

Thông báo lỗi nên chỉ ra field và quy tắc cần sửa, ví dụ `pageSize must be between 1 and 100`. Không phản chiếu nguyên giá trị nhạy cảm hoặc chuỗi quá dài vào error message/log.

## 13. Sinh pagination link an toàn

Khi trả `next`, `previous` hoặc URL trang kế tiếp, dùng API URL cấu trúc thay vì nối chuỗi:

~~~js
const APP_ORIGIN = 'https://app.example.com';

function buildPageUrl(requestPath, page, pageSize) {
  const url = new URL(requestPath, APP_ORIGIN);
  url.searchParams.set('page', String(page));
  url.searchParams.set('pageSize', String(pageSize));
  return url.pathname + url.search;
}
~~~

Trong server thực tế, dùng base origin từ cấu hình tin cậy nếu cần URL tuyệt đối; không lấy host tùy ý từ header request. Giữ các filter đã được validate khi tạo link và không đưa token hoặc dữ liệu nhạy cảm vào query string.

Với cursor pagination, trả cursor opaque do server tạo và không tiết lộ dữ liệu nội bộ trong token. Nếu token chứa thông tin cần bảo mật, dùng mã hóa có xác thực; nếu chỉ cần chống sửa đổi, dùng chữ ký/MAC và vẫn kiểm tra expiry, tenant, filter và sort.

## 14. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Dùng `parseInt` mà không kiểm tra toàn chuỗi | Chấp nhận chuỗi có hậu tố hoặc định dạng không dự kiến | Parse decimal integer nghiêm ngặt và kiểm tra safe integer |
| Không giới hạn pageSize | Query/response quá lớn, cạn tài nguyên | Default và maximum rõ ràng |
| Cho offset tùy ý rất lớn | Query chậm và gây tải database | Giới hạn offset hoặc dùng cursor/keyset |
| Nối sort field vào SQL | SQL injection hoặc truy cập cột không được phép | Map enum sang identifier cố định |
| Bind `ORDER BY ?` rồi nghĩ đã chọn được cột | Placeholder thường chỉ đại diện value | Allowlist identifier, bind các value còn lại |
| Chuyển filter object thẳng vào ORM | Client có thể điều khiển operator hoặc field nội bộ | Schema tường minh và query builder cố định |
| Bỏ qua query key lặp | Proxy và ứng dụng có thể chọn giá trị khác nhau | Từ chối duplicate scalar; giới hạn repeated list |
| Dùng tenantId từ query | Người dùng có thể yêu cầu dữ liệu tenant khác | Lấy tenant scope từ principal đã xác thực |
| Dùng cursor không ký hoặc không ràng buộc filter | Client sửa cursor hoặc tái sử dụng ở query khác | Token opaque có integrity, expiry và scope |
| Cho filter LIKE tự do | Wildcard rộng gây query tốn kém hoặc sai semantics | Giới hạn length, escape wildcard khi cần và index phù hợp |
| Trả mọi field sau khi query | Lộ dữ liệu nội bộ/nhạy cảm | Chọn projection/DTO theo quyền |

## 15. Kiểm thử pagination, sort và filter

Kiểm thử nên bao gồm cả giá trị hợp lệ, ranh giới và input mơ hồ:

- Thiếu tham số, giá trị mặc định và tham số rỗng.
- `page=0`, số âm, số thập phân, exponent, số rất lớn và ký tự thừa.
- `pageSize=1`, giá trị tối đa, lớn hơn tối đa và dạng trùng key.
- Offset vượt giới hạn, overflow và cursor hết hạn/sai chữ ký.
- Sort field không biết, direction viết hoa/thường theo policy, field trùng và sort key không ổn định.
- Filter enum sai, ngày không hợp lệ, `from > to`, số ngoài miền và chuỗi vượt byte/character limit.
- Repeated tag hợp lệ, quá nhiều tag, duplicate và phần tử sai format.
- Query key không biết, object/array ngoài hợp đồng và parameter parser mismatch.
- SQL injection string trong filter/search; xác nhận value được bind và identifier vẫn chỉ đến allowlist.
- Tenant/user khác nhau; xác nhận client không thể đổi scope bằng query.
- Dataset lớn, filter hiếm, sort không có index và nhiều request đồng thời.
- Pagination link giữ đúng filter đã kiểm tra và không phản chiếu host không tin cậy.

Trong review, kiểm tra cả query được tạo và execution API: phần SQL syntax phải là hằng số hoặc fragment từ allowlist; mọi value phải được bind. Kiểm tra response DTO để chắc chắn API không trả field vượt quyền. Theo dõi query duration, số hàng đọc và tỷ lệ lỗi validation để phát hiện lạm dụng.

## 16. Checklist triển khai

- [ ] Định nghĩa schema query theo endpoint: pagination, sort, filter, defaults và unknown-key policy.
- [ ] Phát hiện duplicate scalar parameter; chỉ cho repeated key ở list field được khai báo.
- [ ] Parse số nguyên nghiêm ngặt, kiểm tra safe integer và giới hạn page/pageSize.
- [ ] Kiểm tra offset overflow và đặt max offset; cân nhắc cursor/keyset cho dataset lớn.
- [ ] Allowlist sort field và direction; thêm tie-breaker để thứ tự ổn định.
- [ ] Validate từng filter theo kiểu, enum, độ dài, byte limit, số phần tử và cross-field rule.
- [ ] Không chuyển query object tùy ý vào ORM hoặc database driver.
- [ ] Bind mọi filter value; chỉ ghép identifier/SQL fragment từ allowlist cố định.
- [ ] Lấy tenant/owner scope từ principal và policy server-side, không từ query.
- [ ] Giới hạn join, expand, thời gian query, response size, concurrency và rate.
- [ ] Ký/xác thực cursor, ràng buộc với filter/sort/tenant và đặt expiry.
- [ ] Dùng URL API để tạo pagination link; không lấy absolute base từ Host header không tin cậy.
- [ ] Trả lỗi 400/422 rõ ràng, không tiết lộ SQL, stack trace hoặc dữ liệu nhạy cảm.
- [ ] Kiểm thử boundary, duplicate keys, parser mismatch, injection, tenant isolation và query cost.

Pagination, sort và filter là các khả năng hữu ích nhưng cũng là cách client điều khiển phạm vi và chi phí truy vấn. Hãy định nghĩa schema rõ ràng, parse nghiêm ngặt, giới hạn page size/offset, allowlist sort identifier và bind mọi filter value. Phạm vi tenant và quyền truy cập phải do server quyết định. Khi các kiểm soát này được thực thi nhất quán, API tránh được SQL injection, truy vấn quá tải, kết quả không ổn định và rò rỉ dữ liệu.
