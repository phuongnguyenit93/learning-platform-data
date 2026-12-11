# Giữ phạm vi kiểm tra toàn diện khi lựa chọn test theo thay đổi chưa đủ tin cậy

Chạy toàn bộ test suite sau mỗi thay đổi có thể tốn thời gian, nhưng chỉ chạy những test được hệ thống impact analysis chọn ra cũng có rủi ro: một thay đổi tưởng như cục bộ có thể ảnh hưởng tới module dùng chung, schema, cấu hình, contract hoặc luồng bất đồng bộ mà bản đồ phụ thuộc chưa mô tả đầy đủ. Nếu dữ liệu lựa chọn test thiếu hoặc lỗi thời, pipeline có thể xanh vì đã bỏ qua đúng test có khả năng phát hiện regression.

Mục tiêu của lựa chọn test theo thay đổi là rút ngắn feedback mà vẫn giữ mức bảo vệ phù hợp với rủi ro. Khi độ tin cậy của change impact analysis chưa đủ, nhóm cần duy trì phạm vi kiểm tra rộng: chạy các suite bắt buộc, mở rộng sang dependency gián tiếp và component dùng chung, đồng thời giữ full regression ở những checkpoint đã định. **Không được xem “không tìm thấy test liên quan” là bằng chứng rằng không có rủi ro** nếu mapping, discovery hoặc dependency graph chưa đáng tin.

Bài viết trình bày cách đánh giá độ tin cậy của test selection, xác định thay đổi có phạm vi rộng, thiết kế các tầng regression, đặt điều kiện fallback sang suite lớn hoặc full suite, xử lý trường hợp dữ liệu impact analysis thiếu và đo lường khả năng phát hiện regression bị bỏ sót trong CI/CD.

## 1. Vì sao lựa chọn test theo thay đổi có thể bỏ sót regression?

Selective test execution dùng thông tin thay đổi trong source, dependency graph, ownership hoặc coverage mapping để chọn một tập test được cho là liên quan. Cách này hữu ích khi repository lớn và test suite có thời gian chạy dài. Tuy nhiên, mối quan hệ giữa một file thay đổi và behavior bị ảnh hưởng thường không đơn giản.

Một thay đổi có thể lan qua:

- Hàm hoặc module được nhiều component gọi.
- Interface, DTO, schema, event hoặc API contract.
- Cấu hình build, dependency injection và feature flag.
- Database migration, query, index hoặc dữ liệu dùng chung.
- Authentication, authorization, logging và error handling dùng xuyên hệ thống.
- Background job, queue consumer và workflow bất đồng bộ.
- Runtime, browser, container image hoặc thư viện nền tảng.
- Test fixture, mock, test harness và chính logic discovery.

Nếu test mapping chỉ ghi quan hệ trực tiếp giữa file và test, nó có thể bỏ qua tác động xuyên lớp hoặc qua runtime configuration.

### 1.1. “Không được chọn” khác với “đã kiểm tra và Pass”

Một test không xuất hiện trong selected list có thể vì:

- Không liên quan thật.
- Dependency map không có quan hệ.
- Coverage metadata chưa cập nhật.
- Test discovery thất bại.
- Filter hoặc tag cấu hình sai.
- File thay đổi không được nhận diện.
- Dynamic test được tạo lúc runtime nhưng chưa materialize.
- Một module hoặc generated source nằm ngoài phạm vi phân tích.

Vì vậy cần phân biệt trạng thái NOT_SELECTED, NOT_DISCOVERED, EXCLUDED, SKIPPED và PASSED. Chỉ PASSED mới chứng minh test đã thực thi và đạt điều kiện.

### 1.2. Tối ưu thời gian không được làm mất mục tiêu regression

Selective testing là một chiến lược chọn tập con từ phạm vi regression đã định. Nó không thay đổi yêu cầu chất lượng hoặc support policy. Nếu chưa đủ bằng chứng để thu hẹp tập con, phải giữ phạm vi rộng hơn.

## 2. Xác định phạm vi regression chuẩn

Trước khi quyết định test nào có thể bỏ qua trong một run, cần xác định tập test chuẩn mà sản phẩm phải được bảo vệ.

### 2.1. Regression baseline

Regression baseline là danh sách suite/test được xem là cần thiết cho một loại thay đổi, release hoặc component. Baseline có thể gồm:

- Smoke tests bắt buộc.
- Unit và component tests của module thay đổi.
- Contract tests ở ranh giới provider/consumer.
- Integration tests cho dependency liên quan.
- End-to-end tests cho workflow trọng yếu.
- Security, migration, performance hoặc compatibility suites theo risk policy.

Baseline phải có version và owner. Không nên để một job tự suy ra phạm vi đầy đủ từ các test đã được phát hiện trong lần chạy hiện tại.

