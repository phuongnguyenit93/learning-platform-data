# Ma trận nền tảng, phiên bản và cấu hình cho khả năng tương thích

Trong **VALIDATION_TESTING_TEST_DESIGN**, một chức năng có thể hoạt động đúng trên máy phát triển nhưng thất bại khi chạy trên hệ điều hành, trình duyệt, runtime, database hoặc cấu hình khác. Khả năng tương thích (compatibility) cần được kiểm tra có chủ đích để xác nhận sản phẩm đáp ứng đúng hợp đồng trên những môi trường mà tổ chức cam kết hỗ trợ.

Ma trận tương thích mô tả các chiều môi trường, những tổ hợp được hỗ trợ, mức độ bao phủ và kết quả mong đợi. Ma trận tốt giúp nhóm chọn test có căn cứ, tránh bỏ sót tổ hợp rủi ro cao và kiểm soát số lượng môi trường phải chạy. Ma trận không phải danh sách mọi phiên bản có thể tồn tại; nó là mô hình phạm vi hỗ trợ và quyết định kiểm thử có thể truy vết.

Bài học này trình bày cách thiết kế ma trận nền tảng, phiên bản và cấu hình; xác định tổ hợp hợp lệ; dùng pairwise và lựa chọn theo rủi ro; kiểm tra upgrade, backward compatibility và cấu hình; tổ chức môi trường CI tái lập; cùng cách ghi expected result và báo cáo sai lệch.

## 1. Khả năng tương thích là gì?

Khả năng tương thích là mức độ một sản phẩm hoạt động đúng theo hợp đồng trên các môi trường và tổ hợp đã công bố. Một môi trường có thể khác môi trường khác ở hệ điều hành, kiến trúc CPU, runtime, browser engine, database engine, driver, protocol, cấu hình hoặc feature flag.

Ví dụ một ứng dụng web có thể cần tương thích với:
- Các trình duyệt và phiên bản được hỗ trợ.
- Hệ điều hành desktop hoặc mobile.
- Kích thước màn hình và input method.
- Runtime hoặc framework phía server.
- Database engine và phiên bản.
- Driver, client library và protocol.
- Cấu hình TLS, locale, timezone và encoding.
- Feature flag hoặc chế độ triển khai.

Không phải mọi khác biệt đều ảnh hưởng đến mọi chức năng. Ma trận giúp xác định chiều nào liên quan tới hành vi nào và test ở đâu có thể phát hiện sai lệch.

## 2. Phân biệt phạm vi hỗ trợ và phạm vi kiểm thử

Hai khái niệm cần được ghi riêng:

| Khái niệm | Câu hỏi |
|---|---|
| Supported environment | Sản phẩm cam kết hoạt động trên môi trường nào? |
| Tested environment | Nhóm đã chạy kiểm thử trên môi trường nào và ở mức nào? |
| Certified environment | Môi trường nào đã qua quy trình xác nhận chính thức nếu sản phẩm có yêu cầu chứng nhận? |
| Unsupported environment | Môi trường nào nằm ngoài cam kết và có thể bị chặn hoặc không được bảo đảm? |

Một môi trường được hỗ trợ nhưng chưa chạy test trong pipeline hiện tại là khoảng trống kiểm thử, không phải tự động trở thành môi trường không hỗ trợ. Ngược lại, một môi trường chạy được smoke test không có nghĩa sản phẩm cam kết hỗ trợ toàn bộ hành vi trên môi trường đó.

Tài liệu sản phẩm, release note và chính sách hỗ trợ phải nhất quán với ma trận. Không suy ra phạm vi hỗ trợ chỉ từ việc ứng dụng tình cờ chạy trên một máy.

## 3. Xác định chiều của ma trận

Một chiều (dimension) là một thuộc tính môi trường có thể thay đổi và có khả năng ảnh hưởng đến kết quả.

Các chiều thường gặp:

| Nhóm | Chiều ví dụ | Giá trị minh họa |
|---|---|---|
| Client platform | OS, architecture, device class | Windows, macOS, Linux; x64, ARM64; desktop, tablet, phone |
| Browser | Browser family, engine, version | Chromium-based, Firefox, WebKit; các major version được hỗ trợ |
| Server runtime | Language/runtime, framework | Runtime LTS, runtime hiện hành, framework version |
| Data layer | Database engine, version, driver | PostgreSQL, SQL Server; driver version |
| Protocol | HTTP, TLS, WebSocket | HTTP/1.1, HTTP/2, TLS policy |
| Configuration | Feature flags, limits, cache, auth mode | Feature on/off, timeout, retry, pool size |
| Regional settings | Locale, timezone, encoding | vi-VN, en-US; UTC và timezone địa phương |
| Deployment | Container, VM, cloud service | Image base, orchestrator, deployment topology |
| Hardware | CPU, memory, storage | x64/ARM64, giới hạn RAM, loại storage |

