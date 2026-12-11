# Phân biệt lỗi giao diện với lỗi mạng hoặc API phía sau

Khi người dùng thấy màn hình trắng, nút bấm không phản hồi, dữ liệu không tải được hoặc thông báo lỗi xuất hiện, nguyên nhân có thể nằm ở nhiều lớp khác nhau. JavaScript phía trình duyệt có thể gặp exception; request có thể không rời khỏi máy; mạng có thể bị gián đoạn; API có thể trả HTTP error; hoặc API trả thành công nhưng dữ liệu không đúng cấu trúc mà giao diện mong đợi.

Trong vận hành kiểm thử, cần xác định **lớp đầu tiên có bằng chứng cho thấy hành vi sai**. Không nên kết luận “lỗi frontend” chỉ vì lỗi xuất hiện trên màn hình, cũng không nên kết luận “lỗi backend” chỉ vì request thất bại. Giao diện là nơi người dùng quan sát triệu chứng; Network, Console, request/response, trace và log giúp xác định nguyên nhân.

Bài này trình bày cách phân loại lỗi UI, lỗi trình duyệt, lỗi mạng và lỗi API; cách đọc Network và Console; cách đối chiếu HTTP status với nội dung response; cách thu thập bằng chứng; và cách tái hiện, kiểm thử, báo cáo lỗi theo đúng lớp chịu trách nhiệm.

## 1. Phân biệt triệu chứng và nguyên nhân

Triệu chứng là điều người dùng nhìn thấy hoặc thao tác không được. Nguyên nhân là điều kiện kỹ thuật tạo ra triệu chứng đó.

Ví dụ, người dùng bấm “Lưu” nhưng màn hình không cập nhật. Có thể xảy ra các trường hợp:

- Event handler không được gọi vì nút bị disabled hoặc overlay che.
- JavaScript throw exception trước khi gửi request.
- Request bị chặn bởi browser policy hoặc không có kết nối.
- API trả 401 do token hết hạn.
- API trả 500 vì lỗi xử lý dữ liệu.
- API trả 200 nhưng body không đúng schema, khiến UI render lỗi.
- API lưu thành công nhưng frontend không cập nhật cache hoặc state.
- Request thành công nhưng response đến muộn và bị một request mới ghi đè.
- Service worker hoặc cache trả dữ liệu cũ.

Một báo cáo tốt cần mô tả triệu chứng trước, sau đó chỉ ra bằng chứng về lớp lỗi. Nếu chưa đủ dữ liệu, dùng trạng thái “chưa xác định” thay vì gán nguyên nhân theo cảm tính.

## 2. Các lớp trong một luồng UI request

Một thao tác từ người dùng đến dữ liệu hiển thị thường đi qua nhiều lớp:

~~~text
User action
    |
    v
UI component / event handler
    |
    v
Frontend state and validation
    |
    v
HTTP client / browser Fetch or XHR
    |
    v
Browser network stack
    |
    v
DNS / TLS / proxy / CDN / gateway
    |
    v
API gateway / authentication
    |
    v
Backend service
    |
    v
Database / downstream dependency
    |
    v
HTTP response
    |
    v
Frontend parsing / state update
    |
    v
UI render
~~~

Lỗi ở bất kỳ điểm nào cũng có thể tạo cùng một triệu chứng. Cần xác định thao tác cuối cùng đã hoàn thành ở lớp nào:

- Người dùng thao tác có kích hoạt handler không?
- Frontend có tạo request không?
- Browser có gửi request không?
- Có nhận được HTTP response không?
- Response có đúng nội dung và schema không?
- Frontend có parse response, cập nhật state và render đúng không?

Các câu hỏi này tạo thành đường chẩn đoán từ UI xuống API và quay trở lại UI.

## 3. Phân loại lỗi theo bằng chứng

| Nhóm lỗi | Dấu hiệu thường gặp | Bằng chứng cần tìm |
|---|---|---|
| UI/component | Bấm không có phản hồi, layout sai, dữ liệu không render | DOM, event handler, component state, screenshot |
| JavaScript/runtime | Console có exception, chunk không tải, promise rejection | Stack trace, source map, console log |
| Browser/client policy | CORS, mixed content, CSP, blocked request | Console message, request blocked reason, response headers |
| Network/transport | DNS, TLS, connection reset, offline, timeout | Network error, timing, proxy/DNS/TLS diagnostics |
| Gateway/auth | 401, 403, 429, gateway timeout | HTTP status, response body, gateway/request ID |
| API/backend | 4xx/5xx theo contract, validation hoặc xử lý thất bại | Request/response, server log, trace |
| Data/contract | HTTP thành công nhưng body sai, field thiếu hoặc kiểu không đúng | Response payload, schema, frontend parse error |
| State/concurrency | Response cũ ghi đè response mới, dữ liệu stale | Request sequence, timestamps, state transition |
| Cache/service worker | Dữ liệu cũ, asset version không đồng nhất | Cache headers, service worker, asset/build version |