### 2.2. Phân biệt phạm vi sản phẩm và phạm vi execution

Phạm vi sản phẩm xác định behavior, component và workflow cần được bảo vệ. Phạm vi execution xác định test cụ thể, target configuration và environment được chạy.

Một workflow có thể cần kiểm tra trên nhiều runtime hoặc database. Khi matrix được yêu cầu, mỗi tổ hợp hợp lệ là một execution target riêng; không được coi một lần Pass trên JDK 21 là bằng chứng cho JDK 17 nếu support policy yêu cầu cả hai.

### 2.3. Bảo vệ test bắt buộc

Một số test cần chạy bất kể diff có vẻ nhỏ:

- Smoke test cho workflow cốt lõi.
- Contract test cho API hoặc event được hỗ trợ.
- Test migration/schema khi thay đổi database.
- Security test cho authentication/authorization boundary.
- Test của component dùng chung hoặc thư viện nền tảng.
- Regression test gắn với defect nghiêm trọng đã sửa.
- Test được release policy yêu cầu.

Các test này nên được khai báo như mandatory suite, độc lập với impact selection.

## 3. Các nguồn dữ liệu để lựa chọn test

Một quyết định selection đáng tin cậy cần nhiều nguồn dữ liệu, không chỉ danh sách file thay đổi.

### 3.1. Source diff

Source diff cho biết file, symbol hoặc module đã thay đổi. Cần nhận diện:

- File được thêm, sửa, xóa hoặc đổi tên.
- Rename detection và generated source.
- Thay đổi ngoài source như build script, lockfile, schema và config.
- Thay đổi submodule hoặc shared library.
- File bị thay đổi bởi code generation.

Nếu diff không được tạo đúng base commit hoặc bỏ qua submodule, selection có thể thiếu ngay từ đầu.

### 3.2. Dependency graph

Dependency graph mô tả quan hệ gọi, import, inject, publish/subscribe, schema reference hoặc runtime dependency. Cần xét cả dependency gián tiếp và chiều dữ liệu.

Ví dụ, thay đổi một shared date utility có thể ảnh hưởng billing, reporting và scheduling dù các module đó không import trực tiếp file vừa đổi.

### 3.3. Test-to-code coverage mapping

Coverage mapping liên kết test với class, method, package, endpoint, event hoặc workflow mà test đã thực sự chạm tới. Mapping cần ghi commit/build và cách thu thập để tránh dùng dữ liệu coverage cũ cho code mới.

Coverage không chứng minh một test kiểm tra đúng assertion; nó chỉ là một tín hiệu về vùng code được thực thi.

### 3.4. Ownership và component catalog

Metadata owner giúp xác định nhóm chịu trách nhiệm cho module, service, schema hoặc platform capability. Component catalog giúp nhận diện shared service, common library và cross-cutting component.

Nếu file không có owner hoặc thuộc vùng dùng chung, nên mở rộng phạm vi selection và yêu cầu review.

### 3.5. Runtime và configuration metadata

Một thay đổi config, feature flag, build plugin, environment variable hoặc dependency version có thể ảnh hưởng behavior dù source code không đổi. Selection phải đọc các manifest và lockfile liên quan, không chỉ quét phần mở rộng source.

### 3.6. Defect history và risk signals

Lịch sử defect, flaky test, incident, change failure và test failure theo component giúp tăng trọng số cho khu vực rủi ro. Một module từng gây regression nghiêm trọng nên có phạm vi bảo vệ rộng hơn khi thay đổi.

## 4. Đánh giá độ tin cậy của change impact analysis

Trước khi thu hẹp test scope, cần xác định hệ thống có đủ dữ liệu để đưa ra quyết định hay không.

### 4.1. Các câu hỏi về độ tin cậy

- Base commit và head commit có được xác định đúng không?
- Mọi thay đổi source, config, schema, build và generated artifact đã được nhận diện chưa?
- Dependency graph có được cập nhật theo commit hiện tại không?
- Coverage mapping có đại diện cho test suite hiện hành không?
- Dynamic và parameterized tests có identity đầy đủ không?
- Test discovery có hoàn tất không?
- Shared component và cross-service dependency có được mô hình hóa không?
- Có test nào bị disable, quarantine hoặc exclude mà không có lý do hợp lệ không?
- Selection manifest có thể giải thích vì sao mỗi test được chọn hoặc bỏ qua không?

Nếu một câu hỏi quan trọng chưa trả lời được, không nên giả định impact analysis chính xác.

### 4.2. Trạng thái confidence