Chỉ đưa vào ma trận những chiều có lý do. Nếu một cấu hình không thể thay đổi trong sản phẩm hoặc không ảnh hưởng tới hành vi cần xác minh, không cần tạo thêm tổ hợp chỉ để làm ma trận lớn hơn.

## 4. Chọn giá trị phiên bản có ý nghĩa

Phiên bản có thể được chọn theo:
- Phiên bản tối thiểu được hỗ trợ.
- Phiên bản LTS đang được hỗ trợ.
- Phiên bản stable hiện tại.
- Phiên bản mới nhất trong chính sách support window.
- Phiên bản sắp hết hỗ trợ cần đánh giá nâng cấp.
- Phiên bản cũ còn được dùng trong dữ liệu khách hàng hoặc môi trường triển khai.

Không nhất thiết test mọi patch release nếu nhà cung cấp cam kết tương thích trong cùng một dòng phiên bản và nhóm có bằng chứng phù hợp. Nhưng cần test patch cụ thể khi nó chứa thay đổi bảo mật, driver, protocol hoặc regression đã biết.

Ghi rõ cách diễn giải phiên bản:
- Major/minor/patch.
- Build hoặc image digest nếu cần tái lập.
- Kênh stable, preview hoặc LTS.
- Ngày bắt đầu/kết thúc hỗ trợ.
- Chính sách cập nhật tự động hay pin version.

Một nhãn như “latest browser” không đủ tái lập nếu không lưu phiên bản cụ thể đã chạy.

## 5. Bắt đầu từ hành vi và yêu cầu tương thích

Không xây ma trận chỉ bằng cách liệt kê công nghệ. Hãy bắt đầu bằng hành vi cần bảo đảm:

- Ứng dụng khởi động và kết nối được.
- Người dùng đăng nhập và duy trì session.
- Trang quan trọng hiển thị và thao tác được.
- API request/response giữ đúng schema.
- Dữ liệu được đọc/ghi đúng.
- Migration và backup/restore hoạt động.
- TLS, certificate và authentication tương thích.
- File export/import giữ đúng encoding và định dạng.
- Tác vụ nền và message consumer hoạt động.
- Hiệu năng đạt ngưỡng trong môi trường hỗ trợ.

Mỗi yêu cầu nên liên kết tới một hoặc nhiều chiều ma trận. Ví dụ, rendering có thể phụ thuộc browser engine và OS; query semantics phụ thuộc database engine/version; TLS handshake phụ thuộc runtime, cipher policy và server endpoint.

## 6. Lập ma trận nền tảng cơ bản

Ví dụ ứng dụng web hỗ trợ một số tổ hợp:

| Platform | Browser | Version band | Mức kiểm thử |
|---|---|---|---|
| Windows desktop | Chromium-based browser | Current và previous major | Smoke + regression trọng yếu |
| Windows desktop | Firefox | Current major | Smoke + chức năng trình duyệt |
| macOS desktop | WebKit browser | Current major | Smoke + regression trọng yếu |
| iOS phone | WebKit-based browser | Các phiên bản OS được hỗ trợ | Mobile smoke + responsive |
| Android phone | Chromium-based browser | Current major | Mobile smoke + responsive |

Đây là ma trận minh họa. Giá trị thực tế phải lấy từ chính sách hỗ trợ của sản phẩm và dữ liệu sử dụng hợp lệ.

Mỗi dòng nên có:
- Mã tổ hợp ổn định.
- Các chiều và giá trị cụ thể.
- Trạng thái supported/unsupported/conditional.
- Nhóm test áp dụng.
- Owner hoặc nhóm chịu trách nhiệm.
- Kết quả lần chạy gần nhất và bằng chứng.

## 7. Mô hình tổ hợp hợp lệ và ràng buộc

Không phải mọi giá trị ở mọi chiều đều có thể kết hợp. Ví dụ:
- Browser chỉ chạy trên một số OS/version.
- Driver chỉ hỗ trợ một dải database.
- Runtime mới yêu cầu framework mới.
- ARM64 không có image hoặc native library của một dependency cũ.
- Feature flag chỉ hợp lệ khi bật một dịch vụ nền tương ứng.

Ghi những ràng buộc này thành rule thay vì để người chạy test tự suy luận.

Ví dụ:

~~~text
Constraint A:
  Runtime R5 requires Framework F4 or later.

Constraint B:
  Database driver D3 supports Database V14-V16.

Constraint C:
  Feature NEW_CHECKOUT can be enabled only when API version >= 3.
~~~

Test generator hoặc người lập kế hoạch phải loại bỏ tổ hợp không hợp lệ. Nếu cố chạy một tổ hợp unsupported-by-design, kết quả không có giá trị như một test tương thích thông thường.

## 8. Tránh tích Descartes quá lớn

