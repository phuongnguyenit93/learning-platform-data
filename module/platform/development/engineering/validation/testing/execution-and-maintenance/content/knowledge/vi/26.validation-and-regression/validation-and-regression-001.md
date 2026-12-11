# Phân biệt confirmation testing với regression testing

Sau khi sửa defect, nhóm cần trả lời hai câu hỏi khác nhau. **Confirmation testing** (kiểm thử xác nhận, thường được gọi là retesting) kiểm tra rằng lỗi cụ thể đã được sửa và hành vi được mô tả trong defect hiện hoạt động đúng. **Regression testing** (kiểm thử hồi quy) kiểm tra rằng thay đổi để sửa lỗi không làm hỏng chức năng hoặc luồng đã hoạt động trước đó.

Hai hoạt động thường được thực hiện trong cùng một chu kỳ xác minh bản sửa, nhưng không thể thay thế cho nhau. Chạy lại đúng test từng fail rồi thấy PASS chưa chứng minh vùng chức năng liên quan không bị ảnh hưởng. Ngược lại, chạy một regression suite rộng mà không chạy lại điều kiện gây defect ban đầu cũng chưa chứng minh lỗi đã được sửa.

Bài này giải thích mục tiêu, phạm vi và cách chọn test cho từng hoạt động; hướng dẫn thứ tự chạy sau khi có bản sửa; làm rõ điều kiện build, môi trường, dữ liệu và oracle; đồng thời trình bày cách ghi nhận kết quả, xử lý failure và duy trì regression suite trong CI/CD.

## 1. Định nghĩa và mục tiêu

| Khía cạnh | Confirmation testing | Regression testing |
|---|---|---|
| Câu hỏi chính | Defect đã được sửa chưa? | Thay đổi có gây side effect ở chức năng khác không? |
| Mục tiêu | Xác minh behavior đã fail trước đó hiện đáp ứng expected result | Phát hiện lỗi mới hoặc hành vi bị suy giảm do thay đổi |
| Phạm vi | Defect, điều kiện tái hiện và các biến thể trực tiếp của lỗi | Các chức năng, component, integration và luồng có nguy cơ bị ảnh hưởng |
| Test selection | Dựa trên defect report và reproduction steps | Dựa trên impact analysis, dependency và risk |
| Expected result | Kết quả được mô tả trong defect/requirement | Contract và behavior đã được chấp nhận trước đó |
| Kết quả quan trọng | Defect fixed, still reproducible hoặc inconclusive | Regression pass/fail, phạm vi đã chạy và rủi ro còn lại |

Confirmation testing thường tập trung và hẹp hơn. Regression testing có thể rất nhỏ hoặc rất rộng tùy impact của thay đổi. Không có quy tắc rằng regression luôn phải chạy toàn bộ suite; phạm vi phải dựa trên rủi ro và chính sách release.

## 2. Ví dụ đơn giản

Một defect mô tả: khi người dùng có role SUPPORT cập nhật hồ sơ, API trả 403 dù policy cho phép thao tác.

Confirmation testing cần chạy lại điều kiện đã tạo defect:

1. Dùng build có bản sửa.
2. Tạo hoặc chọn user role SUPPORT trong đúng tenant.
3. Gửi request cập nhật hồ sơ theo reproduction steps.
4. Xác minh response và trạng thái hồ sơ.
5. Xác minh role không được phép vẫn bị từ chối nếu đó là một phần của defect/acceptance criteria.

Regression testing xem xét những hành vi liên quan có thể bị ảnh hưởng:

- ADMIN vẫn cập nhật được hồ sơ.
- USER chỉ cập nhật trường được phép.
- SUPPORT không truy cập được trường ngoài quyền.
- Read profile vẫn hoạt động.
- Audit event vẫn được ghi.
- Các API khác dùng chung authorization policy vẫn hoạt động.

Nếu chỉ test SUPPORT thành công, chưa đủ kết luận các role khác không bị mở quyền ngoài ý muốn.

## 3. Confirmation testing là kiểm tra lại defect cụ thể