Có thể dùng các trạng thái:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| High confidence | Diff đầy đủ, graph và mapping mới, discovery thành công, không có thay đổi cross-cutting chưa phân tích. | Có thể chạy selective suite theo policy. |
| Medium confidence | Một phần metadata thiếu nhưng phạm vi ảnh hưởng vẫn có thể giới hạn bằng owner/risk review. | Mở rộng sang suite của component và dependency lân cận. |
| Low confidence | Graph stale, discovery thiếu, thay đổi rộng hoặc chưa xác định impact. | Chạy regression suite rộng hoặc full suite. |
| Invalid analysis | Base/head sai, diff lỗi, manifest không nhất quán hoặc discovery thất bại. | Không dùng selection result; dừng planning hoặc chạy fallback đã định nghĩa. |

### 4.3. Confidence không chỉ là một con số

Có thể tạo điểm confidence từ nhiều tín hiệu, nhưng không nên để một score cao che khuất một điều kiện bắt buộc bị thiếu. Ví dụ dependency graph rất mới không bù được việc test discovery thất bại. Các hard gate như manifest hợp lệ, discovery hoàn tất và diff đầy đủ phải được kiểm tra trước khi tính confidence.

### 4.4. Lưu lý do và nguồn dữ liệu

Mỗi selection run cần lưu:

- Base/head commit.
- Diff parser/version.
- Dependency graph revision.
- Coverage mapping revision.
- Test inventory revision.
- Selection policy revision.
- Confidence state và lý do.
- Mandatory suite và risk expansion.
- Danh sách selected và not-selected cùng reason code.

Điều này giúp review selection sau khi một regression bị phát hiện.

## 5. Phân loại thay đổi theo phạm vi ảnh hưởng

Không phải mọi thay đổi đều có cùng khả năng lan truyền. Phân loại change type giúp đặt mức regression phù hợp.

### 5.1. Thay đổi cục bộ

Ví dụ: sửa logic private trong một module không có public contract, không thay schema, config hoặc shared utility. Nếu mapping đầy đủ, có thể chạy test của module, dependency gần và suite bắt buộc.

### 5.2. Thay đổi interface hoặc contract

Ví dụ: thay request/response DTO, API endpoint, event schema, public method hoặc message format. Phải chạy contract tests cho producer và consumer liên quan, compatibility tests theo support policy và integration tests ở boundary.

Không chỉ chạy test trong package chứa file DTO.

### 5.3. Thay đổi cross-cutting

Ví dụ: logging, security filter, transaction wrapper, serialization, error handler, date/time utility, common library hoặc dependency injection. Các thay đổi này có thể ảnh hưởng nhiều service. Cần chạy suite theo component catalog và regression rộng hơn.

### 5.4. Thay đổi cấu hình hoặc build

Thay đổi build plugin, dependency lockfile, compiler flag, container image, CI script, feature flag hoặc environment variable có thể tác động đến toàn bộ module. Phải xác định phạm vi theo consumer của cấu hình đó và thường mở rộng test scope.

### 5.5. Thay đổi dữ liệu và migration

Schema migration, index, constraint, seed, backfill hoặc query plan cần test migration từ trạng thái dữ liệu cũ, ứng dụng cũ/mới nếu rollout lệch phiên bản và regression của các workflow đọc/ghi liên quan.

### 5.6. Thay đổi test infrastructure

Sửa test runner, fixture framework, browser setup, mock server, test discovery hoặc sharding có thể làm thay đổi kết quả của cả suite. Chạy test platform validation và một phạm vi regression rộng để kiểm tra rằng test vẫn được phát hiện và thực thi đúng.

## 6. Mở rộng từ file thay đổi sang dependency closure

Chỉ chọn test chạm trực tiếp file thay đổi thường không đủ. Cần mở rộng qua dependency graph theo hướng phù hợp.

### 6.1. Direct impact

Đầu tiên lấy test có coverage hoặc mapping trực tiếp tới symbol/module thay đổi. Đây là tập khởi đầu, không phải tập cuối cùng.

### 6.2. Transitive impact

Mở rộng sang:

- Caller của API/method đã thay đổi.
- Callee hoặc dependency được thay thế.
- Consumer của event/schema.
- Service đọc dữ liệu được ghi bởi component thay đổi.
- Component dùng chung cùng thư viện hoặc config.
- Workflow kết hợp các module liên quan.

Cần xác định chiều phụ thuộc theo behavior, không chỉ theo import graph.

### 6.3. Boundary expansion

Với thay đổi ở ranh giới service, thêm contract tests, integration tests và smoke tests cho workflow qua boundary. Với database, thêm test đọc/ghi, migration và compatibility của schema.

### 6.4. Risk expansion

Thêm test theo lịch sử defect, criticality, data sensitivity, traffic và khả năng rollback. Một thay đổi nhỏ trong authorization hoặc payment boundary vẫn có thể yêu cầu test rộng.

### 6.5. Giới hạn số hop không được tùy tiện