Nếu ma trận có 5 OS, 4 browser, 3 runtime, 4 database version và 6 feature flag nhị phân, số tổ hợp đầy đủ có thể tăng rất nhanh. Không phải mọi tổ hợp đều có rủi ro ngang nhau.

Phương pháp thường dùng:
- Full combination cho một số chiều nhỏ hoặc chức năng cực kỳ quan trọng.
- Pairwise testing để bảo đảm mọi cặp giá trị hợp lệ xuất hiện ít nhất một lần.
- Higher-order combination cho các chiều có tương tác rủi ro cao.
- Risk-based selection để ưu tiên tổ hợp ảnh hưởng lớn.
- Boundary/version-transition tests cho các ngưỡng hỗ trợ.
- Smoke test trên toàn bộ môi trường cam kết khi chi phí cho phép.

Pairwise giảm số tổ hợp nhưng không chứng minh mọi lỗi tương tác ba chiều trở lên đã được phát hiện. Nếu runtime, driver và database version có tương tác đặc biệt, cần thêm tổ hợp có chủ đích.

## 9. Pairwise testing cho ma trận tương thích

Pairwise testing chọn một tập tổ hợp sao cho mỗi cặp giá trị giữa các chiều xuất hiện ít nhất một lần trong tập được chọn, có xét các ràng buộc hợp lệ.

Ví dụ có ba chiều:

- OS: Windows, macOS.
- Browser: Chromium, Firefox.
- Locale: vi-VN, en-US.

Full combination có 2 × 2 × 2 = 8 dòng. Một tập pairwise có thể bao phủ các cặp mà dùng ít dòng hơn, miễn mọi cặp hợp lệ đều xuất hiện.

| Case | OS | Browser | Locale |
|---|---|---|---|
| C1 | Windows | Chromium | vi-VN |
| C2 | Windows | Firefox | en-US |
| C3 | macOS | Chromium | en-US |
| C4 | macOS | Firefox | vi-VN |

Trong ví dụ này, mỗi cặp OS–Browser, OS–Locale và Browser–Locale đều xuất hiện. Với các ràng buộc thực tế, cần dùng công cụ sinh covering array hoặc xây tập test có kiểm tra coverage thay vì chỉ chọn ngẫu nhiên.

## 10. Khi nào cần 3-way hoặc full combination?

Tăng mức bao phủ khi có bằng chứng hoặc rủi ro:
- Một lỗi trước đây chỉ xuất hiện khi runtime, driver và database cùng ở phiên bản cụ thể.
- Ba feature flag tạo ra một luồng nghiệp vụ đặc biệt.
- Một tổ hợp OS/browser/accessibility mode có ảnh hưởng tới input.
- Một giao thức bảo mật phụ thuộc đồng thời runtime, TLS policy và server configuration.
- Dữ liệu migration phụ thuộc cả schema version, database version và feature rollout.

Có thể áp dụng:
- 3-way cho nhóm chiều tương tác cao.
- 4-way hoặc full combination cho một tập nhỏ đặc biệt quan trọng.
- Test riêng cho từng transition nâng cấp.

Không tăng mức combination chỉ vì “càng nhiều càng tốt”. Hãy ghi rủi ro hoặc yêu cầu khiến tổ hợp bổ sung cần thiết.

## 11. Chọn tổ hợp theo rủi ro

Đánh giá tổ hợp dựa trên:
- Mức độ phổ biến của môi trường trong người dùng hoặc triển khai.
- Tác động nếu lỗi xảy ra.
- Khả năng phát hiện lỗi ở tầng khác.
- Mức độ khác biệt kỹ thuật so với baseline.
- Lịch sử lỗi và thay đổi gần đây.
- Mức độ khó phục hồi hoặc rollback.

Ví dụ bảng ưu tiên:

| Tổ hợp | Mức sử dụng | Tác động lỗi | Độ mới/thay đổi | Ưu tiên |
|---|---|---|---|---|
| Baseline hiện tại | Cao | Cao | Thấp | Cao |
| Runtime mới + driver mới | Trung bình | Cao | Cao | Rất cao |
| Browser cũ còn support | Trung bình | Trung bình | Thấp | Trung bình |
| OS preview chưa support | Thấp | Thấp | Cao | Theo dõi, không chặn release nếu ngoài cam kết |

Điểm số rủi ro có thể dùng để xếp hạng, nhưng cần ghi rõ cách tính. Không để một con số tổng che mất trường hợp tác động nghiêm trọng nhưng xác suất thấp.

## 12. Xác định baseline và môi trường tham chiếu

Baseline là tổ hợp chuẩn để chạy bộ regression chính. Nó giúp so sánh thay đổi giữa các release.

Baseline nên có:
- OS và build.
- Runtime/framework.
- Database và driver.
- Browser/device nếu là client.
- Container image hoặc artifact digest.
- Feature flag và cấu hình.
- Locale/timezone/encoding.
- Tài nguyên CPU/RAM/storage liên quan.