Một dấu hiệu chỉ là manh mối, không phải kết luận cuối. Ví dụ 401 có thể là API trả đúng khi session hết hạn; UI vẫn có thể có lỗi nếu không chuyển người dùng về luồng đăng nhập hoặc hiển thị thông báo phù hợp.

## 4. Quy trình chẩn đoán từ trên xuống dưới

Khi tái hiện lỗi, thực hiện theo thứ tự:

1. Ghi lại thao tác chính xác, trang, user role, thời điểm và môi trường.
2. Mở DevTools trước khi thao tác; bật giữ log Network nếu điều hướng có thể xóa request.
3. Quan sát Console để tìm exception hoặc browser policy error.
4. Kiểm tra Network: request có xuất hiện không, trạng thái gì, thời gian nào và response ra sao.
5. Nếu không có HTTP response, kiểm tra browser blocked reason, DNS, TLS, proxy, offline và timeout.
6. Nếu có HTTP response, đọc status, headers, body và request/correlation ID.
7. Đối chiếu API response với contract và dữ liệu frontend mong đợi.
8. Kiểm tra frontend có parse response, cập nhật state và render đúng không.
9. Đối chiếu backend log hoặc distributed trace bằng request ID.
10. Ghi lại kết luận, mức độ chắc chắn và bằng chứng còn thiếu.

Không thay đổi nhiều điều kiện cùng lúc khi tái hiện. Nếu vừa đổi browser, account, mạng và dữ liệu thì khó xác định yếu tố nào làm lỗi biến mất.

## 5. Dùng Network panel để biết request có thực sự được gửi

Network panel cho biết browser đã ghi nhận request nào và kết quả quan sát được ở phía client.

Các cột thường hữu ích:

- **Name:** URL hoặc tên resource.
- **Method:** GET, POST, PUT, PATCH, DELETE hoặc method khác.
- **Status:** HTTP status hoặc trạng thái lỗi do browser hiển thị.
- **Type:** fetch, xhr, document, script, stylesheet, image.
- **Initiator:** script, component hoặc resource khởi tạo request.
- **Size:** dữ liệu truyền hoặc nội dung lấy từ cache.
- **Time/Waterfall:** thời gian và các giai đoạn của request.

Khi điều tra, chọn request cụ thể và xem:

- Request URL và method.
- Query string và path parameters.
- Request headers.
- Request payload.
- Response headers.
- Response body hoặc preview.
- Timing.
- Initiator stack.
- Cookies và authentication metadata ở mức được phép.
- Redirect chain và blocked reason nếu có.

Nếu không có request tương ứng, lỗi có thể xảy ra trước HTTP client: event handler, validation, state guard hoặc JavaScript exception. Tuy nhiên, cần xác nhận đã bật đúng filter và không vô tình lọc mất request.

## 6. Phân biệt HTTP error với network error

HTTP error là trường hợp browser nhận được response có status code thể hiện request không thành công theo hợp đồng hoặc theo semantics HTTP, ví dụ 400, 401, 403, 404, 429 hoặc 500.

Network error là trường hợp client không nhận được HTTP response có thể sử dụng. Ví dụ:

- DNS không phân giải được hostname.
- Không thiết lập được TCP/TLS connection.
- Kết nối bị reset.
- Request bị browser chặn.
- CORS khiến JavaScript không được phép đọc response.
- Client timeout hoặc người dùng offline.

Với Fetch API, HTTP 404 hoặc 500 không tự động làm Promise reject. Promise thường resolve với một Response; code cần kiểm tra `response.ok` hoặc `response.status`. Ngược lại, lỗi mạng hoặc một số lỗi policy có thể làm Promise reject.

Ví dụ:

~~~javascript
async function loadProfile() {
  try {
    const response = await fetch("/api/profile");

    if (!response.ok) {
      throw new Error(
        "HTTP request failed: " + response.status
      );
    }

    const profile = await response.json();
    renderProfile(profile);
  } catch (error) {
    // Lỗi có thể là network/policy, HTTP error đã được throw,
    // hoặc lỗi parse/render phát sinh trong luồng này.
    showError(error.message);
  }
}
~~~

Đoạn code minh họa cho thấy một catch block có thể nhận nhiều loại lỗi. Không nên gán mọi exception trong catch là “mất mạng”. Hãy phân loại dựa trên loại exception, response có tồn tại hay không và log ở từng bước.

## 7. Đọc HTTP status đúng ngữ cảnh

| Status | Ý nghĩa phổ biến | Hướng kiểm tra |
|---|---|---|
| 200 | Request thành công theo contract | Body có đúng schema và dữ liệu mong đợi không? |
| 201 | Resource được tạo | UI có dùng đúng resource ID/location không? |
| 202 | Request được chấp nhận xử lý bất đồng bộ | Có theo dõi operation đến kết quả cuối không? |
| 204 | Thành công, không có response body | Frontend có cố parse JSON rỗng không? |
| 400 | Request không hợp lệ | Payload, validation và error mapping |
| 401 | Chưa xác thực hoặc credential không hợp lệ | Token, session, refresh flow |
| 403 | Không được phép | Role, permission, tenant policy |
| 404 | Resource hoặc route không tồn tại | URL, ID, routing và trạng thái resource |
| 409 | Conflict | Version, duplicate hoặc trạng thái nghiệp vụ |
| 422 | Nội dung hợp lệ về cú pháp nhưng không đáp ứng quy tắc | Validation nghiệp vụ |
| 429 | Rate limit | Quota, Retry-After, client backoff |
| 500 | Lỗi nội bộ server | Backend log và trace |
| 502 | Gateway nhận phản hồi không hợp lệ từ upstream | Gateway và upstream health |
| 503 | Service tạm thời không sẵn sàng | Capacity, maintenance, dependency |
| 504 | Gateway timeout khi chờ upstream | Latency, timeout chain, worker/dependency |

Không gán nguyên nhân chỉ từ status. Ví dụ 404 có thể do route sai ở frontend, ID không tồn tại hoặc quyền truy cập được cố ý che bằng 404. Cần đối chiếu response body, route contract và server log.

## 8. Nhận diện lỗi JavaScript trước khi gửi request

Nếu thao tác không tạo request, xem Console và initiator code.

Các nguyên nhân thường gặp:

- Event handler không được gắn hoặc không chạy.
- Component unmount trước khi callback hoàn tất.
- Giá trị null/undefined được truy cập như object.
- JSON parsing hoặc validation throw exception.
- Promise rejection không được xử lý.
- Import chunk hoặc script không tải được.
- Runtime error trong state update hoặc render.
- Browser extension hoặc injected script can thiệp.
- CSP chặn script hoặc connect/resource theo policy.

Ví dụ, code sau có thể lỗi trước khi gọi API:

~~~javascript
function submitOrder(formState) {
  const customerId = formState.customer.id;
  return fetch("/api/orders", {
    method: "POST",
    body: JSON.stringify({ customerId })
  });
}
~~~

Nếu `formState.customer` là null, exception xảy ra trước fetch. Network panel sẽ không có request tạo đơn hàng. Stack trace và state tại thời điểm lỗi là bằng chứng quan trọng.

Khi source được minify, cần source map phù hợp với đúng build. Source map từ version khác có thể trỏ đến dòng code không chính xác.

## 9. Lỗi UI sau khi API trả thành công

Một request có thể trả 2xx nhưng giao diện vẫn lỗi. Các nguyên nhân thường gặp:

- Response body không đúng schema mà frontend mong đợi.
- Field bắt buộc bị thiếu hoặc đổi kiểu.
- API trả 204 nhưng frontend gọi `response.json()`.
- Backend trả giá trị null nhưng UI giả định luôn có object.
- Dữ liệu lớn hoặc lồng sâu làm component xử lý lỗi.
- Date, timezone, currency hoặc enum được diễn giải sai.
- Frontend cập nhật state sai thứ tự.
- Component render exception sau khi nhận dữ liệu.
- UI không invalidation hoặc refresh cache sau mutation.

Ví dụ response 204:

~~~javascript
const response = await fetch("/api/preferences", {
  method: "DELETE"
});

if (!response.ok) {
  throw new Error("Delete failed");
}