Confirmation test phải gắn trực tiếp với defect ID và điều kiện đã làm lỗi xuất hiện. Nó thường dùng cùng test case đã fail trước khi sửa, hoặc một test mới tái hiện rõ hơn nếu test cũ thiếu ổn định.

Một confirmation test tốt xác định:

- Defect ID và trạng thái trước khi fix.
- Build/commit chứa bản sửa.
- Điều kiện ban đầu và dữ liệu cần thiết.
- Steps to reproduce.
- Expected behavior.
- Actual behavior sau fix.
- Evidence đủ để xác nhận.
- Các biến thể gần với điều kiện lỗi nếu cần.

Không đổi reproduction steps chỉ để test pass. Nếu cần thay đổi vì defect description sai hoặc test harness đã thay đổi, ghi lý do và liên kết với defect ban đầu.

## 4. Regression testing kiểm tra tác động ngoài defect

Regression testing xuất phát từ thay đổi code, cấu hình, dependency, schema hoặc môi trường. Nhóm xác định khu vực có thể bị ảnh hưởng và chọn test để kiểm tra những hành vi đã tồn tại.

Nguồn thông tin để chọn regression scope:

- File/module/component được thay đổi.
- Callers và dependencies của component.
- API contract và event schema.
- Database schema, migration và query.
- Shared library hoặc common service.
- Permission, feature flag và configuration.
- Defect history và khu vực thường xuyên lỗi.
- Test coverage và business criticality.
- Release risk và mức độ ảnh hưởng nếu lỗi lọt.

Regression test không chỉ là “chạy lại test cũ”. Khi thay đổi tạo ra một behavior mới hoặc làm thay đổi contract được chấp nhận, suite cần cập nhật test để phản ánh baseline mới đã được review.

## 5. Vì sao confirmation không thay thế regression?

Một bản sửa có thể làm đúng trường hợp cụ thể nhưng tạo lỗi ở nơi khác.

Ví dụ, developer sửa authorization bằng cách thêm role SUPPORT vào danh sách được phép. Confirmation test cho SUPPORT có thể PASS. Nhưng nếu điều kiện mới áp dụng cho mọi endpoint hoặc bỏ qua tenant boundary, các role hoặc tài nguyên khác có thể bị mở quyền sai.

Confirmation test chứng minh trường hợp defect đã được xử lý theo expected result. Regression test kiểm tra các behavior liên quan vẫn giữ đúng contract. Cần cả hai khi risk của thay đổi vượt ra ngoài đúng điều kiện defect.

## 6. Vì sao regression không thay thế confirmation?

Một regression suite có thể chạy các luồng tổng quát nhưng bỏ qua chính điều kiện gây defect.

Ví dụ regression test chỉ kiểm tra ADMIN cập nhật hồ sơ thành công. Nó PASS sau bản sửa, nhưng defect SUPPORT vẫn còn nguyên. Suite xanh không chứng minh defect cụ thể đã được sửa nếu case liên quan không được chạy.

Do đó, khi defect đã có reproduction steps hoặc test case, phải xác minh lại chính điều kiện đó. Nếu không thể tái hiện trước khi fix, cần ghi rõ giới hạn của confirmation evidence và dùng một oracle độc lập phù hợp.

## 7. Mối quan hệ giữa retesting, confirmation và regression

Trong nhiều quy trình, “retesting” được dùng đồng nghĩa với confirmation testing: chạy lại test đã fail sau khi có bản sửa. Một số tổ chức dùng “confirmation” cho xác minh defect và “retest” rộng hơn cho việc thực thi lại case. Thuật ngữ nội bộ có thể khác, nên test plan hoặc defect workflow cần định nghĩa thống nhất.

Dù tên gọi thế nào, cần giữ hai mục tiêu riêng:

- Xác nhận defect cụ thể không còn tái hiện.
- Xác nhận thay đổi không phá vỡ behavior hiện có.

Không để nhãn “retest passed” che khuất việc regression chưa chạy hoặc còn bị blocked.

## 8. Quy trình sau khi developer bàn giao bản sửa

Một luồng vận hành điển hình:

~~~text
Defect reported
      |
      v
Reproduce and capture baseline failure
      |
      v
Developer implements fix
      |
      v
Build and deploy fixed artifact
      |
      v
Preflight environment and test data
      |
      v
Confirmation testing
      |
      +---- FAIL ----> Reopen defect / investigate
      |
      v
Regression scope selection
      |
      v
Execute selected regression suites
      |
      +---- FAIL ----> New or related defect
      |
      v
Review evidence and residual risk
      |
      v
Sign-off / release decision
~~~

Trong thực tế, một số regression test có thể chạy song song với confirmation nếu build và dữ liệu được cô lập, nhưng không được bỏ qua bước xác nhận đúng build và điều kiện. Với thay đổi rủi ro cao, thường nên xác nhận defect trước để tránh tiêu tốn thời gian chạy suite rộng trên một bản sửa đã biết là chưa đạt.

## 9. Xác nhận baseline trước khi sửa

Khi có thể, giữ evidence của lần chạy fail trước fix:

- Defect ID.
- Test case ID.
- Commit/build cũ.
- Environment và runtime.
- Test data version/seed.
- Reproduction steps.
- Expected và actual.
- Stacktrace, request/trace ID và log liên quan.
- Điều kiện khiến lỗi xuất hiện.

Baseline này giúp xác minh test đang tái hiện đúng defect. Nếu không có baseline, test có thể đang kiểm tra một behavior khác hoặc lỗi ban đầu đã biến mất do thay đổi môi trường.

Không cần tái tạo một failure nguy hiểm trên môi trường production để có baseline. Dùng môi trường được phép và dữ liệu phù hợp với scope.

## 10. Xác minh đúng build chứa bản sửa

Confirmation và regression đều phải chạy trên artifact đã nhận bản sửa. Ghi rõ:

- Commit SHA.
- Build ID và artifact checksum.
- Branch/tag.
- Dependency lock/version.
- Configuration/feature flag.
- Deployment ID.
- Runtime/toolchain.
- Database schema/migration version.

Không chỉ dựa vào version string có thể bị tái sử dụng. Nếu test report thuộc build cũ hoặc test result được lấy từ cache không hợp lệ, kết quả không chứng minh bản sửa hiện tại.

Nếu artifact được deploy nhiều node, xác minh traffic thực sự đi đến đúng version trên các node cần kiểm tra. Với rolling deployment, kiểm tra mixed-version behavior nếu nằm trong scope.

## 11. Chuẩn bị môi trường và dữ liệu cho confirmation test

Điều kiện chạy cần khớp reproduction:

- Environment và service dependency.
- User role, permission và tenant.
- Dữ liệu ban đầu.
- Feature flag.
- Locale/timezone nếu ảnh hưởng.
- Cache state nếu liên quan.
- Queue/message state.
- Account status hoặc transaction state.
- External dependency/mock behavior.

Dùng dữ liệu tổng hợp hoặc đã masking. Tạo namespace riêng để tránh test khác làm thay đổi state. Nếu defect phụ thuộc dữ liệu biên, ghi rõ giá trị biên và giữ nguyên điều kiện đó.

Không thay đổi đồng thời nhiều biến so với reproduction baseline. Nếu cần thay đổi một điều kiện, ghi lý do và đánh giá liệu test còn xác nhận đúng defect hay không.

## 12. Thiết kế confirmation test từ defect report

Chuyển defect report thành test có thể thực thi:

| Thành phần | Nội dung cần xác định |
|---|---|
| Defect | ID và mô tả lỗi |
| Preconditions | State, role, data và configuration |
| Trigger | Hành động hoặc request tạo lỗi |
| Expected | Behavior theo requirement |
| Previous actual | Kết quả sai trước khi fix |
| Post-fix actual | Kết quả quan sát sau fix |
| Evidence | Report, log, trace, state reference |
| Variants | Boundary/negative cases trực tiếp liên quan |

Test nên có assertion ở đúng điểm nghiệp vụ. Nếu defect là dữ liệu không được lưu, chỉ assert HTTP 200 là chưa đủ; cần đọc lại state hoặc xác minh event/side effect theo contract.