Baseline cần được pin và lưu fingerprint. Nếu baseline thay đổi, ghi phiên bản cũ/mới, lý do, thời điểm và test evidence. Không âm thầm đổi baseline khiến kết quả trước/sau không thể so sánh.

## 13. Test khởi động và kết nối trên từng nền tảng

Smoke test tương thích thường xác minh:
- Artifact cài đặt hoặc container khởi động được.
- Runtime load được dependency.
- Service bind port và đọc cấu hình.
- Kết nối database/broker/object storage thành công.
- TLS/certificate được chấp nhận.
- Health endpoint phản ánh trạng thái thật.
- Một luồng nghiệp vụ tối thiểu chạy được.

Smoke test phải đủ để phát hiện môi trường không tương thích ở mức nền tảng. Một health endpoint chỉ trả 200 mà không kiểm tra dependency quan trọng có thể tạo false confidence.

## 14. Kiểm tra tương thích browser và client platform

Với web/mobile client, chọn test theo khả năng:
- JavaScript/API support.
- CSS layout và rendering.
- Form validation và input behavior.
- File download/upload.
- Clipboard, camera, location hoặc notification nếu sản phẩm dùng.
- Cookie, storage và session.
- Navigation, history và deep link.
- Keyboard, touch và screen reader.
- Responsive layout và orientation.

Không chỉ kiểm tra trang mở được. Chọn các hành vi người dùng quan trọng và assertion quan sát được.

Ví dụ:
- Đăng nhập và refresh token.
- Tạo biểu mẫu có validation.
- Upload file theo giới hạn.
- Mở dialog và điều hướng bằng bàn phím.
- Tải báo cáo có tên file và encoding đúng.

Browser automation có thể chạy trên nhiều engine, nhưng cần xác minh môi trường runner thực sự dùng đúng browser binary/version dự kiến.

## 15. Kiểm tra tương thích OS và kiến trúc

OS/architecture có thể ảnh hưởng tới:
- Path separator và case sensitivity của file system.
- Permission và user identity.
- Process signal và shutdown behavior.
- Native library và binary architecture.
- Line ending, encoding và locale mặc định.
- Network stack, certificate store và DNS.
- File locking và atomic rename.
- Resource limit.

Test nên bao gồm đường dẫn có khoảng trắng hoặc ký tự Unicode nếu sản phẩm xử lý file; tên file khác nhau chỉ ở chữ hoa/thường nếu hỗ trợ OS có case sensitivity; permission thiếu; process restart; và binary đúng architecture.

Không dùng kết quả từ Windows để kết luận Linux/macOS tương thích. Các semantics file system và process có thể khác.

## 16. Kiểm tra runtime, framework và thư viện

Nâng runtime/framework có thể làm thay đổi:
- API đã deprecated hoặc bị loại bỏ.
- Garbage collection và memory behavior.
- TLS default/cipher suite.
- Serialization và reflection.
- Thread scheduling và async runtime.
- Dependency resolution.
- Native module loading.
- Exception hoặc warning behavior.

Test matrix nên có runtime tối thiểu được hỗ trợ và runtime mới nhất trong support policy. Khi nâng cấp, chạy test suite trên cả baseline và target version để phát hiện regression.

Nếu một runtime không còn được hỗ trợ, cần test hoặc policy kiểm tra để sản phẩm từ chối triển khai hoặc hiển thị trạng thái không hỗ trợ theo thiết kế.

## 17. Kiểm tra tương thích database và driver

Database compatibility không chỉ là kết nối thành công. Khác biệt giữa engine/version có thể ảnh hưởng:
- SQL syntax và function.
- Collation, case sensitivity và sort order.
- NULL semantics.
- JSON, timestamp và timezone.
- Decimal precision.
- Transaction isolation và locking.
- Constraint, index và generated column.
- Query planner và performance.
- Migration syntax và DDL behavior.

Test nên chạy các repository/integration test quan trọng trên engine và phiên bản được hỗ trợ. Dùng in-memory substitute không đủ để chứng minh semantics của production database.

Driver cũng là một chiều riêng. Một database version có thể tương thích với driver cũ nhưng driver mới thay đổi pooling, timeout hoặc type mapping. Ghi rõ tổ hợp engine + server version + driver version.

## 18. Kiểm tra protocol, TLS và authentication

Tương thích giao thức cần xác minh:
- Phiên bản protocol được thương lượng.
- Cipher suite và certificate chain.
- Hostname verification.
- Client certificate nếu dùng mutual TLS.
- Token format, issuer, audience và signing algorithm.
- Header, content type và compression.
- Timeout và keep-alive.
- WebSocket hoặc streaming behavior nếu có.

Không chỉ test handshake thành công. Test cả trường hợp cấu hình không còn được phép, certificate hết hạn, hostname sai hoặc protocol version không được hỗ trợ. Expected có thể là fail closed với lỗi rõ ràng.