Giới hạn graph traversal ở một hoặc hai hop có thể giảm số test nhưng cũng bỏ qua dependency xa. Nếu dùng hop limit, cần chứng minh graph có đủ quan hệ, giữ mandatory tests và có full regression safety net. Với shared library hoặc event chain, có thể cần closure rộng hơn.

## 7. Dùng test coverage mapping đúng cách

Coverage mapping giúp biết test nào thực thi vùng code nào, nhưng cần hiểu giới hạn của dữ liệu.

### 7.1. Coverage theo build

Coverage cần gắn với commit/build, test inventory và environment. Không lấy mapping từ một build cũ khi code hoặc test đã đổi đáng kể.

### 7.2. Coverage không chứng minh assertion có giá trị

Một test có thể thực thi method nhưng không kiểm tra kết quả. Do đó kết hợp coverage với test ownership, assertion quality, contract mapping và defect history.

### 7.3. Coverage thiếu phải làm giảm confidence

Nếu một package có nhiều code không được test mapping bao phủ, thay đổi trong package đó không thể được selection an toàn chỉ dựa trên coverage. Mở rộng suite hoặc yêu cầu bổ sung mapping trước khi cho phép selective-only gate.

### 7.4. Thu coverage trong các run đại diện

Nightly hoặc scheduled full regression có thể cập nhật coverage mapping. Cần ghi lại test version, commit, environment và test result để loại bỏ mapping từ test không hoàn tất hoặc run lỗi.

### 7.5. Theo dõi coverage drift

Khi source code tăng nhưng coverage mapping không thay đổi, có thể mapping đã stale hoặc test chưa bao phủ phần mới. Dùng drift làm tín hiệu cần review.

## 8. Thiết kế các tầng phạm vi kiểm tra

Thay vì chỉ có “test liên quan” và “toàn bộ test”, nên thiết kế các mức mở rộng có quy tắc.

| Tầng | Phạm vi | Dùng khi |
|---|---|---|
| Tier 0 | Smoke và mandatory gates | Mọi thay đổi. |
| Tier 1 | Test trực tiếp của module thay đổi | Change cục bộ, mapping tin cậy. |
| Tier 2 | Dependency closure và contract boundary | Có dependency gián tiếp hoặc thay interface. |
| Tier 3 | Component/integration regression rộng | Shared component, config, data hoặc confidence trung bình/thấp. |
| Tier 4 | Full regression suite | Impact analysis không tin cậy, thay đổi cross-cutting hoặc release gate. |

Các tầng không thay thế lẫn nhau. Tier 2 bao gồm Tier 0 và các test bắt buộc theo policy. Full regression cũng phải bao gồm mandatory tests và các execution target cần thiết.

### 8.1. Tier 0 luôn chạy

Smoke test kiểm tra hệ thống có thể khởi động và các workflow trọng yếu có thể hoạt động. Nó không đủ để chứng minh regression đã được kiểm tra đầy đủ.

### 8.2. Tier 1 chỉ dành cho thay đổi có ranh giới rõ

Nếu thay đổi private implementation và graph/mapping đầy đủ, test module có thể là feedback nhanh đầu tiên. Nhưng merge/release policy có thể vẫn yêu cầu Tier 2 hoặc Tier 3.

### 8.3. Tier 2 bảo vệ dependency và contract

Chạy test của caller, consumer, provider, integration boundary và workflow trực tiếp bị ảnh hưởng. Đây thường là mức cần thiết cho thay đổi interface hoặc shared dependency.

### 8.4. Tier 3 giữ phạm vi rộng khi còn bất định

Dùng khi change impact chưa đủ chắc chắn nhưng có thể xác định vùng component hoặc domain liên quan. Bao gồm các suite liên quan theo ownership, data flow và risk.

### 8.5. Tier 4 là fallback rõ ràng

Khi graph, mapping hoặc discovery không đáng tin; khi thay đổi build/config/runtime diện rộng; hoặc khi release policy yêu cầu, chạy full regression. Không để job tự hạ tier chỉ vì full suite tốn thời gian.

## 9. Quy tắc fallback khi impact analysis chưa đủ tin cậy

Fallback phải được định nghĩa trước trong pipeline, không phụ thuộc vào quyết định tùy hứng của người chạy.

### 9.1. Các điều kiện bắt buộc mở rộng

Chuyển sang suite rộng hơn hoặc full regression khi:

- Không xác định được base commit hoặc diff đầy đủ.
- Dependency graph quá cũ hoặc thiếu component.
- Coverage mapping không có cho vùng thay đổi.
- Test discovery lỗi hoặc inventory giảm bất thường.
- Thay đổi public API, schema, event hoặc shared library.
- Thay đổi build, dependency, runtime, runner image hoặc test harness.
- Có migration, data backfill hoặc thay đổi transaction boundary.
- Có security/authentication/authorization change.
- Có nhiều module/service cùng thay đổi và chưa có impact map.
- Có defect nghiêm trọng liên quan vùng thay đổi.
- Selection manifest không giải thích được test bị bỏ qua.