## 13. Confirmation test cho defect UI

Với defect UI, xác định:

- Page/component và route.
- Browser/device/version.
- User role và trạng thái session.
- Viewport và responsive breakpoint.
- Dữ liệu hiển thị.
- Thao tác tái hiện.
- Expected visual/interaction behavior.
- Accessibility/keyboard behavior nếu liên quan.

Nếu fix CSS, confirmation test có thể kiểm tra layout cụ thể; regression có thể kiểm tra các breakpoint và component dùng chung. Nếu fix validation, confirmation test kiểm tra input từng gây lỗi; regression kiểm tra các input hợp lệ, không hợp lệ và boundary khác.

Screenshot cần liên kết với build và viewport. Không dùng ảnh trước/sau khác viewport để kết luận fix thành công.

## 14. Confirmation test cho API và integration

Với API defect, lưu:

- Method và route template.
- Header cần thiết đã sanitize.
- Payload fixture.
- Authentication role.
- Status code và response schema.
- Error code/message theo contract.
- Database/event side effect.
- Request ID và trace ID.
- Retry/idempotency nếu có.

Nếu defect ở một downstream integration, confirmation cần xác minh response mapping và side effect ở service liên quan. Regression có thể bao gồm timeout, retry, error mapping, duplicate message, circuit breaker và contract compatibility tùy impact analysis.

Không gửi token hoặc dữ liệu cá nhân vào test report.

## 15. Chọn regression scope theo impact analysis

Bắt đầu từ thay đổi và mở rộng theo dependency:

1. Xác định file/class/service/schema/config đã đổi.
2. Xác định caller, consumer và downstream dependency.
3. Tìm API, event, table hoặc shared contract bị tác động.
4. Xác định role, tenant và feature flag liên quan.
5. Xem defect history và test coverage.
6. Đánh giá mức độ nghiêm trọng nếu behavior bị hỏng.
7. Chọn suite/case đại diện cho từng rủi ro.
8. Ghi phần chưa chạy và lý do.

Một thay đổi trong shared authorization library có thể ảnh hưởng nhiều endpoint; một thay đổi copy text có thể có phạm vi nhỏ hơn nhưng vẫn cần kiểm tra localization/accessibility nếu liên quan.

## 16. Kỹ thuật chọn regression test

Có thể kết hợp nhiều cách chọn:

- **Change-based selection:** chọn test liên quan trực tiếp đến file/module thay đổi.
- **Dependency-based selection:** chọn caller, consumer và component phụ thuộc.
- **Requirement-based selection:** chọn test bao phủ requirement liên quan.
- **Risk-based selection:** ưu tiên chức năng quan trọng, xác suất lỗi và mức độ tác động.
- **History-based selection:** xem test từng phát hiện defect ở vùng này.
- **Coverage-based selection:** dùng code/branch/requirement coverage để hỗ trợ chọn.
- **Full regression:** chạy toàn bộ regression suite theo policy hoặc khi impact không thể khoanh vùng đáng tin cậy.

Không một kỹ thuật đơn lẻ nào bảo đảm chọn đủ. Coverage cho biết code được thực thi, không chứng minh assertion có thể phát hiện mọi lỗi. Change-based selection có thể bỏ sót behavior gián tiếp qua reflection, configuration hoặc data contract.

## 17. Regression test theo các tầng

| Tầng | Mục tiêu sau thay đổi | Ví dụ |
|---|---|---|
| Unit | Logic lân cận vẫn đúng | Boundary, validation, calculation |
| Component/service | Contract trong một service vẫn đúng | Role, state transition, mapping |
| Integration | Tương tác dependency vẫn đúng | Database, queue, cache, HTTP client |
| API/contract | Schema và behavior tương thích | Status, payload, error mapping |
| UI/E2E | User journey quan trọng vẫn hoạt động | Login, update profile, checkout |
| System/regression | Các luồng xuyên hệ thống | Order-to-payment-to-notification |
| Non-functional | Thuộc tính chất lượng không suy giảm | Performance, security, accessibility |