Không hạ chính sách bảo mật chỉ để làm cho tổ hợp cũ chạy được nếu sản phẩm không cam kết hỗ trợ tổ hợp đó.

## 19. Kiểm tra cấu hình và feature flag

Cấu hình là một chiều của compatibility matrix vì cùng một binary có thể có hành vi khác nhau theo:
- Feature flag.
- Timeout/retry limit.
- Cache mode.
- Authentication mode.
- Pool size.
- Region/endpoint.
- Logging/telemetry level.
- Data retention policy.
- Read/write mode.

Với mỗi cấu hình, xác định:
- Giá trị hợp lệ.
- Default.
- Giá trị tối thiểu/tối đa.
- Tương tác với cấu hình khác.
- Hành vi khi thiếu hoặc sai.
- Khả năng thay đổi khi ứng dụng đang chạy.

Test cần phân biệt cấu hình không hợp lệ với dependency unavailable. Ví dụ endpoint sai là lỗi cấu hình lâu dài; DNS tạm thời không phân giải được có thể là lỗi dependency.

## 20. Feature flag và tổ hợp rollout

Feature flag có thể tạo nhiều phiên bản hành vi cùng tồn tại trong một release.

Test cần bao gồm:
- Flag tắt: hành vi cũ còn đúng.
- Flag bật: hành vi mới đúng.
- Flag đổi trong lúc rollout.
- User/tenant thuộc nhóm rollout khác nhau.
- Flag phụ thuộc flag khác.
- Flag không tồn tại hoặc giá trị không hợp lệ.
- Rollback flag sau khi dữ liệu mới đã được ghi.

Nếu flag mới thay đổi schema dữ liệu, phải kiểm tra backward/forward compatibility giữa code cũ và mới trong giai đoạn rollout. Không chỉ test bật/tắt UI.

## 21. Kiểm tra locale, timezone và encoding

Locale và timezone có thể làm thay đổi cách parse, format và tính toán:
- Dấu phân cách thập phân và hàng nghìn.
- Định dạng ngày/tháng.
- Tên tháng và thứ.
- Sắp xếp chuỗi.
- Case conversion.
- Unicode normalization.
- Timezone offset và daylight saving.
- Encoding khi export/import.

Test nên dùng dữ liệu có ý nghĩa:
- Tên có dấu và ký tự ngoài ASCII.
- Chuỗi có dấu kết hợp (composed/decomposed).
- Giá trị tiền có decimal separator khác nhau.
- Ngày ở hai phía của midnight theo timezone.
- Thời điểm nằm gần DST transition nếu sản phẩm hỗ trợ timezone đó.

Lưu timestamp theo một quy ước rõ ràng, thường là UTC, và chỉ chuyển sang timezone hiển thị tại boundary. Test cần kiểm tra cả dữ liệu lưu và cách hiển thị.

## 22. Tương thích định dạng dữ liệu và file

Các định dạng dữ liệu có thể có nhiều phiên bản:
- JSON/XML schema.
- CSV delimiter, quoting và encoding.
- File export/import.
- Binary serialization.
- Database schema.
- Message/event schema.

Test nên bao gồm:
- Consumer mới đọc dữ liệu cũ.
- Consumer cũ xử lý dữ liệu mới theo chính sách nếu cần hỗ trợ rolling upgrade.
- Field mới có default phù hợp.
- Field bị bỏ hoặc đổi tên không làm mất dữ liệu ngoài dự kiến.
- Enum mới được xử lý an toàn.
- Unknown field được giữ, bỏ qua hoặc từ chối theo contract.

Giữ fixture từ các phiên bản đã phát hành để kiểm tra backward compatibility. Không chỉ tạo dữ liệu bằng phiên bản code hiện tại vì dữ liệu đó không đại diện cho lịch sử.

## 23. Backward, forward và rolling compatibility

| Loại | Ý nghĩa | Ví dụ kiểm thử |
|---|---|---|
| Backward compatibility | Phiên bản mới đọc/hiểu dữ liệu hoặc request cũ | Code mới đọc record schema cũ |
| Forward compatibility | Phiên bản cũ xử lý dữ liệu mới trong giới hạn đã định | Consumer cũ bỏ qua field không biết |
| Rolling compatibility | Nhiều phiên bản chạy đồng thời trong lúc nâng cấp | Node cũ và mới cùng đọc/ghi dữ liệu |

Không phải hệ thống nào cũng cam kết cả ba. Xác định rõ deployment model và hợp đồng API/data.

Với rolling deployment, test quan trọng là code mới có thể chạy trong khi node cũ vẫn tồn tại hay không. Migration phá hủy hoặc rename cột ngay lập tức có thể làm phiên bản cũ lỗi trước khi rollout hoàn tất.

## 24. Kiểm tra upgrade và downgrade