### 9.2. Fallback theo mức độ

- Thiếu mapping ở một module: chạy toàn bộ suite của module và dependency trực tiếp.
- Thiếu graph cho shared component: chạy suite của mọi consumer đã biết và component regression.
- Diff hoặc discovery không hợp lệ: không dùng selection result; chạy full suite nếu có thể xác định inventory an toàn, nếu không thì dừng planning.
- Thay đổi cross-cutting hoặc release-critical: chạy full regression theo policy.

### 9.3. Fallback không được biến thành skip

Nếu full suite không thể chạy vì hạ tầng hoặc quota, đánh dấu run INCOMPLETE/BLOCKED và ghi rõ phần chưa được xác minh. Không báo Pass hoặc coi các test chưa chạy là không liên quan.

### 9.4. Exemption phải có phê duyệt

Nếu có lý do không thể chạy full regression, cần ghi người phê duyệt, phạm vi test được miễn, rủi ro còn lại, thời hạn và kế hoạch chạy bù. Exemption không làm test thành Pass.

## 10. Quy trình selection từ diff đến execution manifest

Một pipeline rõ ràng giúp selection có thể kiểm tra và tái lập.

### 10.1. Các bước lập kế hoạch

1. Xác định base commit và head commit.
2. Tạo diff đầy đủ, bao gồm rename, delete, generated source và config.
3. Phân loại change type.
4. Kiểm tra revision và freshness của dependency graph.
5. Kiểm tra test inventory và discovery.
6. Lấy direct impact từ coverage và dependency mapping.
7. Tính dependency closure và boundary expansion.
8. Bổ sung mandatory suite và risk-based tests.
9. Đánh giá confidence và áp dụng fallback nếu cần.
10. Sinh immutable selection manifest.
11. Validate manifest và expected execution count.
12. Dispatch worker và lưu kết quả theo execution identity.

### 10.2. Pseudocode minh họa

~~~text
if diff_is_invalid or test_discovery_failed:
    stop_planning_or_use_verified_full_inventory()
else:
    selected = mandatory_tests()
    selected += direct_impact_tests(changed_symbols)
    selected += transitive_dependency_tests(changed_components)
    selected += contract_and_boundary_tests(change_types)
    selected += risk_based_tests(defect_history, criticality)

    confidence = assess(
        diff_completeness,
        graph_freshness,
        coverage_freshness,
        inventory_completeness,
        change_scope
    )

    if confidence == LOW:
        selected += broad_component_regression()
    if confidence == INVALID or change_is_cross_cutting:
        selected = full_regression_inventory()

    validate_selection_manifest(selected)
    execute_and_reconcile(selected)
~~~

Đây là khung logic. Ngưỡng confidence, loại suite và fallback cụ thể phải được quản lý trong policy version hóa.

### 10.3. Manifest cần lưu gì?

- Run ID, commit và build digest.
- Base/head commit.
- Changed files/symbols và change classification.
- Graph/coverage/inventory revision.
- Selection policy revision.
- Confidence state và fallback reason.
- Mandatory, selected và not-selected test IDs.
- Reason code cho từng test.
- Target configuration, shard và expected count.
- Manifest checksum.

### 10.4. Không thay manifest sau khi dispatch

Nếu phát hiện thiếu test sau khi worker đã chạy, tạo manifest revision hoặc supplemental run có liên kết tới run gốc. Không sửa lặng lẽ expected set khiến reconciliation mất ý nghĩa.

## 11. Những loại thay đổi cần phạm vi regression rộng

Một số thay đổi có ảnh hưởng rộng theo bản chất, kể cả khi diff nhỏ.

### 11.1. Public API và schema

Thêm field, đổi nullability, enum, pagination, error response hoặc authentication header có thể ảnh hưởng consumer cũ. Chạy contract verification và compatibility matrix của các consumer còn được hỗ trợ.

### 11.2. Database và persistence

Migration, index, constraint, transaction isolation, ORM mapping hoặc query change cần test đọc/ghi, migration từ dữ liệu cũ, rollback/forward-fix theo policy và workflow phụ thuộc.

### 11.3. Authentication và authorization

Thay middleware, token validation, role mapping hoặc policy engine ảnh hưởng nhiều endpoint. Chạy security suite và test quyền theo các role/tenant liên quan, không chỉ test endpoint được sửa.

### 11.4. Shared library và framework

Thay common utility, serializer, logging, HTTP client, retry policy hoặc dependency injection có thể tác động toàn bộ consumer. Dùng component catalog để xác định phạm vi rộng.

### 11.5. Build và dependency lockfile

Nâng compiler, runtime, plugin hoặc dependency có thể thay behavior ở nhiều module dù source không đổi. Chạy build validation và regression trên các target runtime được hỗ trợ.