// Với 204, không gọi response.json().
return;
~~~

Nếu API contract cho phép response body rỗng, frontend phải xử lý đúng. Không nên yêu cầu backend trả JSON giả chỉ để che lỗi parse của client nếu contract đã quy định 204.

## 10. Kiểm tra request payload và response schema

Khi request được gửi và API trả response, so sánh payload thực tế với contract:

- Field name và casing.
- Required/optional/nullability.
- Kiểu dữ liệu: string, number, boolean, array, object.
- Enum và giá trị chưa biết.
- Date/time format và timezone.
- Decimal precision, đơn vị và currency.
- Pagination, sorting và filtering.
- Error response schema.
- Version header hoặc API version trong URL.

Ví dụ, frontend mong `totalCount` là number nhưng API trả string:

~~~json
{
  "totalCount": "25",
  "items": []
}
~~~

JavaScript có thể ép kiểu ngầm ở một số biểu thức, nhưng so sánh nghiêm ngặt hoặc format có thể sai. Nếu API contract quy định number, response này là contract mismatch dù HTTP status là 200.

Giữ lại payload đã masking và schema version. Không đưa token, cookie hoặc dữ liệu cá nhân vào screenshot, HAR hay bug report.

## 11. CORS, CSP và mixed content

Một request có thể không được JavaScript đọc dù server đã nhận request hoặc đã trả response.

**CORS** là cơ chế browser kiểm soát việc một origin có được phép đọc tài nguyên từ origin khác. Các dấu hiệu thường gặp:

- Console báo thiếu hoặc sai `Access-Control-Allow-Origin`.
- Preflight OPTIONS thất bại.
- Credentials được gửi nhưng wildcard origin không hợp lệ.
- Allowed headers hoặc methods không bao gồm request thực tế.

**CSP** có thể chặn script, connect, frame hoặc resource theo policy. Console thường nêu directive bị vi phạm.

**Mixed content** xảy ra khi trang HTTPS cố tải một số tài nguyên HTTP không an toàn. Browser có thể chặn request hoặc nâng cấp một số loại request theo policy.

Không sửa CORS bằng cách tắt bảo vệ browser hoặc mở wildcard tùy tiện. Kiểm tra origin, credentials, method, allowed headers và policy đúng môi trường. CORS thường là cấu hình server/gateway, nhưng lỗi hiển thị và cách xử lý có thể nằm ở frontend.

## 12. DNS, TLS, proxy và kết nối mạng

Khi không có HTTP response, xem xét các lớp vận chuyển:

- DNS resolve đúng hostname và IP chưa?
- Có thể thiết lập TCP connection không?
- TLS certificate còn hạn, đúng hostname và chain tin cậy không?
- Proxy/VPN/firewall có chặn hoặc thay đổi kết nối không?
- Có lỗi certificate pinning hoặc client certificate không?
- Browser đang online hay chuyển mạng?
- Request có timeout ở browser, proxy, gateway hay upstream?

Network panel có thể hiển thị `ERR_NAME_NOT_RESOLVED`, `ERR_CONNECTION_RESET`, `ERR_CERT_AUTHORITY_INVALID`, `ERR_TIMED_OUT` hoặc thông báo tương tự. Đây là mã lỗi của browser/network stack, không phải HTTP status từ API.

Ghi lại browser version, hệ điều hành, network context và thời điểm. Nếu có thể, kiểm tra cùng endpoint từ một môi trường được phép khác để phân biệt lỗi cục bộ với lỗi diện rộng. Không gửi credential hoặc dữ liệu nhạy cảm qua công cụ kiểm tra không được phê duyệt.

## 13. Timeout ở các lớp khác nhau

Một request có thể có nhiều timeout:

- Frontend abort timeout.
- Browser/network timeout.
- Reverse proxy hoặc API gateway timeout.
- Backend server timeout.
- Database query timeout.
- Downstream HTTP client timeout.

Timeout ở gateway không chứng minh backend đã dừng xử lý. Backend có thể vẫn tiếp tục và commit dữ liệu sau khi gateway đã trả 504. Với thao tác tạo hoặc cập nhật, client retry mù có thể tạo duplicate.

Cần ghi timeout value ở từng lớp, request ID và trạng thái nghiệp vụ sau timeout. Với mutation, dùng idempotency key hoặc cơ chế tra cứu kết quả để xác định request đầu đã được xử lý chưa.

## 14. Authentication, session và permission