Một lộ trình nâng cấp nên kiểm tra:
1. Cài đặt phiên bản hiện tại.
2. Tạo dữ liệu đại diện bằng schema hiện tại.
3. Nâng lên phiên bản mới theo quy trình thực tế.
4. Chạy migration và kiểm tra dữ liệu.
5. Khởi động ứng dụng mới.
6. Chạy regression và kiểm tra tích hợp.
7. Kiểm tra rollback/downgrade nếu sản phẩm cam kết hỗ trợ.

Downgrade không phải lúc nào cũng an toàn. Nếu phiên bản mới đã ghi dữ liệu mà phiên bản cũ không hiểu, rollback binary có thể không đủ. Test cần xác định giới hạn downgrade và điều kiện backup/restore.

Kiểm tra upgrade từ phiên bản tối thiểu được hỗ trợ và từ phiên bản đang được sử dụng rộng rãi. Nếu có nhiều đường nâng cấp, ưu tiên các đường có rủi ro dữ liệu cao và các bước migration lớn.

## 25. Tương thích API giữa consumer và provider

API compatibility cần xem:
- Method, path và status code.
- Request/response schema.
- Required/optional field.
- Enum và default.
- Error contract.
- Pagination và sorting.
- Authentication/authorization.
- Idempotency và retry semantics.
- Rate limit và timeout.

Contract test giúp kiểm tra consumer và provider cùng tuân theo hợp đồng. Ngoài test schema, cần kiểm tra semantics: một field vẫn tồn tại nhưng đổi ý nghĩa có thể phá compatibility dù JSON schema không đổi.

Khi thay đổi API, ghi rõ:
- Có additive hay breaking change?
- Consumer cũ còn hoạt động trong bao lâu?
- Có version endpoint/header không?
- Có giai đoạn deprecation không?
- Khi nào bỏ phiên bản cũ?

## 26. Chọn test suite theo từng mức ma trận

Không phải tổ hợp nào cũng cần chạy toàn bộ regression. Có thể phân tầng:

| Suite | Mục đích | Phạm vi thường gặp |
|---|---|---|
| Install/startup smoke | Phát hiện môi trường không khởi động | Mọi tổ hợp supported trong ma trận tối thiểu |
| Compatibility smoke | Kiểm tra các hành vi chính | Mỗi tổ hợp đại diện |
| Focused regression | Kiểm tra hành vi chịu ảnh hưởng của chiều cụ thể | Browser, DB, runtime hoặc config liên quan |
| Full regression | Xác minh toàn bộ luồng trọng yếu | Baseline và tổ hợp rủi ro cao |
| Upgrade/migration suite | Xác minh chuyển phiên bản và dữ liệu | Các đường nâng cấp được hỗ trợ |
| Performance/security suite | Xác minh NFR phụ thuộc môi trường | Cấu hình và nền tảng mục tiêu |

Gắn suite với test requirement. Không chọn suite chỉ theo tên môi trường.

## 27. Lập kế hoạch chạy trong CI

Một pipeline có thể chia:

- Pull request: baseline smoke và test nhanh trên một vài tổ hợp trọng yếu.
- Main branch: compatibility smoke theo pairwise hoặc ma trận đại diện.
- Nightly: regression rộng hơn, browser/OS/database matrix và upgrade test.
- Release candidate: full regression trên baseline và mọi tổ hợp rủi ro cao.
- Scheduled support check: xác minh phiên bản mới của browser/runtime/database theo support policy.

Đây là ví dụ tổ chức, không phải lịch bắt buộc. Chọn cadence theo thời gian chạy, tần suất phát hành và mức độ thay đổi của từng nền tảng.

Pipeline nên lưu kết quả theo tổ hợp ID để có thể so sánh qua release. Khi một runner không khả dụng, ghi rõ NOT RUN hoặc INFRASTRUCTURE BLOCKED, không ghi PASS.

## 28. Tái lập môi trường kiểm thử

Kết quả tương thích chỉ có giá trị nếu biết chính xác môi trường đã chạy.

Ghi lại:
- OS name, version, build và architecture.
- Browser/runtime/framework version.
- Database engine, server version và driver.
- Container image digest hoặc VM image.
- Feature flag và cấu hình liên quan.
- Locale, timezone và encoding.
- CPU, RAM và resource limit khi ảnh hưởng.
- Test suite version, commit SHA và artifact version.
- Timestamp, runner ID và log/report location.

Pin version hoặc dùng image immutable khi cần tái lập. Nếu dùng browser auto-update, ghi lại version thực tế thay vì chỉ ghi channel.

Secret không được ghi vào artifact hoặc log. Có thể ghi tên cấu hình và trạng thái đã được nạp mà không lưu giá trị bí mật.

## 29. Phân biệt lỗi sản phẩm với lỗi môi trường test

Một test fail có thể do:
- Regression của sản phẩm.
- Môi trường không đúng phiên bản dự kiến.
- Runner thiếu dependency hoặc resource.
- Test data không tương thích.
- Service ngoài bị gián đoạn.
- Flaky test hoặc race condition.