### 11.6. Feature flags và cấu hình

Một flag có thể điều khiển nhiều workflow hoặc service. Cần test cả trạng thái bật/tắt và rollout combinations quan trọng. Nếu mapping flag-to-component thiếu, mở rộng regression.

### 11.7. Event và asynchronous workflow

Thay schema, routing key, retry, consumer group hoặc ordering semantics cần test producer/consumer, duplicate delivery, replay và eventual consistency.

### 11.8. Test platform và runner

Thay discovery, sharding, parallelism, fixture lifecycle hoặc report aggregation có thể làm test không chạy hoặc kết quả sai. Chạy platform self-tests và đối chiếu expected inventory với actual executions trước khi tin vào selective results.

## 12. Kết hợp mandatory, impact-based và risk-based selection

Một lựa chọn an toàn không chỉ dùng một thuật toán.

### 12.1. Mandatory tests

Luôn đưa vào tập test bắt buộc theo release, security, smoke và critical workflow policy.

### 12.2. Impact-based tests

Chọn test có quan hệ trực tiếp hoặc gián tiếp với changed components, symbols, contracts, schema và data flow.

### 12.3. Risk-based tests

Bổ sung test dựa trên:

- Criticality của workflow.
- Lịch sử defect và incident.
- Độ phức tạp của thay đổi.
- Số consumer/dependency.
- Khả năng rollback.
- Mức độ nhạy cảm của dữ liệu.
- Thay đổi runtime/configuration.
- Tần suất failure hoặc flaky history.

### 12.4. Scheduled broad regression

Chạy broad/full regression theo lịch, chẳng hạn nightly hoặc trước release. Scheduled run giúp phát hiện những dependency mà mapping hiện tại chưa mô hình hóa.

### 12.5. Không dùng test Pass cũ thay cho execution mới

Một test từng Pass trên commit trước không chứng minh build mới an toàn. Cache có thể dùng cho artifact bất biến nếu cache key chứa đầy đủ commit, dependency, config, test revision và target environment; kết quả selection vẫn phải thể hiện test nào thực sự được thực thi.

## 13. Quản lý excluded, disabled, skipped và quarantined tests

Các trạng thái này thường bị nhầm với test không liên quan.

### 13.1. Excluded

Test bị loại bởi filter hoặc selection rule. Phải lưu reason code và rule revision. Excluded không có nghĩa đã chạy.

### 13.2. Disabled

Test được discovery biết đến nhưng bị vô hiệu hóa bằng annotation hoặc configuration. Ghi owner, defect link, lý do và thời hạn review. Test disabled thuộc vùng thay đổi có thể làm giảm confidence của selection.

### 13.3. Skipped

Test được phát hiện hoặc lên lịch nhưng không thực thi do điều kiện runtime. Ghi skip reason và phase. Nếu test mandatory bị skip, run không đạt gate trừ khi có exemption hợp lệ.

### 13.4. Quarantined

Test flaky được tách khỏi release gate nhưng vẫn cần chạy trong job theo dõi. Quarantine phải có owner, issue, expiry/review date và điều kiện quay lại suite chính.

### 13.5. Missing result

Test có trong manifest nhưng không có terminal result là missing, lost hoặc incomplete. Không được tự chuyển thành excluded hoặc skipped sau khi run kết thúc.

## 14. Tổ chức CI/CD theo nhiều checkpoint

Không nhất thiết chạy full suite ở mọi bước, nhưng phải chỉ rõ checkpoint nào cung cấp mức bảo vệ nào.

| Checkpoint | Phạm vi gợi ý | Mục tiêu |
|---|---|---|
| Pull request | Mandatory + direct impact + dependency boundary | Feedback nhanh, phát hiện lỗi gần thay đổi. |
| Merge/main | Component/integration regression rộng theo confidence | Xác nhận thay đổi trong bối cảnh tích hợp. |
| Nightly | Broad hoặc full regression, compatibility matrix | Phát hiện tương tác xa và drift. |
| Pre-release | Full required regression + security/compatibility gates | Chứng minh điều kiện phát hành. |
| Post-deploy | Smoke và critical workflow verification | Xác nhận môi trường triển khai thực tế. |

### 14.1. PR gate không phải release evidence duy nhất

PR có thể dùng selective suite để phản hồi nhanh. Release vẫn cần suite theo policy, đặc biệt khi impact analysis chưa được chứng minh đầy đủ.

### 14.2. Merge queue và thay đổi tích lũy

Nhiều PR riêng lẻ có thể tương tác khi merge cùng nhau. Selection trên từng PR không luôn phát hiện conflict giữa các thay đổi. Chạy integration regression trên merge result hoặc merge queue.

### 14.3. Nightly cập nhật mapping