Lỗi giao diện có thể bắt nguồn từ session hoặc quyền:

- Token hết hạn.
- Refresh token thất bại.
- Cookie không được gửi do SameSite, Secure hoặc domain/path.
- CSRF token thiếu hoặc không hợp lệ.
- Role/permission thay đổi.
- Tenant hoặc organization context sai.
- Backend trả 401/403 nhưng UI không điều hướng hoặc không hiển thị trạng thái phù hợp.

Cần kiểm tra status, response error code và auth flow. Không copy token/cookie vào ticket. Dùng account test có role đã xác định và ghi role/tenant ID theo chính sách dữ liệu.

Nếu cùng request hoạt động với admin nhưng thất bại với user thường, kiểm tra permission và policy trước khi kết luận API không ổn định.

## 15. Cache, CDN và service worker

UI có thể hiển thị code hoặc dữ liệu cũ dù backend đã được cập nhật.

Các nguồn cache:

- Browser HTTP cache.
- CDN/reverse proxy cache.
- Application cache hoặc query cache.
- Service worker Cache Storage.
- Local storage/session storage chứa state cũ.
- Static asset cache với bundle version không đồng bộ.

Dấu hiệu gồm response có `Age`, `ETag`, `Cache-Control`, `304 Not Modified`, nội dung từ memory/disk cache hoặc resource được phục vụ bởi service worker.

Kiểm tra asset build ID và API version. Thử so sánh với cache disabled hoặc profile sạch theo quy trình kiểm thử được phép. Nếu lỗi biến mất khi bỏ cache, vẫn cần xác định cache policy hoặc versioning sai ở đâu; không chỉ ghi “xóa cache là hết”.

## 16. Race condition và response đến sai thứ tự

Một UI có thể gửi nhiều request gần nhau. Response cũ đến sau response mới và ghi đè state mới.

Ví dụ:

1. Người dùng tìm kiếm từ khóa A.
2. Request A chậm.
3. Người dùng đổi sang từ khóa B.
4. Request B trả nhanh và render kết quả B.
5. Request A trả muộn và ghi đè kết quả A.

Network panel cho thấy cả hai request đều 200, nhưng UI hiển thị kết quả không đúng với input hiện tại.

Cách xử lý có thể gồm:

- Abort request cũ khi input thay đổi.
- Gắn sequence/version vào request và chỉ áp dụng response mới nhất.
- Dùng query key có tham số đầy đủ.
- Không cập nhật state sau khi component unmount.
- Dùng optimistic update có rollback khi mutation thất bại.

Test cần kiểm soát thứ tự response, không chỉ giả lập tất cả response cùng tốc độ.

## 17. Phân biệt lỗi giao diện với lỗi API bằng ma trận bằng chứng

| Quan sát | Khả năng cần kiểm tra trước | Bằng chứng tiếp theo |
|---|---|---|
| Bấm nút nhưng không có request | Event handler, validation, disabled state | Console, DOM, component state |
| Request không có HTTP status | Browser policy hoặc network/transport | Blocked reason, DNS/TLS, proxy |
| Có HTTP 4xx | Request, auth, permission hoặc business validation | Response body, API contract |
| Có HTTP 5xx | Gateway/backend/downstream | Request ID, server trace |
| Có HTTP 2xx nhưng UI lỗi | Schema, parsing, state update hoặc render | Response body, Console, component stack |
| API trả đúng nhưng dữ liệu cũ | Cache, replica lag hoặc state race | Cache headers, version, request sequence |
| Chỉ một role gặp lỗi | Permission, tenant hoặc session | Claims/role, response code |
| Chỉ một browser gặp lỗi | Browser compatibility, extension hoặc policy | Browser version, Console, clean profile |
| Chỉ môi trường CI gặp lỗi | Config, secrets, network route, test data | Environment fingerprint, CI logs |

Ma trận giúp chọn bước điều tra tiếp theo; không thay thế phân tích cụ thể. Một lỗi có thể liên quan nhiều lớp, ví dụ API trả 401 đúng nhưng UI không xử lý refresh token.

## 18. Đối chiếu frontend và backend bằng correlation ID

Khi request đến gateway hoặc backend, cần một định danh để nối log hai phía.

Thông tin nên thu thập:

- UI action hoặc test case ID.
- Browser session/test run ID.
- Request ID.
- Correlation ID hoặc trace ID.
- API route và method.
- Timestamp có timezone.
- HTTP status.
- Frontend build/version.
- Backend deployment/version.
- Environment và tenant/role đã masking.
- Error code và downstream reference.

