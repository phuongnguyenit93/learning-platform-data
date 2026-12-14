# Tài liệu hóa quyết định và điều kiện xem xét lại cấu hình

Khi đưa phân tích tĩnh vào một dự án Java đã tồn tại nhiều năm, nhóm thường phải lựa chọn những điều kiện không hoàn hảo: có nên bật tất cả rule ngay từ đầu, giữ lại bao nhiêu cảnh báo cũ, có loại generated source khỏi một số kiểm tra hay không, JDK nào là chuẩn, module nào được quét trước, ai chịu trách nhiệm suppression và khi nào phải xem xét lại ngoại lệ. Những lựa chọn này ảnh hưởng trực tiếp đến **độ bao phủ phát hiện lỗi**, **tín hiệu của CI**, **chi phí xử lý nợ kỹ thuật** và **niềm tin của developer**.

Nếu quyết định chỉ nằm trong một cuộc họp hoặc một đoạn chat, vài tháng sau người khác khó biết vì sao một rule bị tắt, một thư mục bị exclude hoặc một warning được chấp nhận. Người nâng JDK có thể vô tình phá cấu hình; nhóm bảo mật có thể hiểu một ngoại lệ tạm thời là miễn trừ vĩnh viễn; một baseline có thể trở thành nơi che giấu lỗi mới.

Bài học thuộc chương **Áp dụng dự án cũ** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là biết cách ghi lại quyết định, lý do, bằng chứng, phạm vi, người chịu trách nhiệm và **điều kiện xem xét lại cấu hình** khi áp dụng phân tích tĩnh Java vào một codebase legacy.

**Nguyên tắc chính:** Mỗi cấu hình quan trọng cần có **mục đích, căn cứ, phạm vi, owner, thời hạn hoặc trigger xem xét lại và cách xác minh**. Tài liệu hóa không phải thủ tục để hợp thức hóa việc tắt rule; nó giúp nhóm biết mình đang chấp nhận rủi ro nào và điều gì sẽ khiến quyết định đó thay đổi.

## 1. Vì sao dự án cũ cần ghi lại quyết định?

Một repository lâu năm có thể chứa:

- Nhiều module do các nhóm khác nhau sở hữu.
- Các phiên bản JDK và build tool không đồng nhất.
- Source chính, test, generated code và code được đóng gói từ thư viện.
- Hàng nghìn finding đã tồn tại trước khi analyzer được đưa vào.
- Rule có mức độ chính xác khác nhau giữa framework và module.
- Suppression cũ không còn owner.
- Một số thành phần ít thay đổi nhưng có rủi ro vận hành cao.
- CI chưa đủ thời gian hoặc tài nguyên để quét toàn bộ mỗi pull request.

Không thể xử lý các vấn đề này chỉ bằng một file cấu hình. Cần có quyết định về **cách triển khai**, **cách đo**, **cách xử lý ngoại lệ** và **cách quay lại đánh giá**.

Ví dụ, nhóm loại thư mục generated khỏi rule style vì generator tạo source không ổn định. Nếu không ghi rõ, người khác có thể sao chép exclude đó sang security rule và vô tình bỏ qua class chạy trong production.

### Những câu hỏi cần có câu trả lời

1. Vì sao rule hoặc profile này được bật/tắt?
2. Phạm vi file/module nào chịu ảnh hưởng?
3. Dữ liệu nào chứng minh lựa chọn này hợp lý?
4. Ai chịu trách nhiệm theo dõi và xử lý?
5. Rủi ro nào được chấp nhận trong thời gian này?
6. Khi nào quyết định hết hiệu lực hoặc cần xem lại?
7. Có cách nào xác minh cấu hình vẫn hoạt động đúng?
8. Nếu quyết định sai, có thể rollback hoặc thu hẹp tác động thế nào?

Nếu chưa trả lời được, cấu hình có thể đang dựa trên giả định chưa được kiểm chứng.

## 2. Phân biệt cấu hình, quyết định và bằng chứng

Ba thứ này có liên hệ nhưng không thay thế nhau.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Configuration** | Điều khiển tool thực thi | Bật rule SQL injection, exclude thư mục test fixture |
| **Decision record** | Ghi lý do và lựa chọn đã được chấp thuận | Chỉ loại style rules khỏi generated source |
| **Evidence** | Chứng minh giả định và kết quả | PoC, raw report, test fixture, build log, thống kê finding |

Một file YAML có thể ghi rule nào đang bật, nhưng không tự giải thích tại sao. Một tài liệu quyết định có thể nói vì sao exclude generated source, nhưng nếu build config không khớp tài liệu thì hệ thống vẫn chạy sai.

**Cần đối chiếu cả ba:** quyết định nói điều gì, cấu hình thực thi điều gì và bằng chứng cho thấy điều gì.

## 3. Quyết định nên có phạm vi rõ ràng

Không ghi một câu chung như “tắt rule trong code cũ”. Cụm từ code cũ có thể bao gồm cả module đang được sửa, API bảo mật và code production.

Hãy xác định phạm vi bằng thuộc tính có thể kiểm tra:

- Module hoặc project path.
- Source set: main, test, integration test.
- Generated source path.
- Package hoặc API cụ thể.
- Rule ID và rule category.
- Analyzer/tool version.
- JDK/compiler matrix.
- Branch hoặc pipeline.
- Artifact/classpath được phân tích.
- Khoảng thời gian áp dụng.

Ví dụ, một quyết định có thể giới hạn ở:

~~~text
Module: legacy-reporting
Source set: testFixtures
Rule category: style-only
Path: build/generated/testFixtures/**
Analyzer profile: java-style-v3
Expiry: 2027-03-31
~~~

Đây là phạm vi minh họa. Khi áp dụng thật, cần dùng path, rule ID và profile thực tế của repository.

**Phạm vi càng cụ thể, khả năng vô tình mở rộng ngoại lệ càng thấp.**

## 4. Decision record: một hồ sơ cho mỗi quyết định quan trọng

Có thể dùng cấu trúc gần với Architecture Decision Record (ADR). Mỗi hồ sơ nên có:

1. **ID và tiêu đề:** nhận diện duy nhất.
2. **Status:** proposed, accepted, superseded, rejected hoặc expired.
3. **Ngày quyết định:** khi nào được thông qua.
4. **Owner:** người hoặc nhóm chịu trách nhiệm.
5. **Context:** vấn đề và bối cảnh.
6. **Decision:** lựa chọn cụ thể.
7. **Scope:** module/rule/JDK/build liên quan.
8. **Alternatives:** các phương án đã cân nhắc.
9. **Consequences:** lợi ích, chi phí và rủi ro.
10. **Evidence:** PoC, logs, reports, tests.
11. **Review trigger/date:** điều kiện hoặc ngày phải xem lại.
12. **Rollback/replacement:** cách thay đổi khi giả định không còn đúng.

Không nhất thiết mọi thay đổi nhỏ cần một ADR riêng. Có thể ghi quyết định đơn giản trong change log cấu hình; nhưng những ngoại lệ security, rule bị tắt trên phạm vi rộng, baseline lớn hoặc thay đổi quality gate nên có hồ sơ dễ truy vết.

## 5. Ghi context trước khi ghi quyết định

Context giải thích **vấn đề cần giải quyết**, không chỉ mô tả trạng thái hiện tại.

Ví dụ:

> Module legacy-reporting có nhiều source được sinh từ template cũ. Style checker báo hàng loạt vấn đề format và naming trong output, nhưng nhóm không chỉnh trực tiếp các file này vì generator sẽ ghi đè. Các class vẫn được đóng gói trong production JAR, do đó cần giữ kiểm tra correctness và security.

Context này cho thấy hai điều khác nhau:
- Vì sao style rules có thể cần profile riêng.
- Vì sao không thể loại toàn bộ generated code khỏi phân tích.

Một context tốt cũng ghi những gì chưa biết. Nếu nhóm chưa xác định generator version hoặc chưa kiểm tra artifact output, hãy ghi **unknown** và tạo hành động xác minh.

## 6. Ghi decision dưới dạng hành vi có thể kiểm tra

Một quyết định nên dùng câu rõ ràng, tránh các cụm mơ hồ như “tạm thời giảm mức kiểm tra” hoặc “bỏ qua code legacy”.

Ví dụ:

~~~text
Decision:
  - Keep correctness and security rules enabled for production
    generated classes.
  - Disable only formatting and naming rules for the
    generated-source directory.
  - Keep the generated source path in the bytecode scan.
  - Reassess after the generator template is upgraded.
~~~

Quyết định này có thể được kiểm tra qua effective rule configuration, generated source manifest và artifact scan logs.

Một câu như “không quét generated code” không cho biết:
- Source hay bytecode?
- Main hay test?
- Tất cả rule hay chỉ style?
- Generated class có nằm trong artifact production không?
- Ngoại lệ kết thúc khi nào?

## 7. Alternatives và lý do không chọn

Ghi lại phương án đã cân nhắc giúp người sau không lặp lại cùng cuộc tranh luận.

Ví dụ với generated source:

| Phương án | Lợi ích | Hạn chế |
| --- | --- | --- |
| Exclude toàn bộ generated source | Report ít nhiễu, dễ rollout | Có thể bỏ qua lỗi runtime/security |
| Bật mọi rule cho generated source | Coverage rộng | Nhiều finding khó sửa trong output |
| Chỉ exclude style rules | Giảm nhiễu nhưng giữ correctness/security | Cần profile rule rõ |
| Chuyển rule vào template/generator | Sửa tại nguồn | Tốn thời gian và phụ thuộc upstream |
| Scan bytecode production artifact | Bao phủ class được đóng gói | Có thể thiếu source mapping và một số source-level context |

Một quyết định có thể chọn **profile riêng và sửa generator theo lộ trình**, thay vì loại toàn bộ generated source.

Không cần viết tiểu luận về mọi phương án. Chỉ ghi những lựa chọn thực sự đã được cân nhắc và lý do chúng không phù hợp ở thời điểm đó.

## 8. Consequences: ghi cả mặt tốt lẫn rủi ro

Mỗi quyết định có hệ quả. Ví dụ:

**Lợi ích**
- CI ít cảnh báo style không thể sửa trực tiếp.
- Security rules vẫn kiểm tra generated class production.
- Developer có thể tập trung vào finding có khả năng hành động.

**Chi phí**
- Cần duy trì profile riêng.
- Phải kiểm tra generated path khi generator thay đổi.
- Cần đảm bảo source và bytecode scan không tạo duplicate khó hiểu.

**Rủi ro còn lại**
- Rule source-level có thể không chạy trên generated source.
- Một số bug pattern chỉ được phát hiện bởi source checker có thể bị thiếu ở bytecode profile.
- Template lỗi có thể tiếp tục sinh code xấu cho tới khi được sửa.

**Biện pháp giảm rủi ro**
- Có owner cho generator.
- Chạy security/correctness scan trên artifact production.
- Kiểm tra template trong CI.
- Xem lại quyết định khi generator được nâng cấp.

Một decision record chỉ ghi lợi ích sẽ khiến người đọc tưởng lựa chọn không có đánh đổi.

## 9. Baseline legacy cần có lý do và phạm vi

Khi bật analyzer lần đầu, repository có thể có hàng nghìn findings. Một **baseline** giúp nhóm không phải sửa mọi vấn đề cùng lúc.

Nhưng baseline cần trả lời:
- Baseline được tạo trên commit nào?
- Tool/rule/profile version nào?
- Những module/source sets nào đã được quét?
- Có timeout hoặc incomplete scan không?
- Finding nào được giữ lại?
- Baseline có chứa suppressed findings không?
- Cách so identity khi dòng hoặc fingerprint đổi?
- Khi nào baseline được cập nhật hoặc giảm?

### Baseline không phải danh sách miễn trừ vĩnh viễn

Một finding trong baseline vẫn là vấn đề cần quản lý. Nó chỉ cho biết finding đã tồn tại tại mốc tham chiếu. Khi code được sửa, finding phải được xác minh resolved. Nếu issue được tái tạo ở call site mới, không nên tự gộp nó vào baseline cũ.

Nên lưu:
- Raw report gốc.
- Commit và tool versions.
- Fingerprint/identity algorithm nếu có.
- Số finding theo rule/category/module.
- Các trường hợp unknown hoặc không so sánh được.
- Người phê duyệt baseline và mục tiêu giảm nợ.

## 10. Phân biệt baseline với suppression

| Cơ chế | Ý nghĩa |
| --- | --- |
| **Baseline** | Đánh dấu finding đã tồn tại tại một revision tham chiếu |
| **Suppression** | Chủ động yêu cầu tool không báo hoặc không gate một finding cụ thể |
| **Exclusion** | Không phân tích một phần scope |
| **Accepted risk** | Quyết định quản trị chấp nhận rủi ro có giới hạn |
| **False-positive disposition** | Kết luận một finding cụ thể không phản ánh lỗi trong ngữ cảnh đã xem |

Không nên dùng suppression để thay baseline cho hàng nghìn findings. Cũng không nên dùng exclusion toàn thư mục để xử lý một false positive đơn lẻ.

### Ví dụ

- Finding NPE cũ chưa sửa: có thể thuộc baseline.
- Rule báo sai tại một call site do framework contract đã được xác minh: có thể cần suppression hẹp với lý do.
- Generated source không được style-check: có thể dùng profile/exclusion rule-level.
- Module chưa được quét: ghi coverage gap, không coi là baseline sạch.

Mỗi cơ chế có ý nghĩa khác nhau và phải được báo cáo riêng.

## 11. Suppression phải có owner, lý do và điều kiện kết thúc

Một suppression không nên chỉ là annotation không có giải thích.

Ví dụ:

~~~java
@SuppressWarnings("ProjectSpecificRule")
void legacyAdapter() {
    // Existing behavior retained for a documented compatibility reason.
}
~~~

Đoạn trên minh họa annotation; cách viết suppression thực tế phụ thuộc tool và rule. Hồ sơ đi kèm nên có:

- Rule ID chính xác.
- Finding/location hoặc symbol được suppress.
- Lý do cụ thể.
- Evidence hoặc ticket liên quan.
- Owner.
- Ngày tạo.
- Ngày hết hạn hoặc trigger xem xét.
- Phạm vi nhỏ nhất có thể.
- Điều kiện gỡ suppression.

Không dùng suppression ở cấp package/module nếu finding chỉ nằm ở một method, trừ khi đã có lý do và đánh giá tác động.

### Suppression không được làm mất raw evidence

Nếu nền tảng cho phép, giữ raw result và đánh dấu suppressed. Điều này giúp:
- Kiểm tra suppression có còn cần không.
- Phát hiện khi tool/rule thay đổi.
- Thống kê rủi ro được chấp nhận.
- Phân biệt “không có finding” với “finding bị ẩn”.

## 12. Accepted risk khác với false positive

**False positive** là finding không phản ánh vấn đề theo ngữ cảnh và semantics được kiểm tra. **Accepted risk** là một vấn đề hoặc rủi ro có thật nhưng tổ chức quyết định tạm chấp nhận vì lý do được đánh giá.

Ví dụ:
- Rule cho rằng một giá trị có thể null, nhưng contract/runtime invariant đã được chứng minh: có thể là false positive trong model của rule.
- SQL query có dynamic table name từ allowlist nhưng analyzer chưa hiểu allowlist: có thể là false positive nếu evidence đầy đủ.
- Một dependency cũ có lỗ hổng đã biết nhưng chưa thể nâng cấp: đây là accepted risk, không phải false positive.
- Một resource leak chỉ xảy ra trong shutdown path ít dùng: vẫn có thể là vấn đề thật, dù rủi ro được chấp nhận tạm thời.

Không dùng từ false positive để làm nhẹ một lỗi thật khó sửa.

## 13. Quản lý ngoại lệ như một hồ sơ có vòng đời

Một exception record có thể có các trường:

~~~yaml
# PSEUDOCONFIG: minh họa dữ liệu quản trị, không phải schema tool cụ thể.
exception:
  id: "EX-2027-014"
  ruleId: "PROJECT_NULLNESS_RULE"
  scope:
    module: "legacy-reporting"
    symbol: "LegacyAdapter.convert"
  disposition: "accepted-risk"
  rationale: "External contract migration is scheduled."
  owner: "reporting-platform-team"
  evidence: "ticket-4821-and-analysis-review"
  created: "2027-01-15"
  reviewBy: "2027-04-15"
  exitCriteria:
    - "Upstream contract is non-null"
    - "Caller tests cover missing input"
  status: "active"
~~~

Đây là ví dụ minh họa. Không nên chép vào tool nếu chưa xác minh schema thật.

Một exception cần có:
- **Scope nhỏ nhất:** rule, finding, symbol, module.
- **Rationale:** vì sao không xử lý ngay.
- **Owner:** ai theo dõi.
- **Evidence:** điều gì hỗ trợ quyết định.
- **Review date/trigger:** khi nào xem lại.
- **Exit criteria:** điều kiện để gỡ.

## 14. Review date và review trigger khác nhau

**Review date** là ngày cần xem lại theo lịch. **Review trigger** là sự kiện khiến quyết định cần xem lại ngay.

Ví dụ:
- Review date: cuối mỗi quý.
- Trigger: module chuyển sang JDK mới.
- Trigger: generated code bắt đầu được đóng gói vào production.
- Trigger: API upstream thay contract.
- Trigger: rule được nâng cấp và finding identity thay đổi.
- Trigger: incident bảo mật liên quan đến khu vực được exclude.

Chỉ ghi một ngày trong tương lai là chưa đủ nếu một thay đổi lớn xảy ra trước ngày đó. Ngược lại, chỉ ghi trigger mà không có lịch rà soát có thể khiến ngoại lệ không bao giờ được kiểm tra nếu sự kiện không được theo dõi.

### Mẫu điều kiện xem xét lại

~~~text
Review when ANY condition is true:
  - reviewBy date reached
  - module JDK/toolchain changes
  - analyzer or rule profile is upgraded
  - generator/template version changes
  - source/sink model changes
  - module ownership changes
  - production exposure changes
  - incident or audit finding affects this scope
~~~

## 15. Owner phải là vai trò có thể hành động

Một decision record ghi “Owner: team” có thể chưa đủ. Hãy xác định ai có trách nhiệm:

| Vai trò | Trách nhiệm |
| --- | --- |
| Module owner | Xác nhận semantics và sửa code |
| Analyzer/platform owner | Duy trì tool, plugin, rule profile |
| Security owner | Đánh giá accepted security risk |
| Build owner | Giữ task order, JDK và dependency |
| Generator owner | Sửa template/schema và generated artifacts |
| Exception approver | Chấp thuận ngoại lệ trong phạm vi quyền |
| Reviewer | Xác nhận bằng chứng và điều kiện kết thúc |

Một người có thể giữ nhiều vai trò ở nhóm nhỏ. Điều quan trọng là **mỗi hành động có người chịu trách nhiệm và quyền quyết định rõ ràng**.

### Owner không chỉ là người được tag

Owner phải có:
- Quyền sửa hoặc điều phối sửa.
- Khả năng tiếp cận bằng chứng.
- Trách nhiệm phản hồi khi review trigger xảy ra.
- Người thay thế hoặc nhóm nhận bàn giao nếu rời dự án.

## 16. Version hóa cấu hình và quyết định

Cấu hình analyzer nên được quản lý như code:
- Lưu trong repository hoặc config repository được kiểm soát.
- Review bằng pull request.
- Có lịch sử thay đổi.
- Có test/validation.
- Pin version tool/plugin/rule pack.
- Có changelog hoặc decision record khi thay đổi đáng kể.

Không chỉnh cấu hình trực tiếp trên dashboard mà không export hoặc lưu lại thay đổi. Nếu nền tảng có policy-as-code, cần version hóa policy và liên kết nó với commit.

### Cấu trúc thư mục minh họa

~~~text
quality/
  static-analysis/
    config/
      analyzer.yml
      rules/
        correctness.yml
        security.yml
        style.yml
      models/
        sources-sinks.yml
    decisions/
      ADR-001-baseline-rollout.md
      ADR-002-generated-source-scope.md
      ADR-003-jdk-toolchain.md
    exceptions/
      EX-2027-014.md
    fixtures/
      positive/
      negative/
      expected/
~~~

Cấu trúc trên chỉ là ví dụ. Dự án có thể tổ chức khác; yêu cầu quan trọng là **có thể truy ngược cấu hình đang chạy về phiên bản và quyết định tương ứng**.

## 17. Một quyết định cần liên kết tới effective configuration

Đôi khi file config trong repository không phải config cuối cùng. Build có thể:
- Merge nhiều profile.
- Override bằng environment variables.
- Dùng properties từ CI.
- Bật/tắt rule theo module.
- Lấy external model từ server.
- Áp dụng suppression hoặc baseline từ dịch vụ khác.

Vì vậy, bằng chứng cần lưu **effective configuration** tại thời điểm chạy, hoặc một fingerprint/hash có thể truy xuất cấu hình đó.

Một quyết định ghi “SQL rule luôn bật” sẽ không có ý nghĩa nếu CI có một property tắt rule cho module production.

### Những thứ nên ghi theo mỗi run

- Commit và branch.
- Tool, plugin và rule pack versions.
- JDK/compiler.
- Effective rule IDs và parameters.
- Module/source set scope.
- Exclusions và suppressions.
- Baseline identity.
- Report schema.
- Timeout/skip/completion.
- Build task hoặc Maven goal thực tế.

## 18. Quyết định về rollout: bật dần nhưng có mục tiêu

Một cách rollout cho dự án legacy:

~~~mermaid
flowchart TD
    A["Inventory modules and toolchains"] --> B["Pilot module"]
    B --> C["Full baseline + triage"]
    C --> D["Tune rules and scope"]
    D --> E["Report-only period"]
    E --> F["Gate high-confidence new findings"]
    F --> G["Expand modules and rule categories"]
    G --> H["Periodic review and debt reduction"]
~~~

Các giai đoạn:
1. Inventory repository và toolchain.
2. Chọn pilot có đại diện main/test/generated.
3. Chạy full scan để hiểu baseline.
4. Triage finding và xác định các gap.
5. Chạy report-only để developer làm quen.
6. Gate những rule có tín hiệu đủ tốt.
7. Mở rộng module và category.
8. Theo dõi debt và review exception.

Mỗi giai đoạn cần có **exit criteria**, ví dụ: tất cả module pilot có report hoàn chỉnh; không có timeout chưa giải thích; owner đã nhận findings; rule quan trọng có positive/negative fixtures.

Không nên để report-only trở thành trạng thái vĩnh viễn mà không có ngày hoặc điều kiện chuyển bước.

## 19. Quality gate cần được ghi như một quyết định riêng

Một gate có thể:
- Chặn finding security mới mức cao.
- Chặn lỗi correctness mới ở một tập rule đáng tin.
- Cảnh báo nhưng không chặn đối với style.
- Fail khi analyzer không chạy hoặc không hoàn tất.
- Chỉ áp dụng cho code mới trong thời gian xử lý legacy debt.

Ghi rõ:
- Baseline tham chiếu.
- Rule IDs và severity mapping.
- Đơn vị đếm (raw finding, unique issue hay group).
- Cách xử lý duplicate.
- Policy khi report incomplete.
- Suppression/exception có được tính không.
- Ai có quyền override.
- Override có thời hạn không.

### Fail-open và fail-closed

Nếu analyzer lỗi:
- **Fail-open:** build vẫn có thể pass nhưng phải báo coverage gap.
- **Fail-closed:** build fail vì không có bằng chứng phân tích đầy đủ.

Không có lựa chọn phù hợp mọi dự án. Với security gate trọng yếu, fail-open có thể tạo rủi ro; với một rule style ít quan trọng, fail-closed có thể làm pipeline quá mong manh. Quyết định cần nêu lý do và trigger xem lại.

## 20. Tài liệu hóa exclusions theo mục tiêu, không theo cảm tính

Một exclusion nên nói rõ:
- Loại input bị loại: source, bytecode, package, module hay generated path.
- Rule nào bị loại.
- Vì sao không thể hoặc chưa nên phân tích.
- Coverage gap nào được tạo ra.
- Có checker khác thay thế không.
- Ai chịu trách nhiệm.
- Khi nào bỏ exclusion.

Ví dụ:

~~~text
Exclusion:
  Path: build/generated/testFixtures/**
  Rule categories: formatting, naming
  Retained categories: correctness, security
  Reason: generated output is overwritten by generator
  Alternative control: validate generator template and scan production bytecode
  Owner: test-infrastructure
  Review trigger: generator major upgrade
~~~

Đây là cách mô tả chính sách, không phải cú pháp cấu hình tool.

**Không dùng một exclude path chung cho mọi rule category.** Một file có thể không phù hợp để style-check nhưng vẫn cần kiểm tra SQL injection, secrets hoặc resource handling.

## 21. Điều kiện xem lại theo thay đổi kỹ thuật

| Sự kiện | Quyết định cần xem lại | Bằng chứng cần thu |
| --- | --- | --- |
| Nâng JDK/compiler | Plugin compatibility, source/bytecode coverage | Version matrix, build logs |
| Nâng analyzer/rule pack | Rule IDs, severity, fingerprints, baseline | Release notes, raw report diff |
| Thay Gradle/Maven | Task graph, plugin execution, cache | Build scans/logs |
| Nâng generator | Generated source scope và exclusions | Source/artifact hashes |
| Thay dependency API | External models, nullness/taint contracts | Resolved classpath, contract tests |
| Chuyển module owner | Exception ownership | Handover confirmation |
| Thay kiến trúc/call graph | Incremental scope và entry points | Analysis comparison |
| Security incident | Exclusions/accepted risks liên quan | Incident review, affected paths |
| Thay đổi deployment | Production scope và severity policy | Artifact manifest |
| Timeout tăng | Resource budget và full-scan schedule | Run metrics, skipped methods |

Một trigger nên gắn với một hành động cụ thể: tạo review ticket, chạy full control, cập nhật ADR hoặc gỡ exception.

## 22. Điều kiện xem lại theo dữ liệu vận hành

Không chỉ thay đổi source mới cần review. Các metric cũng có thể báo cấu hình đang lỗi thời:

- Số finding mới giảm về 0 bất thường sau khi đổi task.
- Tỷ lệ timeout tăng.
- Module có report rỗng dù source thay đổi nhiều.
- Suppression count tăng liên tục.
- Exception quá hạn chưa được review.
- Rule có tỷ lệ false positive cao trong một framework cụ thể.
- Một category không có findings nhưng coverage không rõ.
- Build duration vượt ngân sách.
- Developer thường xuyên disable plugin cục bộ.
- Finding bảo mật xuất hiện ở vùng đã exclude.

Một dashboard tốt nên phân biệt:
- **Zero findings** sau khi phân tích hoàn tất.
- **Zero findings được hiển thị** sau filter.
- **Zero findings được tạo** vì rule không chạy.
- **No report/incomplete run** vì task không thực thi hoặc lỗi.

Đừng lấy một biểu đồ giảm warnings làm bằng chứng chất lượng tăng nếu coverage chưa được xác nhận.

## 23. Review định kỳ và expiry

Một lịch review có thể chia:
- **Mỗi sprint:** exceptions mới và finding security quan trọng.
- **Mỗi quý:** baseline trend, suppression và module coverage.
- **Trước release lớn:** full-scope report và các accepted risks.
- **Khi nâng JDK/analyzer:** compatibility và rule migration.
- **Sau incident:** mọi decision liên quan tới affected code path.

Đây là gợi ý, không phải lịch bắt buộc. Tần suất phải theo mức rủi ro, tốc độ thay đổi và chi phí.

### Expiry không tự giải quyết issue

Khi exception đến ngày hết hạn, hệ thống không nên tự động xóa suppression nếu việc đó có thể làm vỡ build mà không có triage. Thay vào đó:
1. Báo owner và approver.
2. Chạy lại rule/scan có scope tương ứng.
3. Xác minh exit criteria.
4. Gia hạn có lý do hoặc gỡ exception.
5. Ghi decision mới và evidence.

Không gia hạn tự động chỉ vì owner chưa phản hồi. Với ngoại lệ bảo mật, có thể cần escalations theo policy.

## 24. Quản lý nợ finding như backlog có mục tiêu

Legacy baseline cần được chia thành các nhóm có thể hành động:
- Security/high impact.
- Correctness có thể gây production failure.
- Resource/lifecycle.
- Reliability/performance.
- Maintainability/style.
- False positives đã xác minh.
- Unknown/untriaged.

Một backlog nên có:
- Owner/module.
- Số issue theo rule.
- Mức ưu tiên.
- Mục tiêu giảm theo quý hoặc release.
- Dependency/blocked reason.
- Exit evidence.
- Liên kết decision/exception.

Không nên chỉ đo “tổng warning giảm”. Có thể tổng giảm vì rule bị tắt hoặc scope bị thu hẹp. Cần theo dõi **coverage, số issue được xác minh đã sửa và số issue mới**.

## 25. Ví dụ decision record hoàn chỉnh: generated source

~~~markdown
# ADR-002: Giữ security analysis cho generated production code

Status: Accepted
Owner: Platform Security + Build Engineering
Date: 2027-01-15

## Context
Một số client và mapper được sinh từ schema.
Style findings trong output khó sửa trực tiếp vì generator ghi đè.
Các class này được đóng gói vào production artifact.

## Decision
- Exclude formatting/naming rules khỏi generated output.
- Keep correctness and security rules enabled.
- Analyze generated production bytecode after compilation.
- Add a generator-template validation fixture.
- Keep test-only generated fixtures under a separate profile.

## Alternatives
- Exclude all generated code: rejected because runtime classes remain exposed.
- Keep all style rules: rejected due to low-actionability noise.

## Consequences
- CI report is more actionable.
- Build configuration needs separate rule profiles.
- Bytecode scan must include production generated classes.

## Review triggers
- Generator major version changes.
- Generated output begins to contain new runtime behavior.
- Analyzer changes source/bytecode coverage.
- Security incident touches generated client code.

## Evidence
- Build artifact manifest.
- PoC report for source and bytecode.
- Positive/negative generated-code fixtures.
~~~

Đây là **mẫu minh họa**, không phải quyết định đã được thông qua trong một dự án thật. Nội dung quan trọng là có rationale, alternatives, consequences, owner, evidence và triggers.

## 26. Ví dụ decision record: baseline cho module legacy

~~~markdown
# ADR-004: Baseline và quality gate cho legacy-reporting

Status: Accepted
Owner: Reporting Team
Baseline revision: <commit>
Analyzer profile: <versioned-profile>

## Context
Module có nhiều findings tồn tại trước khi static analysis được bật.
Chặn toàn bộ ngay sẽ làm gián đoạn release.

## Decision
- Keep all raw findings in the baseline.
- Gate confirmed new high-risk findings.
- Do not suppress existing security findings automatically.
- Assign owners to critical legacy issues.
- Review baseline after each analyzer upgrade.

## Consequences
- Existing debt remains visible.
- New high-risk regressions are blocked.
- Baseline identity migration requires review.

## Review triggers
- Security incident.
- Rule/profile upgrade.
- Module ownership or JDK change.
- Quarterly debt review.

## Exit criteria
- Critical findings fixed or explicitly accepted by security owner.
- Baseline count and coverage report reviewed.
~~~

Nếu một finding bảo mật cũ chưa được sửa, baseline không nên biến nó thành vô hình. Nó vẫn cần owner và disposition rõ ràng.

## 27. Một schema quản lý quyết định có thể kiểm tra

~~~yaml
# PSEUDOCONFIG: mô hình quản trị, không phải schema analyzer cụ thể.
decision:
  id: "ADR-004"
  title: "Baseline for legacy-reporting"
  status: "accepted"
  owner: "reporting-team"
  scope:
    modules:
      - "legacy-reporting"
    sourceSets:
      - "main"
    ruleCategories:
      - "correctness"
      - "security"
  context: "Existing findings predate rollout."
  rationale: "Gate new high-risk findings while tracking legacy debt."
  alternatives:
    - "Fail on every existing finding"
    - "Suppress all legacy findings"
  evidence:
    - "baseline-report"
    - "build-run-log"
    - "fixture-results"
  review:
    by: "2027-04-15"
    triggers:
      - "analyzer-upgrade"
      - "jdk-change"
      - "security-incident"
  exitCriteria:
    - "critical-findings-remediated-or-approved"
~~~

Các field là ví dụ để tổ chức dữ liệu; schema thật cần validation và quy tắc owner/status phù hợp. Không lưu secrets hoặc source snippets nhạy cảm trong decision record nếu không cần thiết.

### Validation cho hồ sơ

Một validator có thể kiểm tra:
- ID không trùng.
- Status thuộc tập hợp cho phép.
- Owner không rỗng.
- Scope có ít nhất một định danh cụ thể.
- Accepted risk có rationale/evidence.
- Exception có review date hoặc trigger.
- Expired record không còn được áp dụng mà không có quyết định mới.
- Config commit có liên kết với decision ID.

## 28. Liên kết quyết định với thay đổi cấu hình

Khi sửa rule profile:
1. Tạo PR thay đổi config.
2. Liên kết decision record hoặc exception ID.
3. Nêu rule/module/source set bị ảnh hưởng.
4. Đính kèm raw report trước/sau nếu có.
5. Chạy validation và fixture tests.
6. Reviewer xác nhận cả scope lẫn rationale.
7. Sau merge, kiểm tra effective configuration trên CI.
8. Cập nhật trạng thái decision nếu rollout hoàn tất.

Ví dụ một PR bật rule SQL injection cần ghi:
- Rule ID/version.
- Source/sink models.
- Module được quét.
- Baseline impact.
- Suppression/exceptions phát sinh.
- Quality gate behavior.
- Rollback plan nếu task gây lỗi build.

Không nên merge một thay đổi làm tắt rule rộng chỉ vì build đỏ mà không có hồ sơ về phạm vi và thời hạn.

## 29. Drift: khi tài liệu và cấu hình không còn khớp

Configuration drift xảy ra khi:
- File config đổi nhưng ADR không cập nhật.
- ADR bị superseded nhưng suppression vẫn còn.
- CI dùng profile từ server khác repository.
- Rule version đổi mà decision vẫn ghi version cũ.
- Owner chuyển nhóm nhưng exception không bàn giao.
- Review date đã qua nhưng gate vẫn áp dụng.
- Một thư mục mới được thêm vào nhưng nằm ngoài scope cũ.

Cách kiểm soát:
- Validate decision IDs trong config.
- Sinh báo cáo effective config định kỳ.
- Tìm suppression không có owner/expiry.
- Cảnh báo exception hết hạn.
- So scope thực tế với scope trong record.
- Yêu cầu decision update khi thay rule/profile.
- Kiểm tra lại sau migration build/JDK.

Tài liệu không nên chỉ là trang wiki tĩnh. Nó cần có quan hệ với **cấu hình thực thi và bằng chứng của từng lần chạy**.

## 30. Rollback và thay thế quyết định

Một quyết định có thể cần thay đổi nếu:
- Analyzer gây ảnh hưởng nghiêm trọng tới build.
- Rule mới có false positive cao hơn dự kiến.
- JDK/toolchain không còn tương thích.
- Scope bị cấu hình sai.
- Một incident chứng minh rủi ro lớn hơn giả định.
- Chi phí vận hành vượt ngân sách.

Rollback nên được chuẩn bị:
- Version config/profile trước đó.
- Commit hoặc artifact để quay lại.
- Rule/gate nào tạm thời đổi.
- Rủi ro tạm phát sinh.
- Owner phê duyệt.
- Ngày/trigger kết thúc biện pháp tạm.
- Cách khôi phục và xác minh.

**Rollback không nên đồng nghĩa xóa lịch sử.** Giữ decision cũ ở trạng thái superseded/rejected và tạo record mới giải thích vì sao thay đổi.

## 31. Bàn giao cho module owner

Khi một module chuyển đội hoặc người phụ trách, cần bàn giao:
- Tool/rule profile đang áp dụng.
- JDK/build matrix.
- Scope/exclusions.
- Baseline revision.
- Exceptions/suppressions còn active.
- Findings high-risk chưa giải quyết.
- Custom models/rules.
- Review dates/triggers.
- CI dashboard/report locations.
- Những giới hạn đã biết.

Một exception không có owner mới nên được đánh dấu **orphaned** và đưa vào review. Không nên mặc định owner cũ vẫn chịu trách nhiệm sau khi chuyển nhóm.

## 32. Checklist đánh giá một quyết định

~~~text
Decision:
  [ ] Có ID và tiêu đề cụ thể
  [ ] Context nêu vấn đề thực tế
  [ ] Scope chỉ rõ module/rule/source set
  [ ] Alternatives và lý do được ghi
  [ ] Consequences bao gồm lợi ích và rủi ro
  [ ] Evidence có thể truy xuất
  [ ] Owner và approver rõ
  [ ] Review date hoặc trigger tồn tại
  [ ] Exit criteria có thể kiểm tra
  [ ] Rollback/replacement được cân nhắc

Configuration:
  [ ] Config version được pin
  [ ] Effective configuration được xác minh
  [ ] Không exclude rộng hơn quyết định
  [ ] Suppression có owner/rationale
  [ ] Baseline có revision và report nguồn
  [ ] Main/test/generated scope rõ
  [ ] CI task và completeness được kiểm tra

Governance:
  [ ] Có nơi theo dõi exception hết hạn
  [ ] Có quy trình bàn giao owner
  [ ] Có lịch review
  [ ] Có cách xử lý incident/trigger
~~~

## 33. Những ngộ nhận thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Một file config đã giải thích mọi thứ.” | Config cho biết hành vi thực thi; decision record giải thích lý do và hệ quả. |
| “Code legacy có thể được miễn mọi rule.” | Cần scope theo rule và rủi ro, không miễn toàn bộ. |
| “Baseline nghĩa là những finding ấy đã được chấp nhận.” | Baseline chỉ ghi nhận trạng thái tại mốc; finding vẫn cần quản lý. |
| “Suppression và false positive là một.” | Suppression là cơ chế; false positive là kết luận về finding cụ thể. |
| “Accepted risk là false positive.” | Rủi ro có thể là thật nhưng được chấp nhận có điều kiện. |
| “Review date là đủ.” | Cần thêm trigger cho thay đổi kỹ thuật và incident. |
| “Owner là tên team chung.” | Cần vai trò có thể hành động, quyền và trách nhiệm bàn giao. |
| “Generated code không cần scan.” | Generated class có thể chạy production và vẫn có lỗi bảo mật. |
| “Nếu report sạch thì cấu hình đúng.” | Có thể rule bị tắt, scope thiếu hoặc analyzer không chạy. |
| “Tắt rule là cách xử lý false positive.” | Cần đánh giá model, suppression hẹp hoặc sửa rule; tắt rộng tạo coverage gap. |
| “ADR chỉ cần viết một lần.” | Quyết định cần cập nhật khi trigger xảy ra hoặc bị thay thế. |
| “Rollback là xóa cấu hình mới.” | Cần lưu lịch sử, lý do và rủi ro của trạng thái tạm. |
| “Không cần ghi alternatives.” | Người sau có thể lặp lại phương án đã được đánh giá và loại bỏ. |
| “Tài liệu hóa làm chậm rollout.” | Hồ sơ ngắn và cụ thể giúp giảm thời gian điều tra, bàn giao và thay đổi sau này. |
| “Điểm quality gate là quyết định kỹ thuật thuần túy.” | Gate còn là lựa chọn về rủi ro, owner và vận hành. |

## 34. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Exclude generated code

Một module loại toàn bộ thư mục generated khỏi mọi rule vì output do generator tạo.

**Hỏi:** Quyết định này thiếu gì?

**Đáp án:** Thiếu phân biệt rule categories và nơi thực thi. Generated class có thể chạy production; cần cân nhắc chỉ loại style rules, giữ correctness/security và kiểm tra bytecode/artifact.

### Bài 2. Baseline

Một baseline có 2.000 findings nhưng không ghi commit, tool version hoặc scan completeness.

**Đáp án:** Không đủ khả năng truy vết. Cần tạo baseline có revision, tool/rule profile, scope, raw report, timeout/skip và người phê duyệt.

### Bài 3. Suppression

Một warning SQL injection được suppress vì “tool báo sai”.

**Hỏi:** Cần bổ sung gì?

**Đáp án:** Rule ID, finding/location, evidence về source/sink/allowlist, rationale cụ thể, owner, ngày review và điều kiện gỡ. Nếu rủi ro là thật nhưng chưa sửa, ghi accepted risk thay vì false positive.

### Bài 4. Accepted risk

Một dependency có lỗ hổng đã biết nhưng chưa thể nâng cấp trong release hiện tại.

**Đáp án:** Đây là accepted risk có điều kiện, không phải false positive. Cần owner, impact, mitigation, review date và exit criteria.

### Bài 5. Rule profile thay đổi

Một pull request tắt rule nullness cho toàn bộ repository để giảm build failures.

**Đáp án:** Phạm vi quá rộng nếu vấn đề chỉ nằm ở một module. Cần phân tích finding, xem baseline/exception hẹp, ghi decision và trigger xem lại; không tắt toàn repo theo cảm tính.

### Bài 6. Review trigger

Một exception được review vào cuối quý, nhưng tuần sau module nâng JDK và analyzer plugin.

**Đáp án:** Trigger kỹ thuật phải kích hoạt review ngay, không chờ ngày định kỳ.

### Bài 7. Owner rời nhóm

Suppression có owner là một developer đã chuyển team.

**Đáp án:** Đánh dấu orphaned, tìm owner mới có quyền xử lý và rà soát rationale/expiry. Không mặc định suppression tiếp tục hợp lệ.

### Bài 8. Build xanh

CI build thành công nhưng task analyzer bị skip do profile.

**Đáp án:** Không thể kết luận code sạch. Effective configuration và task execution phải được xác minh; report cần ghi coverage gap.

### Bài 9. Generated source và security

Style findings trong generated code rất nhiều, security findings có thể xuất hiện ở đó.

**Đáp án:** Dùng profile rule-level: loại style nếu ít khả năng hành động, giữ security/correctness cho class production và có owner cho generator/template.

### Bài 10. Nâng analyzer

Analyzer mới đổi rule IDs và fingerprints, baseline hiện tại báo hàng loạt lỗi mới.

**Đáp án:** Xem migration notes, mapping rule/identity, chạy raw comparison trên cùng revision, cập nhật baseline có kiểm soát và ghi decision nâng cấp.

### Bài 11. Review date đã hết

Một exception hết hạn nhưng issue vẫn chưa được sửa.

**Đáp án:** Không tự gia hạn. Owner và approver phải xem lại evidence, risk, mitigation và quyết định gia hạn có lý do hoặc gỡ exception.

### Bài 12. Exclusion toàn module

Module legacy chưa được scan vì thời gian build dài.

**Đáp án:** Ghi coverage gap, owner, lý do, phạm vi và trigger. Xem giải pháp phân tầng hoặc lịch full scan; không ghi module là “clean”.

### Bài 13. Effective config

Repository config bật rule, nhưng CI environment variable tắt rule đó.

**Đáp án:** Tài liệu và cấu hình thực thi bị drift. Cần lưu effective configuration, sửa override hoặc cập nhật decision có phê duyệt.

### Bài 14. False positive hay accepted risk?

Analyzer báo path traversal; code dùng allowlist đã được kiểm thử và model của tool chưa nhận ra allowlist.

**Đáp án:** Có thể là false positive nếu evidence chứng minh mọi input đều bị ràng buộc đúng. Cần lưu test/contract và suppression hẹp; không chỉ ghi “đã validate”.

### Bài 15. Quyết định thiếu alternatives

ADR chỉ ghi “chọn tool A” nhưng không ghi lý do loại tool B.

**Đáp án:** Người sau khó hiểu trade-off và có thể lặp lại đánh giá. Bổ sung các lựa chọn thực sự đã cân nhắc cùng lý do dựa trên bằng chứng.

### Bài 16. Gate fail-open

Security analyzer timeout nhưng CI vẫn pass mà không tạo cảnh báo coverage.

**Đáp án:** Pipeline che giấu trạng thái chưa được kiểm tra. Cần quyết định fail-open/closed rõ ràng và ít nhất phát hành cảnh báo incomplete, owner và escalation theo rủi ro.

### Bài 17. Rollback

Một rule mới gây false positives lớn sau nâng cấp.

**Đáp án:** Có thể rollback profile/version theo quyết định có thời hạn, giữ raw reports, ghi risk tạm thời, owner và điều kiện thử lại. Không xóa lịch sử upgrade.

### Bài 18. Scope thay đổi

Một class generated trước đây chỉ dùng test nay được đóng gói vào production JAR.

**Đáp án:** Scope/risk assumptions thay đổi, cần review ngay các exclusions, rule profiles và bytecode coverage.

### Bài 19. Tài liệu và config không khớp

ADR nói chỉ exclude naming rules, nhưng build config loại cả security rules.

**Đáp án:** Đây là configuration drift nghiêm trọng. Khôi phục config theo decision hoặc tạo quyết định mới có phê duyệt; kiểm tra raw report và coverage gap trong thời gian lệch.

### Bài 20. Quyết định nào cần ADR?

Một thay đổi threshold nhỏ cho một rule style trong module thử nghiệm, có thể rollback ngay.

**Đáp án:** Có thể chỉ cần change log/PR rationale. Ngược lại, tắt security rule rộng, thay baseline, chấp nhận risk hoặc đổi quality gate nên có decision record rõ.

## 35. Quy trình nhớ nhanh

~~~text
1. Xác định vấn đề và phạm vi cần quyết định.
2. Thu evidence: raw reports, build, JDK, scope, rule profile.
3. Ghi context và những điều chưa biết.
4. Liệt kê alternatives và trade-offs.
5. Viết decision thành hành vi có thể kiểm tra.
6. Ghi consequences, coverage gaps và accepted risks.
7. Chỉ định owner, approver và người bàn giao.
8. Đặt review date, trigger và exit criteria.
9. Liên kết decision với config commit/effective config.
10. Test task, scope, report và quality gate.
11. Theo dõi exceptions, baseline debt và configuration drift.
12. Khi trigger xảy ra, review, supersede hoặc rollback có lưu lịch sử.
~~~

## 36. Ghi nhớ

Trong dự án Java legacy, phân tích tĩnh luôn đòi hỏi những đánh đổi về phạm vi, baseline, generated code, rule profile, JDK và CI. **Một quyết định chỉ thực sự hữu ích khi người khác có thể hiểu vì sao nó được đưa ra, nó áp dụng ở đâu, rủi ro nào còn lại và điều gì khiến nhóm phải xem xét lại.**

Hãy giữ riêng **configuration**, **decision record** và **evidence**, đồng thời liên kết chúng với nhau. Baseline không phải suppression; suppression không phải false positive; accepted risk không phải lỗi giả; build xanh không chứng minh analyzer đã quét đủ. Mỗi ngoại lệ quan trọng cần scope hẹp, owner, rationale, review trigger và exit criteria. Mỗi thay đổi JDK, analyzer, generator, dependency, ownership hoặc incident có thể làm giả định cũ không còn đúng.

Khi cần điều chỉnh một cấu hình trong IDE, build hoặc CI, hãy hỏi: **“Quyết định này đang bảo vệ mục tiêu nào, tạo coverage gap nào, ai chịu trách nhiệm và sự kiện nào buộc chúng ta xem lại?”**. Câu trả lời rõ ràng giúp nhóm quản lý nợ kỹ thuật có chủ đích, tránh ngoại lệ tồn tại vô thời hạn và duy trì chất lượng phân tích tĩnh qua nhiều năm phát triển.