Scheduled full run cung cấp coverage, duration và failure history mới. Cập nhật mapping sau khi xác minh run hoàn tất và test inventory đúng.

### 14.4. Post-deploy không thay thế pre-release

Smoke test sau deploy chỉ kiểm tra một tập behavior quan trọng trên môi trường mới. Nó không thay thế regression cần thiết trước khi phát hành.

## 15. Thực thi song song và bảo đảm không bỏ sót test

Khi phạm vi được mở rộng, scheduler phải thực thi đủ test và báo cáo chính xác trạng thái.

### 15.1. Selection manifest là nguồn expected

Manifest liệt kê test/execution unit cần chạy, target configuration và reason. Mỗi test có identity ổn định; parameterized invocation và matrix configuration cần được phân biệt.

### 15.2. Sharding không được thay đổi phạm vi

Sharding chỉ phân chia execution units giữa worker. Tổng số unit sau sharding phải bằng expected count trong manifest. Worker không tự áp dụng filter khác với planner.

### 15.3. Reconciliation sau khi chạy

Đối chiếu:

- Expected execution units.
- Assigned units.
- Started units.
- Completed units.
- Failed, skipped, cancelled và missing units.
- Retry attempts và reruns.

Run chỉ được coi là complete khi mọi expected unit có trạng thái terminal được giải thích.

### 15.4. Worker failure và rerun

Khi worker mất kết nối, reclaim task theo lease và attempt policy. Giữ kết quả của attempt trước; rerun tạo attempt hoặc run mới có liên kết. Không ghi đè failure ban đầu bằng Pass sau retry.

### 15.5. Full regression bị chặn

Nếu full suite không chạy được do capacity hoặc infrastructure, report là BLOCKED/INCOMPLETE. Có thể chạy các suite ưu tiên để thu feedback, nhưng không được coi chúng là thay thế đầy đủ cho phạm vi bắt buộc.

## 16. Ví dụ quyết định giữ phạm vi regression rộng

### 16.1. Sửa một shared date utility

Diff chỉ có một file utility, nhưng utility được billing, reporting và scheduling dùng chung. Coverage map của reporting đã cũ.

Quyết định:

1. Chạy unit tests của utility.
2. Chạy test trực tiếp của billing và scheduling.
3. Mở rộng reporting suite vì mapping stale.
4. Chạy contract/integration tests cho luồng ngày và timezone.
5. Nếu không thể xác định đầy đủ consumer, chạy full regression ở checkpoint merge hoặc nightly.

Không chọn chỉ test của package chứa file thay đổi.

### 16.2. Thay đổi API response DTO

Provider thêm enum value và đổi nullability. Dependency graph chỉ cho thấy một consumer, nhưng registry có các client cũ còn được hỗ trợ.

Quyết định:

- Chạy provider unit/component tests.
- Verify tất cả consumer contracts còn hiệu lực.
- Chạy compatibility test provider-new/consumer-old.
- Chạy integration smoke cho workflow trọng yếu.
- Mở rộng matrix nếu contract inventory chưa đầy đủ.

### 16.3. Thay đổi CI test discovery

Một plugin test framework được nâng cấp và số test phát hiện giảm 18%.

Không coi 18 test biến mất là “không liên quan”. Dừng selection planning, so sánh inventory trước/sau, xác định test bị bỏ qua và chỉ tiếp tục khi discovery được xác minh. Nếu không khôi phục được inventory, không công bố run là Pass.

### 16.4. Sửa một điều kiện trong authorization filter

Diff nhỏ nhưng filter được dùng ở mọi endpoint. Chạy security regression theo role/tenant, contract và integration suite của các workflow trọng yếu. Không chỉ chạy test controller chứa file filter.

### 16.5. Thay đổi dependency version

Lockfile thay đổi một thư viện serialization dùng ở nhiều service. Mở rộng đến schema compatibility, consumer/provider contract và regression của các service dùng serializer. Nếu consumer map chưa đủ, chọn broad/full regression.

## 17. Đo lường hiệu quả và phát hiện selection bỏ sót

Selective testing chỉ đáng tin khi nhóm đo được chất lượng của quyết định chọn test, không chỉ thời gian tiết kiệm.

### 17.1. Metrics về phạm vi

- Số test expected, selected và executed.
- Tỷ lệ test có reason code.
- Số test bị excluded/disabled/quarantined.
- Số test missing result.
- Coverage mapping freshness.
- Dependency graph completeness.
- Số lần fallback sang broad/full suite.

### 17.2. Metrics về hiệu quả

- CI duration và feedback latency.
- Defect phát hiện bởi selective suite.
- Defect chỉ được phát hiện bởi broad/full regression.
- Escaped regression sau merge/release.
- Tỷ lệ selection được mở rộng sau review.
- Flaky rate theo tier và environment.

### 17.3. So sánh selective với full regression định kỳ