Nếu gateway sinh request ID, response có thể trả ID trong header như `X-Request-ID` hoặc `traceparent` theo chuẩn tracing đang dùng. Frontend nên đưa ID đó vào bug report.

Không tạo correlation ID mới ở mỗi log layer nếu muốn truy vết xuyên suốt. Nếu có nhiều span hoặc child request, giữ trace context và span relationship đúng cách.

## 19. Thu thập bằng chứng trong DevTools

Một bộ evidence hữu ích có thể gồm:

- Screenshot hoặc video cho triệu chứng UI.
- Console error và stack trace.
- Network request/response đã loại bỏ dữ liệu nhạy cảm.
- HAR file nếu chính sách cho phép.
- Request ID/correlation ID.
- Timestamp và timezone.
- Browser/version/OS.
- URL, environment, account role.
- Frontend build và API version.
- Steps to reproduce và kết quả thực tế/mong đợi.

HAR có thể chứa cookie, authorization header, query string hoặc payload nhạy cảm. Phải scrub trước khi chia sẻ và chỉ lưu ở nơi được phép. Screenshot cũng có thể lộ tên, email, account hoặc dữ liệu khách hàng.

Không yêu cầu người dùng gửi token hoặc mật khẩu. Dùng tài khoản test và dữ liệu tổng hợp.

## 20. Reproduce lỗi có kiểm soát

Một quy trình tái hiện ổn định:

1. Chọn environment và build cụ thể.
2. Ghi browser, OS, viewport, locale và timezone.
3. Chuẩn bị account/role và dữ liệu ban đầu.
4. Mở DevTools, bật Preserve log và xóa filter.
5. Thực hiện đúng chuỗi thao tác.
6. Lưu Console và Network evidence.
7. Lặp lại với cùng dữ liệu để xác định tần suất.
8. Thử một biến đối chứng duy nhất, ví dụ browser khác hoặc role khác.
9. Ghi rõ lỗi có tái hiện hay không và các điều kiện làm thay đổi kết quả.

Nếu lỗi chỉ xảy ra thỉnh thoảng, ghi tần suất, thời gian chờ, số request và concurrency. Không thay đổi nhiều yếu tố cùng lúc vì sẽ làm mất khả năng so sánh.

## 21. Kiểm thử frontend bằng unit và component test

Unit/component test giúp xác minh logic UI trong môi trường cô lập:

- Event handler được gọi khi người dùng thao tác.
- Loading, success, empty và error state được render đúng.
- HTTP 4xx/5xx được ánh xạ sang thông báo phù hợp.
- Response schema thiếu field được xử lý an toàn.
- Form validation ngăn request không hợp lệ.
- Component không render dữ liệu stale.
- Accessibility state và focus được duy trì khi lỗi.

Có thể mock API ở tầng frontend để kiểm tra từng state, nhưng test đó chỉ chứng minh UI xử lý response đã định nghĩa. Cần integration hoặc browser test để xác minh request thực tế và contract.

## 22. Kiểm thử request/response bằng browser automation

Browser automation như Playwright có thể theo dõi request và response, xác minh giao diện sau khi API phản hồi.

Ví dụ:

~~~javascript
const responsePromise = page.waitForResponse(response =>
  response.url().includes("/api/profile") &&
  response.request().method() === "GET"
);

await page.getByRole("button", { name: "Load profile" }).click();

const response = await responsePromise;
expect(response.status()).toBe(200);

await expect(page.getByTestId("profile-name"))
  .toHaveText("Test User");
~~~

Test này đối chiếu HTTP response với UI output. Nếu response 200 nhưng assertion UI fail, cần xem payload, Console và frontend rendering.

Đối với lỗi API:

~~~javascript
await page.route("**/api/profile", route =>
  route.fulfill({
    status: 500,
    contentType: "application/json",
    body: JSON.stringify({ code: "INTERNAL_ERROR" })
  })
);

await page.getByRole("button", { name: "Load profile" }).click();

await expect(page.getByRole("alert"))
  .toContainText("Unable to load profile");
~~~

Đây là test với response giả lập. Nó xác minh UI error handling, không chứng minh backend thật có trả đúng error contract.

## 23. Kiểm thử lỗi mạng và tình huống trình duyệt

Browser automation có thể mô phỏng một số điều kiện:

- Request bị abort.
- API trả 4xx/5xx.
- Response chậm.
- Request bị route thất bại.
- Offline hoặc giới hạn băng thông trong môi trường phù hợp.
- Response đến không đúng thứ tự.

Ví dụ Playwright abort request:

~~~javascript
await page.route("**/api/orders", route => route.abort());

await page.getByRole("button", { name: "Load orders" }).click();

await expect(page.getByRole("alert"))
  .toContainText("Network error");
~~~

Tên thông báo là ví dụ; cần khớp nội dung sản phẩm. Test này mô phỏng request thất bại ở browser automation layer. Nó không xác định DNS, TLS hoặc firewall production có hoạt động thế nào.

Với CORS, DNS hoặc TLS, cần test ở môi trường browser/network thực tế có cấu hình tương ứng; route interception không tái tạo đầy đủ mọi hành vi của browser network stack.

## 24. Kiểm thử tích hợp và end-to-end

Integration/E2E test cần kiểm tra chuỗi thực tế hơn:

- UI gửi request đúng endpoint.
- Authentication và permission hoạt động.
- API response khớp schema.
- Backend lưu hoặc trả dữ liệu đúng.
- UI cập nhật state và render kết quả.
- Error response được hiển thị phù hợp.
- Retry hoặc refresh không tạo side effect trùng.
- Navigation và route state không làm mất kết quả.

Không nên dùng E2E cho mọi tổ hợp dữ liệu vì test sẽ chậm và dễ flaky. Chọn các luồng quan trọng và các ranh giới rủi ro; phần lớn logic hiển thị có thể được kiểm tra ở component test.

Khi E2E fail, lưu trace, screenshot, video, console và network artifact theo chính sách. Không chỉ ghi một dòng “page failed”.

## 25. Kiểm tra UI khi API thành công nhưng dữ liệu sai

Một số lỗi không thể phát hiện bằng status code:

- API trả danh sách rỗng do filter sai.
- API trả đúng schema nhưng sai tenant.
- Pagination cursor bị lặp hoặc bỏ trang.
- Sort order không đúng.
- Timezone làm ngày hiển thị lệch.
- Decimal được làm tròn sai.
- Enum mới không có mapping UI.
- Cache mutation không invalidation.
- Backend trả dữ liệu cũ do replica lag.

Test nên xác minh cả response data và hành vi hiển thị. Với dữ liệu phân trang, kiểm tra tổng số, cursor, thứ tự và item boundary. Với tiền tệ/ngày giờ, dùng giá trị biên và timezone đã xác định.

Không ghi dữ liệu response là “đúng” chỉ vì schema hợp lệ; cần đối chiếu rule nghiệp vụ và dữ liệu nguồn khi có quyền.

## 26. Phân loại mức độ ảnh hưởng và defect ownership

Defect report nên phân biệt:

- **Frontend defect:** event, state, rendering, parsing hoặc error handling.
- **Browser/client configuration:** CORS, CSP, mixed content, cookie policy.
- **Network/infra defect:** DNS, TLS, proxy, CDN, routing hoặc connection.
- **Gateway defect:** authentication, rate limit, routing hoặc timeout ở gateway.
- **Backend defect:** validation, business logic, persistence hoặc exception.
- **Contract defect:** frontend và API không thống nhất schema/semantics.
- **Data defect:** dữ liệu nguồn hoặc fixture sai.
- **Cross-layer defect:** nhiều lớp cùng góp phần gây triệu chứng.

Không gán owner chỉ dựa trên nơi người dùng nhìn thấy lỗi. Có thể ghi primary suspected layer và supporting evidence, sau đó cập nhật owner khi có trace hoặc reproduction rõ hơn.

## 27. Mẫu báo cáo lỗi UI/API

~~~yaml
defect:
  title: Profile screen shows error after load
  environment: staging
  frontend_build: web-2026.12.11.3
  api_version: v2
  browser: Chromium 131
  os: Windows

  reproduction:
    - Sign in with test viewer role
    - Open profile page
    - Select Load profile

  observed:
    ui: Error alert is displayed
    request:
      method: GET
      path: /api/profile
      status: 200
      request_id: req-7a21
    response:
      schema_check: failed
      field: displayName
      expected: string
      actual: null

  expected:
    ui: Profile name is displayed or a defined empty state is shown

  evidence:
    - screenshot-reference
    - console-log-reference
    - sanitized-network-capture

  suspected_layer: frontend-contract-handling
  confidence: medium