Triage cần thu thập fingerprint và log trước khi phân loại. Nếu môi trường sai so với ma trận, đánh dấu invalid run hoặc infrastructure failure và chạy lại trên môi trường đúng. Không chuyển lỗi sản phẩm thành “flaky” nếu chưa có bằng chứng.

Kết quả nên dùng trạng thái rõ:
- PASS: test chạy trên đúng tổ hợp và đạt expected.
- FAIL: test chạy đúng môi trường nhưng hành vi sai.
- BLOCKED: không thể chạy do điều kiện ngoài test.
- NOT RUN: chưa được lập lịch hoặc chưa thực thi.
- INVALID: môi trường không khớp cấu hình đã khai báo.

## 30. Expected result cho test tương thích

Expected result không nên chỉ là “ứng dụng chạy được”. Cần mô tả:
- Hành vi nghiệp vụ cụ thể.
- Kết quả hiển thị hoặc API response.
- Dữ liệu lưu và định dạng.
- Giao tiếp với dependency.
- Thời gian phản hồi hoặc giới hạn tài nguyên nếu là NFR.
- Hành vi lỗi và fallback.
- Các capability có thể khác nhau theo môi trường.

Ví dụ:

~~~text
Test ID: COMP-DB-DRIVER-004

Environment:
  Database engine: supported version V
  Driver: supported driver D
  Runtime: supported runtime R

Given:
  A record contains Unicode text and a decimal amount.

When:
  The application inserts, reads and updates the record.

Then:
  Unicode content is preserved.
  Decimal precision matches the data contract.
  The transaction commits successfully.
  No driver warning or conversion error occurs.
~~~

Expected phải dựa trên yêu cầu dữ liệu và môi trường cụ thể. Không assert warning biến động nếu warning không ảnh hưởng hợp đồng.

## 31. Truy vết yêu cầu, tổ hợp và test case

Mỗi test case nên liên kết:
- Requirement ID hoặc compatibility policy.
- Dimension/value combination ID.
- Test ID.
- Expected behavior.
- Test suite và mức coverage.
- Kết quả chạy, build và môi trường.
- Defect ID nếu fail.

Ví dụ ma trận truy vết:

| Requirement | Combination | Test | Expected |
|---|---|---|---|
| COMP-BROWSER-01 | Windows + Browser A current | COMP-LOGIN-001 | Login và refresh session thành công |
| COMP-DB-02 | DB V + Driver D | COMP-DATA-004 | Decimal và Unicode được giữ nguyên |
| COMP-RUNTIME-03 | Runtime R-next | COMP-START-002 | Service khởi động và health check đúng |
| COMP-LOCALE-04 | vi-VN + UTC+7 | COMP-DATE-006 | Ngày giờ hiển thị theo quy tắc locale |

Nếu một tổ hợp không chạy test, phải thể hiện khoảng trống. Không suy ra coverage chỉ từ số lượng test case.

## 32. Quản lý phiên bản hết hỗ trợ và phiên bản mới

Ma trận cần được cập nhật khi:
- Nhà cung cấp phát hành phiên bản mới.
- Phiên bản hiện tại hết support.
- Người dùng chuyển sang nền tảng mới.
- Dependency nâng major version.
- Thay đổi policy bảo mật hoặc protocol.
- Có regression chỉ xuất hiện trên một tổ hợp.

Quy trình thay đổi ma trận:
1. Xác định nguồn chính sách và ngày hiệu lực.
2. Đánh giá tác động tới người dùng và triển khai.
3. Chọn phiên bản thêm/bỏ.
4. Xác định tổ hợp và suite cần chạy.
5. Cập nhật automation/runner.
6. Lưu bằng chứng và release note.

Không xóa một môi trường khỏi ma trận chỉ vì pipeline hiện tại không có runner. Cần quyết định support policy trước rồi mới điều chỉnh coverage.

## 33. Phân tích kết quả và lỗi chỉ xuất hiện ở một tổ hợp

Khi một test chỉ fail trên một tổ hợp, so sánh với baseline:
- Phiên bản nào khác?
- Cấu hình nào khác?
- Có constraint nào chưa được khai báo?
- Lỗi có tái hiện khi chỉ thay một chiều không?
- Có liên quan đến interaction hai/ba chiều không?
- Test data hoặc locale có khác không?

Dùng controlled comparison: giữ mọi chiều không liên quan cố định và thay một chiều để khoanh vùng. Sau đó thử lại tổ hợp pairwise/higher-order liên quan để tìm interaction.

Nếu lỗi chỉ xảy ra khi ba điều kiện cùng xuất hiện, bổ sung regression test cho tổ hợp đó và ghi ràng buộc/coverage rationale. Không nhất thiết mở rộng toàn bộ ma trận.

## 34. Các lỗi thường gặp khi thiết kế ma trận tương thích