Không cần chạy cùng một test ở mọi tầng. Chọn tầng phù hợp để phát hiện lỗi nhanh và giữ end-to-end cho các rủi ro xuyên hệ thống.

## 18. Regression sau thay đổi database hoặc migration

Nếu bản sửa thay đổi schema, query hoặc transaction:

- Xác minh migration từ version được hỗ trợ.
- Kiểm tra dữ liệu hiện có và dữ liệu mới.
- Kiểm tra nullability, index, constraint và foreign key.
- Kiểm tra query plan hoặc latency nếu có ảnh hưởng.
- Kiểm tra rollback/forward-fix strategy theo policy.
- Kiểm tra transaction isolation và concurrency.
- Kiểm tra backup/restore nếu nằm trong impact.

Confirmation test cần tái hiện defect liên quan dữ liệu. Regression nên bao gồm read/write path, reporting, batch job và service khác dùng chung schema.

Không chỉ chạy migration trên database trống nếu production có dữ liệu cũ hoặc volume lớn.

## 19. Regression sau thay đổi authorization hoặc security

Thay đổi quyền thường có blast radius rộng. Ngoài confirmation cho role bị lỗi, regression cần kiểm tra:

- Role được phép vẫn có quyền cần thiết.
- Role không được phép vẫn bị từ chối.
- Tenant boundary được giữ.
- Object-level authorization không bị bỏ qua.
- API và UI áp dụng policy nhất quán.
- Session/token refresh không mở quyền sai.
- Audit log vẫn được ghi.
- Error response không tiết lộ dữ liệu.

Test cả positive và negative permission cases. Một test chỉ chứng minh user hợp lệ được phép thao tác có thể bỏ sót việc user khác cũng được phép ngoài ý muốn.

## 20. Regression sau thay đổi shared library hoặc dependency

Khi thay đổi shared library, framework hoặc dependency version, xác định các consumer:

- Module dùng API đã thay đổi.
- Serialization/deserialization.
- Logging/metrics/tracing integration.
- Authentication/authorization adapter.
- Database driver/ORM.
- HTTP client và retry behavior.
- Build/runtime compatibility.

Kiểm tra compile-time và runtime compatibility. Một build thành công không chứng minh behavior tương thích. Nếu dependency thay đổi serialization hoặc default timeout, regression cần kiểm tra contract và runtime behavior ở các consumer quan trọng.

## 21. Confirmation và regression cho lỗi hiệu năng

Confirmation test cho performance defect phải tái tạo workload đã cho thấy lỗi: cùng mô hình tải, dataset, topology và measurement window phù hợp. So sánh với baseline và threshold đã được phê duyệt.

Regression có thể mở rộng tới:

- Endpoint dùng chung database/query.
- Throughput và latency của luồng liên quan.
- CPU, memory, connection pool và queue lag.
- Cache hit/miss nếu thay đổi cache.
- Background job hoặc batch.
- Autoscaling và saturation.
- Error rate dưới tải.

Không kết luận fix performance chỉ từ một lần đo ngắn. Ghi warm-up, steady-state, percentile, số lần lặp và biến thiên giữa các run.

## 22. Confirmation và regression cho lỗi bất đồng bộ

Với event/queue defect:

Confirmation cần xác minh event hoặc message gây lỗi được xử lý đúng, trạng thái cuối và side effect mong đợi xuất hiện.

Regression có thể kiểm tra:

- Duplicate delivery.
- Retry và backoff.
- Dead-letter queue.
- Ordering/key partition.
- Idempotency.
- Consumer restart.
- Poison message.
- Timeout và late completion.
- Transaction/outbox consistency.

Cần chờ bằng condition hoặc polling có deadline thay vì sleep cố định. Lưu message ID, correlation ID và attempt count. Không để confirmation PASS chỉ vì API trả 202 nếu consumer vẫn chưa hoàn tất và defect liên quan đến kết quả xử lý.

## 23. Confirmation test có cần giữ nguyên test case ban đầu?