~~~

Đây là ví dụ minh họa. Không đưa cookie, token, mật khẩu, thông tin cá nhân hoặc payload nhạy cảm vào bug report. `confidence` giúp phân biệt giả thuyết ban đầu với nguyên nhân đã được xác nhận.

## 28. Checklist chẩn đoán lỗi giao diện, mạng và API

~~~markdown
# UI, network and API diagnosis checklist

## Reproduction
- [ ] Ghi URL, environment, build và thời điểm
- [ ] Ghi browser, OS, viewport, locale và timezone
- [ ] Ghi account role/tenant bằng mã tham chiếu an toàn
- [ ] Steps to reproduce có thể lặp lại
- [ ] Expected và actual behavior được mô tả

## Browser and UI
- [ ] Console được kiểm tra
- [ ] Event handler và component state được kiểm tra
- [ ] Loading, empty, success và error state được xem xét
- [ ] Stack trace/source map khớp build
- [ ] Cache/service worker được kiểm tra khi phù hợp

## Network and API
- [ ] Request có xuất hiện trong Network panel
- [ ] Method, URL, headers và payload đúng
- [ ] Phân biệt HTTP response với network error
- [ ] Status, response body và schema được đối chiếu
- [ ] CORS/CSP/TLS/DNS/proxy được xem xét khi phù hợp
- [ ] Request ID/correlation ID được lưu
- [ ] Backend trace/log được đối chiếu nếu có quyền

## Result and evidence
- [ ] UI render có khớp response và business rule
- [ ] Request race, retry và stale response được xem xét
- [ ] Screenshot, Console và sanitized Network evidence được lưu
- [ ] Không có secret hoặc dữ liệu nhạy cảm trong artifact
- [ ] Root cause và confidence được ghi rõ
~~~

Checklist cần điều chỉnh theo kiến trúc SPA/SSR, API gateway, authentication và browser support của sản phẩm.

## 29. Duy trì chất lượng kiểm thử UI trong CI/CD

Pipeline nên chia kiểm thử theo lớp:

- Lint, type check và build để phát hiện lỗi source sớm.
- Unit/component test để xác minh logic state và rendering.
- API contract test để phát hiện schema hoặc status mismatch.
- Integration test để kiểm tra auth, gateway và backend behavior.
- E2E smoke test để xác minh luồng quan trọng từ thao tác đến kết quả hiển thị.
- Failure-path test để xác minh 401, 403, 429, 5xx, timeout và network interruption.
- Visual regression test cho thay đổi layout có kiểm soát.

Mỗi test nên ghi build ID, browser version, environment, request ID và test case ID. Khi E2E fail, lưu trace và network evidence. Khi backend test fail, liên kết log qua correlation ID. Khi lỗi chỉ xuất hiện trên một browser, lưu browser/OS version và xác minh lại trên ma trận hỗ trợ.

Không dùng retry tự động để che flaky test. Ghi attempt history, phân biệt lỗi môi trường và lỗi sản phẩm, đồng thời theo dõi tỷ lệ failure theo browser, route và API endpoint.

## 30. Nguyên tắc kết luận

Lỗi xuất hiện trên giao diện không đồng nghĩa nguyên nhân nằm ở frontend. Cần theo dõi luồng từ thao tác người dùng, event handler, browser request, network, gateway, API, response parsing đến state update và rendering. Nếu không có request, kiểm tra trước HTTP client. Nếu có response, đọc status và body. Nếu response thành công nhưng UI lỗi, kiểm tra schema, parsing, state, cache và component render. Nếu không có HTTP response, xem browser policy và các lớp DNS/TLS/proxy/connection.

Một kết luận có thể chỉ ra lỗi UI, network, API hoặc nhiều lớp cùng tham gia. Báo cáo cần gắn với request ID, build, browser, môi trường, timestamp và evidence đã masking. Khi nguyên nhân chưa được xác nhận, ghi rõ giả thuyết và dữ liệu còn thiếu.

Chuỗi truy vết nên duy trì từ **user action → frontend handler → browser request → network/gateway → API response → frontend parsing/state → UI render → evidence/trace**. Cách tiếp cận này giúp phân loại lỗi chính xác, chuyển đúng nhóm xử lý và bảo đảm test xác minh cả phản hồi kỹ thuật lẫn trải nghiệm mà người dùng thực sự nhận được.