1. **Liệt kê mọi phiên bản có thể có.** Ma trận quá lớn và không phản ánh support policy.
2. **Không phân biệt supported với tested.** Tạo cam kết không có bằng chứng.
3. **Chỉ test baseline.** Bỏ sót lỗi theo OS, browser, runtime hoặc driver.
4. **Chạy full Cartesian product không cần thiết.** Chi phí tăng mà coverage rủi ro không tương xứng.
5. **Dùng pairwise như bằng chứng tuyệt đối.** Bỏ sót interaction ba chiều trở lên.
6. **Không khai báo tổ hợp không hợp lệ.** Tốn runner và tạo kết quả khó diễn giải.
7. **Dùng nhãn latest không pin version.** Không tái lập được.
8. **Không lưu environment fingerprint.** Không so sánh được các lần chạy.
9. **Chỉ assert startup.** Không kiểm tra hành vi nghiệp vụ và dữ liệu.
10. **Dùng in-memory database để kết luận tương thích SQL.** Bỏ qua semantics engine thật.
11. **Không test upgrade/rolling deployment.** Phiên bản mới có thể phá dữ liệu hoặc node cũ.
12. **Bỏ qua locale/timezone/encoding.** Lỗi chỉ xuất hiện ở vùng hoặc dữ liệu cụ thể.
13. **Coi runner unavailable là PASS.** Che khoảng trống coverage.
14. **Không cập nhật ma trận khi support policy đổi.** Test chạy trên phạm vi đã lỗi thời.
15. **Không truy vết requirement tới combination và test.** Không biết cam kết nào chưa có bằng chứng.

## 35. Checklist thiết kế ma trận tương thích

- [ ] Support policy và danh sách môi trường được hỗ trợ đã rõ.
- [ ] Phân biệt supported, tested, certified và unsupported.
- [ ] Các chiều nền tảng, phiên bản và cấu hình có lý do kiểm thử.
- [ ] Phiên bản tối thiểu, hiện tại, LTS và target upgrade được xác định.
- [ ] Ràng buộc tổ hợp hợp lệ được ghi rõ.
- [ ] Baseline được pin và có fingerprint.
- [ ] Pairwise hoặc covering array được dùng khi phù hợp.
- [ ] Tương tác rủi ro cao có 3-way/full combination riêng.
- [ ] Có test smoke, regression, upgrade và protocol/data compatibility.
- [ ] Expected result cụ thể cho từng hành vi.
- [ ] Test database chạy trên engine/driver cần hỗ trợ.
- [ ] Locale, timezone, encoding và architecture được xét nếu liên quan.
- [ ] CI phân tầng theo pull request, nightly và release.
- [ ] Kết quả NOT RUN/BLOCKED/INVALID được phân biệt với PASS.
- [ ] Mỗi run lưu môi trường, build, cấu hình và test suite version.
- [ ] Requirement, combination và test ID có liên kết truy vết.
- [ ] Support matrix được cập nhật theo vòng đời nhà cung cấp.

## 36. Bài tập áp dụng

Một nền tảng quản lý đơn hàng có:
- Web client chạy trên Windows và macOS.
- Browser Chromium-based, Firefox và WebKit-based.
- Server runtime hai dòng phiên bản.
- Database hai engine, mỗi engine có hai phiên bản được hỗ trợ.
- Hai driver database.
- Feature flag NEW_CHECKOUT bật/tắt.
- Hai locale vi-VN và en-US.

Hãy thiết kế ma trận:

1. Xác định các chiều và giá trị được hỗ trợ.
2. Viết các constraint loại bỏ tổ hợp không hợp lệ giữa runtime, database và driver.
3. Chọn baseline.
4. Tạo tập pairwise cho các chiều có thể kết hợp.
5. Bổ sung tổ hợp 3-way cho những tương tác có rủi ro cao.
6. Xác định smoke, regression và upgrade suite cho từng nhóm.
7. Viết ít nhất năm test case có Given–When–Then và expected result.
8. Quy định fingerprint môi trường cần lưu trong CI.
9. Xác định cách báo cáo khi runner không sẵn sàng.
10. Nêu cách cập nhật ma trận khi một browser hoặc runtime hết hỗ trợ.

**Tiêu chí tự đánh giá:** Ma trận phản ánh đúng support policy; tổ hợp hợp lệ được xác định; lựa chọn pairwise có kiểm tra coverage; rủi ro tương tác cao được bổ sung; expected result đo được; kết quả có thể tái lập và truy vết tới yêu cầu.

Ma trận nền tảng, phiên bản và cấu hình là cơ sở để biến lời hứa tương thích thành bằng chứng kiểm thử. Khi phạm vi hỗ trợ, ràng buộc tổ hợp, mức bao phủ và môi trường chạy được ghi rõ, nhóm có thể kiểm soát chi phí mà vẫn tập trung vào những khác biệt có khả năng làm sản phẩm hoạt động sai.