Nếu test case ban đầu tái hiện defect rõ và có assertion tốt, nên chạy lại chính test đó để giữ continuity và lịch sử.

Nếu test cũ:

- Không ổn định.
- Assertion không kiểm tra đúng behavior.
- Fixture không tái tạo điều kiện lỗi.
- Chỉ kiểm tra symptom ở tầng quá cao.
- Không thể chạy trên môi trường hiện tại.

thì có thể cải thiện hoặc tạo test mới, nhưng cần liên kết test mới với defect và ghi lý do thay đổi. Nên giữ reproduction steps độc lập để xác nhận test mới thực sự bao phủ cùng defect.

Khi có thể, giữ một regression test tự động để ngăn defect tái xuất hiện trong các lần thay đổi sau.

## 24. Test case cho confirmation có thể trở thành regression test

Sau khi defect được xác nhận và test ổn định, test case đó thường nên được đưa vào regression suite nếu behavior có giá trị bảo vệ lâu dài.

Trước khi thêm, xác định:

- Test có deterministic và isolated không?
- Dữ liệu có thể chuẩn bị ổn định không?
- Runtime cost có phù hợp với suite?
- Test thuộc layer nào?
- Có duplicate coverage không?
- Owner và maintenance responsibility?
- Requirement/defect link có được lưu?
- Khi behavior thay đổi hợp lệ, ai cập nhật oracle?

Không đưa mọi exploratory check hoặc test tạm thời vào suite tự động. Chỉ giữ test có mục tiêu rõ, oracle đáng tin và chi phí bảo trì phù hợp.

## 25. Thứ tự chạy và cách phân loại kết quả

Một cách tổ chức:

1. Preflight build, environment, data và dependency.
2. Chạy confirmation test cho defect.
3. Nếu fail, dừng và trả defect về trạng thái cần điều tra theo workflow.
4. Nếu pass, chạy regression scope đã chọn.
5. Phân tích failure độc lập và failure dây chuyền.
6. Tổng hợp coverage, evidence và risk còn lại.
7. Sign-off hoặc block release theo policy.

Regression có thể chạy trước hoặc song song trong một số pipeline, nhưng confirmation result phải được báo riêng. Nếu bản sửa chưa qua confirmation, không được trình bày regression xanh như bằng chứng rằng defect đã fixed.

## 26. Kết quả confirmation testing

Các trạng thái thường dùng:

| Kết quả | Ý nghĩa |
|---|---|
| PASS / FIX CONFIRMED | Điều kiện defect đã được kiểm tra và không còn tái hiện; expected behavior đạt |
| FAIL / STILL REPRODUCIBLE | Defect vẫn tái hiện hoặc expected behavior chưa đạt |
| BLOCKED | Không thể kiểm tra do build, môi trường, dữ liệu hoặc dependency |
| INCONCLUSIVE | Evidence không đủ hoặc test không chứng minh được kết quả |
| NOT RUN | Chưa thực thi |

Nếu test fail vì environment không sẵn sàng, không ghi “defect vẫn tồn tại”. Nếu test PASS với dữ liệu khác điều kiện reproduction, ghi rõ giới hạn và chưa xác nhận toàn bộ defect nếu thiếu điều kiện cốt lõi.

## 27. Kết quả regression testing

Regression report cần thể hiện:

- Suite và test case đã chọn.
- Lý do chọn và impact area.
- Test đã thực thi, skipped, blocked hoặc reused.
- Pass/fail theo từng case.
- Defect mới hoặc defect tái xuất.
- Build/environment/data version.
- Coverage và phần chưa chạy.
- Rủi ro còn lại.
- Người review/sign-off.

Regression PASS có nghĩa các test đã thực thi đạt oracle trong phạm vi được báo cáo. Nó không chứng minh toàn bộ hệ thống không có defect. Nêu rõ scope để tránh hiểu quá mức.

## 28. Xử lý khi confirmation pass nhưng regression fail

Đây là kết quả có thể xảy ra và cần phân tích riêng:

- Defect ban đầu đã được sửa.
- Thay đổi tạo side effect ở chức năng khác.
- Regression test có fixture hoặc environment không ổn định.
- Regression test phát hiện defect cũ không liên quan.
- Regression test có expected không còn phù hợp với contract mới.

Không tự động reopen defect ban đầu nếu failure mới không cùng nguyên nhân. Tạo hoặc liên kết defect phù hợp, đánh giá release impact và giữ confirmation result độc lập.

## 29. Xử lý khi confirmation fail nhưng regression pass

Regression suite có thể không bao phủ điều kiện defect hoặc test case liên quan bị skip. Khi confirmation fail:

- Giữ defect ở trạng thái chưa xác nhận fix.
- Kiểm tra đúng build đã deploy chưa.
- Xác minh reproduction data và steps.
- Kiểm tra test oracle và environment.
- Đọc log/trace và actual state.
- Ghi lại evidence của lần fail sau fix.

Regression pass không thay thế confirmation. Không đóng defect chỉ vì phần còn lại của suite xanh.

## 30. Flaky test trong confirmation và regression

Một confirmation test flaky khiến trạng thái defect không rõ. Một regression test flaky làm giảm độ tin cậy của gate.

Khi gặp flaky:

- Lưu tất cả attempt, không chỉ attempt cuối.
- Ghi seed, order, parallelism và environment.
- Kiểm tra shared state và background work.
- Kiểm tra external dependency và timeout.
- Tái hiện có kiểm soát.
- Phân biệt harness issue với race condition trong sản phẩm.
- Đặt owner và thời hạn xử lý quarantine nếu policy cho phép.

Không đánh dấu FIX CONFIRMED chỉ vì retry lần sau PASS nếu lần đầu vẫn fail và nguyên nhân chưa được giải thích. Với test bị quarantine, report phải thể hiện rõ phần coverage bị mất.

## 31. Defect workflow và traceability

Một defect có thể có các trạng thái như:

~~~text
NEW
 |
 v
TRIAGED
 |
 v
IN_PROGRESS
 |
 v
FIX_READY
 |
 v
CONFIRMATION_TESTING
 |              |
 | PASS         | FAIL
 v              v
REGRESSION   REOPENED
TESTING
 |
 v
VERIFIED / READY_FOR_RELEASE
~~~

Tên trạng thái phụ thuộc defect tool/process. Điều quan trọng là lưu liên kết:

- Defect ID.
- Original failing run.
- Fix commit/build.
- Confirmation run và result.
- Regression run và scope.
- New defect nếu có.
- Evidence/report.
- Owner và approval.

Không chuyển defect sang verified chỉ dựa vào thông báo developer đã sửa. Cần evidence từ test phù hợp với acceptance criteria.

## 32. Ví dụ report phân biệt hai hoạt động

~~~yaml
verification:
  defect_id: DEF-2381
  fix_build: build-4.8.2
  commit: 4a81d9c

  confirmation:
    test_case_id: CASE-AUTH-017
    result: PASS
    expected: SUPPORT can update permitted profile fields
    actual: SUPPORT can update permitted profile fields
    evidence: confirmation-report-42

  regression:
    suite_id: SUITE-AUTH-REGRESSION
    selected_cases:
      - CASE-AUTH-003
      - CASE-AUTH-008
      - CASE-AUTH-021
      - CASE-TENANT-004
    result: PASS
    skipped_cases:
      - CASE-AUTH-099
    skip_reason: Not applicable to changed policy path

  residual_risk:
    statement: Full cross-region compatibility suite not run
    owner: release-test-lead
~~~

Ví dụ này cho thấy confirmation và regression có kết quả, scope và evidence riêng. Giá trị chỉ minh họa; dữ liệu thực phải lấy từ run report. Nếu suite có skipped cases, ghi lý do và risk tương ứng.

## 33. Tiêu chí đóng defect và release gate

Trước khi đóng defect hoặc cho phép release, xác định:

- Confirmation test đã PASS trên đúng build.
- Regression scope được chọn theo impact/risk.
- Regression failure đã được phân loại và xử lý.
- Defect mới có owner và severity.
- Skipped/blocked test có lý do và approval.
- Evidence đã được lưu và liên kết.
- Build/environment/data version rõ.
- Residual risk được chấp nhận bởi người có thẩm quyền.
- Required full regression hoặc non-functional suite đã hoàn tất theo release policy.

Không mặc định mọi defect đều cần full regression. Nhưng defect có blast radius lớn, thay đổi shared component, security boundary, schema hoặc critical workflow có thể cần scope rộng hơn.

## 34. Duy trì confirmation và regression trong CI/CD

Một pipeline có thể phân lớp:

- **Per-commit:** unit/component test nhanh và confirmation test liên quan khi có defect fix.
- **Pull request:** change-based regression và contract test.
- **Nightly:** regression suite rộng, integration và data validation.
- **Pre-release:** critical user journey, compatibility, security và non-functional suite theo risk.
- **Scheduled:** soak, recovery, performance trend và các suite tốn thời gian.

Test selection nên có traceability và được review. Pipeline cần báo riêng confirmation result và regression result. Cache hoặc task skip phải được hiển thị; không tính test result reuse là test đã thực thi mới.

Giữ test case ổn định, dữ liệu cô lập, môi trường version hóa và report liên kết với build. Theo dõi regression duration, failure rate, flaky rate, coverage theo requirement và số defect tái xuất.

## 35. Checklist sau khi có bản sửa

~~~markdown
# Confirmation and regression checklist

## Before execution
- [ ] Defect ID và reproduction steps đã được xác nhận
- [ ] Build/commit chứa bản sửa đã được xác minh
- [ ] Environment, data, role và configuration phù hợp
- [ ] Expected behavior có nguồn từ requirement/contract
- [ ] Regression impact area và selection rationale đã được ghi

## Confirmation testing
- [ ] Chạy lại điều kiện đã gây defect
- [ ] Kiểm tra expected và actual tại đúng điểm nghiệp vụ
- [ ] Kiểm tra biến thể trực tiếp liên quan nếu cần
- [ ] Lưu evidence và request/trace reference
- [ ] Ghi PASS, FAIL, BLOCKED hoặc INCONCLUSIVE đúng nghĩa

## Regression testing
- [ ] Chọn test theo change/dependency/risk/coverage
- [ ] Kiểm tra caller, consumer và shared component
- [ ] Kiểm tra positive và negative behavior liên quan
- [ ] Ghi test executed, skipped, blocked và reused
- [ ] Triage failure mới hoặc defect tái xuất

## Closure and release
- [ ] Confirmation result được báo riêng
- [ ] Regression scope và residual risk được báo cáo
- [ ] Defect mới có owner và severity
- [ ] Evidence liên kết với build và run
- [ ] Required sign-off đã hoàn tất
- [ ] Test mới phù hợp đã được thêm vào regression suite
~~~

Checklist cần điều chỉnh theo quy trình defect, loại sản phẩm và release policy của nhóm.

## 36. Nguyên tắc kết luận

Confirmation testing xác minh bản sửa đã xử lý defect cụ thể theo điều kiện và expected behavior được mô tả. Regression testing kiểm tra các behavior khác có thể bị ảnh hưởng bởi thay đổi. Một hoạt động tập trung vào lỗi đã biết; hoạt động còn lại tập trung vào side effect và rủi ro của thay đổi.

Sau khi có bản sửa, cần xác minh đúng build, tái tạo điều kiện defect, chạy confirmation và sau đó thực hiện regression scope theo impact analysis. Kết quả phải tách biệt: confirmation PASS không đồng nghĩa regression PASS; regression PASS không chứng minh defect đã được sửa nếu confirmation chưa chạy hoặc không đạt.

Chuỗi truy vết nên duy trì từ **original failure → defect/reproduction → fix commit/build → confirmation result → impact analysis → regression selection/result → evidence → residual risk/sign-off**. Khi giữ hai mục tiêu và hai kết quả riêng, nhóm có thể xác nhận bản sửa chính xác, phát hiện side effect và đưa ra quyết định release dựa trên bằng chứng.