Trong scheduled run, có thể chạy full suite và so với selected set để đo những test bị bỏ qua có phát hiện failure hay không. Đây là cách kiểm tra chất lượng impact analysis, nhưng không nên giả định mọi failure chỉ xuất hiện trong full run đều do selection sai; cần phân tích môi trường và timing.

### 17.4. Selection miss

Selection miss xảy ra khi test không được chọn nhưng sau đó phát hiện regression liên quan tới thay đổi. Phân tích:

- Changed file/symbol có được nhận diện?
- Dependency graph có thiếu edge?
- Coverage mapping có stale?
- Change classification có sai?
- Test có assertion đủ mạnh?
- Regression có cần test mới?
- Fallback rule có bị bỏ qua?

Cập nhật mapping, policy và regression baseline sau mỗi selection miss.

### 17.5. Không tối ưu metric thời gian đơn lẻ

Giảm thời gian CI nhưng tăng escaped defect là trade-off không chấp nhận được nếu chưa có biện pháp kiểm soát. Theo dõi thời gian cùng defect escape, test coverage, missing execution và confidence state.

## 18. Checklist và decision matrix

### 18.1. Trước khi thu hẹp test scope

- [ ] Base/head commit và diff được xác định chính xác.
- [ ] Source, config, schema, build và generated changes đều được nhận diện.
- [ ] Test discovery hoàn tất, inventory không giảm bất thường.
- [ ] Dependency graph đúng revision và có shared component.
- [ ] Coverage mapping đủ mới và gắn với build.
- [ ] Dynamic/parameterized tests có identity.
- [ ] Mandatory suites đã được thêm.
- [ ] Contract, integration và risk-based tests đã được xem xét.
- [ ] Confidence state và lý do được ghi.
- [ ] Selection manifest có selected/not-selected reason.

### 18.2. Decision matrix

| Điều kiện | Phạm vi nên chạy |
|---|---|
| Diff nhỏ, graph/mapping/discovery đầy đủ, component cô lập | Mandatory + direct impact + dependency gần. |
| Thay public interface hoặc contract | Mandatory + provider/consumer contract + compatibility + integration boundary. |
| Shared library, security, config hoặc build change | Broad component regression; full regression nếu consumer map chưa đầy đủ. |
| Migration, schema hoặc data flow change | Migration + read/write + compatibility + workflow regression. |
| Graph/coverage stale hoặc thiếu | Suite của component và dependency rộng; full regression nếu không khoanh vùng chắc chắn. |
| Discovery lỗi hoặc manifest không hợp lệ | Dừng planning; chỉ chạy full suite khi inventory được xác minh. |
| Cross-cutting hoặc release-critical change | Full required regression theo policy. |
| Full suite bị block bởi hạ tầng | Ghi INCOMPLETE/BLOCKED, giữ evidence và lập kế hoạch chạy bù. |

### 18.3. Trong khi thực thi

- [ ] Worker chạy đúng manifest và target configuration.
- [ ] Shard assignment không bỏ sót execution unit.
- [ ] Attempt và retry history được giữ.
- [ ] Mandatory test không bị skip ngoài exemption.
- [ ] Artifact được gắn đúng run/test/attempt.
- [ ] Cancellation và worker loss được ghi rõ.

### 18.4. Sau khi thực thi

- [ ] Expected và actual execution count được đối chiếu.
- [ ] Missing result được điều tra.
- [ ] Selected, excluded, skipped và disabled được phân biệt.
- [ ] Confidence và fallback reason nằm trong report.
- [ ] Full/broad regression theo checkpoint đã hoàn tất hoặc có trạng thái block rõ.
- [ ] Selection miss và escaped defect được đưa vào review.
- [ ] Mapping, baseline và policy được cập nhật khi cần.

## Kết luận

Lựa chọn test theo thay đổi chỉ an toàn khi diff, dependency graph, coverage mapping, inventory và test discovery đủ tin cậy. Phạm vi regression cần bao gồm mandatory tests, test tác động trực tiếp, dependency gián tiếp, contract boundary và các test được chọn theo rủi ro. Khi thay đổi cross-cutting hoặc dữ liệu impact analysis thiếu, phải mở rộng sang suite rộng hơn hoặc full regression theo policy.

Một pipeline đáng tin cậy lưu selection manifest có version, lý do chọn/bỏ qua và confidence state; thực thi đúng expected set; đối chiếu mọi execution unit; và đánh dấu rõ run bị block hoặc incomplete. Scheduled broad/full regression giúp kiểm chứng chất lượng impact analysis và phát hiện selection miss. Nhờ vậy nhóm có thể rút ngắn feedback khi dữ liệu đủ tốt mà vẫn giữ phạm vi bảo vệ toàn diện khi chưa thể chứng minh test selection an toàn.
