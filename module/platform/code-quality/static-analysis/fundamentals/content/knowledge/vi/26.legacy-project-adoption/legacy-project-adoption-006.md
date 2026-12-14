# Đặt trách nhiệm xử lý, sửa cấu hình và chấp thuận ngoại lệ

Khi đưa phân tích tĩnh vào một dự án Java lâu năm, lần chạy đầu có thể tạo ra hàng trăm hoặc hàng nghìn cảnh báo. Một số là bug thật đã tồn tại nhiều năm; một số là vi phạm quy ước; một số là false positive do analyzer chưa hiểu framework hoặc hợp đồng nội bộ; một số khác xuất hiện vì build chỉ cung cấp một phần classpath. Nếu bật quality gate nghiêm ngặt trên toàn repository ngay lập tức, nhiều pull request có thể thất bại vì nợ cũ. Nếu tắt rule hoặc suppress hàng loạt để CI xanh, nhóm lại mất khả năng nhìn thấy lỗi mới.

Muốn áp dụng bền vững, dự án cũ cần xác định **ai sở hữu finding**, **ai có quyền sửa cấu hình**, **ai quyết định ngoại lệ**, và **điều kiện nào khiến cảnh báo được coi là đã xử lý**. Đây là vấn đề kỹ thuật lẫn vận hành: analyzer tạo bằng chứng; team chịu trách nhiệm về code; platform/build owner giữ chất lượng pipeline; security hoặc architecture owner quyết định rủi ro thuộc phạm vi chuyên môn.

Bài thuộc chương **Áp dụng dự án cũ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là tổ chức trách nhiệm, quản lý backlog cũ, sửa cấu hình analyzer và quy trình chấp thuận ngoại lệ trong Java build, IDE và CI.

> **Nguyên tắc:** Mọi finding phải có đường đi rõ ràng tới người chịu trách nhiệm và trạng thái có ý nghĩa. Ngoại lệ phải có phạm vi, lý do, người duyệt và thời điểm xem lại. Cấu hình làm thay đổi phạm vi phân tích phải được review như một thay đổi ảnh hưởng chất lượng và bảo mật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân chia trách nhiệm giữa developer, module owner, build/platform owner, security reviewer và người phê duyệt ngoại lệ.
2. Thiết kế vòng đời finding từ phát hiện, phân loại, giao việc, sửa, xác minh đến đóng.
3. Phân biệt finding mới, nợ kỹ thuật cũ, false positive, accepted risk, duplicate và kết quả chưa đủ bằng chứng.
4. Thiết lập baseline cho repository cũ mà không làm mất khả năng phát hiện vi phạm mới.
5. Sửa cấu hình source set, classpath, ruleset, suppression và task trong Maven/Gradle có kiểm soát.
6. Đặt SLA và quy tắc ưu tiên theo rủi ro, phạm vi ảnh hưởng và khả năng khai thác.
7. Thiết kế waiver có owner, justification, evidence, expiry và điều kiện thu hồi.
8. Tổ chức quality gate theo từng giai đoạn adoption và module ownership.
9. Kiểm tra thay đổi cấu hình để phát hiện việc vô tình loại module, tắt rule hoặc làm baseline rộng ra.
10. Xây quy trình review, escalation và đo tiến độ giảm nợ kỹ thuật mà không tạo động lực che giấu finding.

## 1. Vì sao dự án legacy cần mô hình trách nhiệm rõ ràng?

Một repository lâu năm có thể có nhiều module do các team khác nhau duy trì, code thiếu test, dependency và plugin build cũ, generated source, framework magic, reflection, annotation processor và nhiều rule chưa từng được bật. Các finding đã được chấp nhận không chính thức có thể nằm rải rác trong source suppression, XML exclusion hoặc tài liệu review cũ.

Nếu không có ownership:

- Finding được chuyển qua nhiều team mà không ai nhận.
- Developer tự suppress để hoàn thành task.
- Platform team tắt rule để tránh build đỏ.
- Security reviewer không biết ngoại lệ nào đã được duyệt.
- Finding biến mất sau refactor nhưng không rõ đã sửa hay bị exclude.
- Backlog tăng nhưng không có ưu tiên xử lý.

Analyzer có thể chỉ ra vị trí và giả thuyết vi phạm. Nó không biết ai có quyền thay đổi business logic, ai sở hữu API public hoặc ai chịu rủi ro của một endpoint production. **Ownership phải được thiết kế cùng pipeline**, không phải thêm sau khi dashboard đã có hàng nghìn cảnh báo.

## 2. Năm vai trò và ranh giới quyết định

| Vai trò | Trách nhiệm chính | Quyết định có thể thực hiện |
|---|---|---|
| **Developer/author** | Hiểu code, sửa finding trong thay đổi của mình, bổ sung test | Sửa implementation, đề xuất phân loại |
| **Module owner** | Chịu trách nhiệm chất lượng và backlog của module | Giao finding, ưu tiên sửa, xác nhận contract |
| **Build/platform owner** | Duy trì plugin, ruleset, classpath, task và report | Sửa pipeline/config theo quy trình review |
| **Security/architecture reviewer** | Đánh giá finding thuộc rủi ro chuyên môn | Xác minh threat, contract, kiến trúc và mitigation |
| **Exception approver/risk owner** | Chấp thuận rủi ro còn lại trong phạm vi được ủy quyền | Duyệt waiver, thời hạn và điều kiện thu hồi |

Một người có thể đảm nhiệm nhiều vai trò trong team nhỏ, nhưng **quyền quyết định phải rõ**. Người sửa code không nên tự phê duyệt ngoại lệ cho lỗ hổng bảo mật có ảnh hưởng lớn mà không có review độc lập.

### 2.1. Module owner không có nghĩa tự sửa mọi dòng

Module owner chịu trách nhiệm **đảm bảo finding có người xử lý và được đóng đúng**, không nhất thiết tự viết mọi bản sửa. Họ có thể giao cho code owner, nhóm phụ trách API hoặc người duy trì dependency.

### 2.2. Platform owner không tự quyết định rủi ro sản phẩm

Platform owner có thể điều chỉnh memory, task wiring, report format hoặc sửa lỗi plugin. Nhưng tắt rule security, loại package production hoặc đổi severity gate có thể làm thay đổi rủi ro sản phẩm. Những thay đổi ấy cần **owner của policy/risk** tham gia review.

## 3. Ma trận trách nhiệm RACI

RACI giúp chỉ ra ai thực hiện (Responsible), ai chịu trách nhiệm cuối cùng (Accountable), ai được tham vấn (Consulted) và ai cần được thông báo (Informed).

| Hoạt động | Developer | Module owner | Platform owner | Security reviewer | Risk approver |
|---|---|---|---|---|---|
| Xác minh finding tại code | R | A | I | C khi cần | I |
| Sửa bug và test | R | A | I | C theo rủi ro | I |
| Sửa ruleset/build task | C | C | R/A | C | I |
| Đánh giá taint/auth finding | R | A | C | R | C |
| Duyệt waiver security | C | R | I | C/R | A |
| Duyệt waiver style nội bộ | R | A | C | I | I |
| Thay đổi scope scan toàn repo | C | C | R | C | A theo policy |
| Kiểm tra completeness CI | I | C | R/A | C | I |
| Thu hồi ngoại lệ hết hạn | R | A | C | C | A theo policy |

Đây là **mẫu tổ chức**, không phải chuẩn RACI bắt buộc. Tổ chức cần chọn một Accountable rõ ràng cho mỗi quyết định, tránh hai nhóm cùng nghĩ nhóm kia chịu trách nhiệm.

## 4. Phân loại finding trước khi giao việc

Không nên đưa tất cả finding vào cùng một backlog với cùng trạng thái.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| **New** | Finding mới chưa triage | Gán module owner |
| **Confirmed bug** | Có bằng chứng vi phạm | Tạo việc sửa và test |
| **False positive** | Rule báo sai theo contract/path đã xác minh | Ghi evidence, đề xuất suppression hẹp hoặc sửa rule |
| **Accepted risk** | Rủi ro còn tồn tại hoặc chưa loại trừ nhưng được chấp thuận tạm thời | Waiver có owner/expiry/mitigation |
| **Duplicate** | Cùng logical defect đã có finding gốc | Liên kết finding chính |
| **Needs investigation** | Chưa đủ bằng chứng | Giao người điều tra và deadline |
| **Fixed, pending verification** | Đã có bản sửa nhưng chưa rerun | Chạy test/analyzer |
| **Resolved** | Đã xác minh điều kiện vi phạm không còn | Đóng finding |
| **Won't fix** | Có quyết định không sửa | Lý do và phê duyệt theo policy |
| **Incomplete analysis** | Module/rule chưa được phân tích xong | Sửa cấu hình hoặc chạy lại |

**False positive và accepted risk không giống nhau.** False positive nghĩa là điều kiện mà rule khẳng định không xảy ra trong phạm vi đã chứng minh. Accepted risk nghĩa là rủi ro còn tồn tại hoặc chưa được loại trừ nhưng người có thẩm quyền chấp nhận.

### 4.1. Không dùng trạng thái ignored làm trạng thái chung

Nếu một finding bị ẩn trong dashboard, người đọc cần biết nó bị ẩn vì duplicate, false positive đã xác minh, waiver còn hiệu lực, baseline nợ cũ, rule bị disable, file không thuộc scope hay scan chưa hoàn tất. Một trạng thái chung làm mất thông tin và khiến audit khó khăn.

## 5. Vòng đời của một finding

```text
Analyzer phát hiện
       |
       v
Gắn rule + location + run provenance
       |
       v
Triage theo module owner
       |
       +---- Duplicate? ---- Có ----> Liên kết finding gốc
       |
       v
Có đủ bằng chứng?
   /             \
 Không             Có
  |                 |
Investigation    Vi phạm thật?
                   /       \
                 Có         Không
                 |            |
              Confirmed     False positive
                 |            |
            Tạo việc sửa   Evidence + rule fix/
                 |         suppression hẹp
                 v
             Implement
                 |
          Test + rerun scan
                 |
          Verify condition
                 |
              Resolved
```

Nếu không thể sửa trong thời hạn, finding có thể chuyển sang **accepted risk** theo quy trình waiver. Không được đổi trực tiếp thành `Resolved` chỉ để giảm backlog.

### 5.1. Điều kiện đóng finding

Một finding chỉ nên đóng khi có một trong các bằng chứng:

- Code đã sửa và analyzer/test xác nhận thuộc tính không còn vi phạm.
- Finding được xác định là false positive với lập luận có thể review.
- Finding được gộp duplicate vào một issue gốc còn theo dõi.
- Rule/config được sửa và chạy lại chứng minh kết quả trước do lỗi rule hoặc input.
- Policy cho phép waiver kết thúc theo trạng thái riêng, có hạn và owner.

Nếu module bị skip hoặc rule timeout, finding chưa có kết luận mới; không được tự đánh dấu resolved.

## 6. Thiết lập ownership theo module và code path

Với repository nhiều module:

```text
shop/
  api/
  gateway/
  billing/
  identity/
  persistence/
  shared/
```

Có thể tạo bảng ownership:

| Module | Owner chính | Reviewer bổ sung | Vùng rủi ro đặc biệt |
|---|---|---|---|
| `api` | API team | Architecture | Contract public, validation |
| `gateway` | Edge team | Security | Input ngoài, authentication |
| `billing` | Finance platform | Security | Tiền, giao dịch, precision |
| `identity` | Identity team | Security | Authorization, credential |
| `persistence` | Data team | Security | SQL, resource, transaction |
| `shared` | Platform team | Architecture | API dùng chung, ảnh hưởng lan rộng |

Tên team chỉ là ví dụ. Finding có thể được route theo **module/path ownership** và code owner hiện hành.

### 6.1. Finding liên module cần một owner điều phối

Một taint path có source ở `gateway` và sink ở `persistence`. Nếu tạo hai issue riêng mà không có owner điều phối, mỗi team có thể nghĩ team kia phải sửa.

Nên chỉ định:

- **Primary owner:** chịu trách nhiệm đóng finding logical.
- **Contributing owners:** sửa hoặc cung cấp contract ở module liên quan.
- **Security reviewer:** xác minh source/sink và mitigation.
- **Evidence link:** trace hoặc reproducer nối các module.

Một finding liên module vẫn nên có **một người chịu trách nhiệm cuối cùng** để theo dõi.

## 7. Ưu tiên backlog theo rủi ro, không chỉ theo priority của tool

Priority của analyzer là tín hiệu theo định nghĩa của rule. Nó không tự đại diện impact, exploitability hoặc business exposure.

Một ma trận ưu tiên nội bộ có thể xét impact, exploitability/reachability, exposure, confidence, scope và mitigation.

| Mức | Tình huống minh họa | Cách xử lý |
|---|---|---|
| **P0 / Critical** | SQL injection reachable trên endpoint public, bypass authorization | Escalate theo incident/security process |
| **P1 / High** | Resource/data integrity hoặc auth bug có tác động đáng kể | Giao owner và deadline ngắn |
| **P2 / Medium** | Nullness/exception có thể ảnh hưởng chức năng quan trọng | Lập kế hoạch sửa theo sprint |
| **P3 / Low** | Maintainability, style hoặc dead code ít ảnh hưởng runtime | Xử lý theo lịch cải thiện |
| **Unknown** | Thiếu call target, source model hoặc evidence | Giao điều tra, không tự hạ thành Low |

Mức và thời hạn cụ thể phải phù hợp policy của tổ chức. Đây là ví dụ để thiết kế quy trình, không thay thế severity taxonomy hoặc incident response hiện hành.

### 7.1. Tách impact khỏi confidence

Một finding có impact cao nhưng confidence thấp vẫn cần được điều tra sớm. Hãy giữ hai chiều: **risk/impact** là hậu quả nếu giả thuyết đúng; **evidence/confidence** là mức hỗ trợ cho giả thuyết. Cách này giúp ưu tiên xác minh cảnh báo có hậu quả lớn mà chưa đủ bằng chứng.

## 8. Đặt SLA cho triage và xử lý

SLA có thể quy định thời gian tối đa để phản hồi và phân loại, thời gian để có kế hoạch sửa, và thời gian để hoàn tất hoặc xin waiver. Không nên gộp tất cả thành “fix trong N ngày” vì bug phức tạp có thể cần thiết kế hoặc migration.

Ví dụ policy minh họa:

| Mức | Triage ban đầu | Kế hoạch/mitigation | Mốc xử lý |
|---|---:|---:|---|
| Critical | Trong ngày làm việc hoặc theo incident policy | Ngay khi xác nhận | Theo security incident process |
| High | 1 ngày làm việc | 2 ngày làm việc | Sprint hiện tại hoặc deadline được duyệt |
| Medium | 3 ngày làm việc | Sprint planning | Theo kế hoạch team |
| Low | 1 tuần | Backlog grooming | Theo capacity |
| Unknown, impact cao | 1 ngày | Thu thập evidence | Không để quá hạn triage |

Đây là **ví dụ để nhóm xây policy**, không phải SLA chung cho mọi tổ chức.

### 8.1. Đo SLA đúng

Nên đo riêng time to acknowledge, time to triage, time to confirmed decision, time to fix, time to verify, waiver age và số lần gia hạn. Nếu finding bị chuyển sang `Needs investigation` để dừng đồng hồ SLA nhưng không có owner hoặc deadline, số liệu sẽ đẹp giả tạo.

## 9. Baseline: quản lý nợ cũ khi bắt đầu áp dụng

Lần quét đầu tiên trên legacy code thường tạo một tập finding lớn. **Baseline** là cơ chế ghi nhận những finding đã tồn tại ở thời điểm adoption để nhóm không phải sửa tất cả ngay trước khi bắt đầu chặn lỗi mới.

Baseline hữu ích khi nó:

- Gắn với commit, tool version và ruleset cụ thể.
- Định danh finding đủ hẹp.
- Giữ rule, location, logical fingerprint và trạng thái.
- Phân biệt nợ cũ với finding mới.
- Có owner, lịch review và kế hoạch giảm dần.
- Không được dùng để che finding mới hoặc lỗi đã thay đổi bản chất.

### 9.1. Ví dụ baseline ban đầu

Giả sử lần quét tại commit `C0` có:

```text
Legacy findings at C0:
  Nullness:        80
  Resource:        25
  Taint:           12
  Maintainability: 140
  Total:          257
```

Nhóm có thể chấp nhận backlog 257 finding để bắt đầu rollout, nhưng cần chia thành finding security/risk cao, correctness, maintainability, false positive cần evidence và finding trùng cần hợp nhất.

Không nên chỉ ghi `baseline count = 257` mà không giữ danh sách logical finding.

### 9.2. Baseline không phải waiver

Baseline trả lời: **finding này đã tồn tại trước mốc adoption hay chưa?** Waiver trả lời: **ai có quyền chấp nhận rủi ro này, vì sao và đến khi nào?**

Một SQL injection có trong baseline vẫn là rủi ro thật; baseline chỉ giúp quản lý rollout, không làm nó an toàn. Security-critical finding có thể cần xử lý ngay dù đã tồn tại ở C0.

## 10. Chặn finding mới mà không buộc sửa toàn bộ nợ cũ trong một lần

Một chính sách thường dùng:

- Không cho finding mới vượt ngưỡng policy.
- Cho finding cũ tiếp tục được theo dõi trong baseline.
- Khi code sửa một finding cũ, không cho nó quay lại.
- Nếu thay đổi làm finding cũ tăng mức độ hoặc tạo đường mới, triage như finding mới.
- Không cho baseline tăng vô hạn hoặc thêm finding mới bằng một lần refresh tùy tiện.

### 10.1. Diff-based gate

```text
Baseline at C0
     |
     v
Scan commit C1
     |
     v
Match logical findings
     |
     +---- New findings ------> Apply PR gate
     |
     +---- Unchanged old -----> Track backlog
     |
     +---- Updated old -------> Re-triage
     |
     +---- Resolved ----------> Verify and close
```

Ghép finding cần cẩn trọng. Nếu fingerprint chỉ dùng `(ruleId, filePath)`, một lỗi mới cùng file có thể bị nhận nhầm là nợ cũ. Nên dùng logical location/trace phù hợp và xử lý ambiguous match như trường hợp cần review.

### 10.2. Không dùng new-only để bỏ qua finding nghiêm trọng đã biết

Chính sách chỉ chặn finding mới không nên tự động miễn xử lý critical. Có thể áp dụng **risk override**: finding có impact cao vẫn phải có owner, mitigation và deadline dù đã tồn tại trước baseline.

## 11. Sửa cấu hình analyzer: phân biệt lỗi config và lỗi code

Trong dự án cũ, cảnh báo sai có thể do source set bị thiếu, generated source bị đưa vào scope không phù hợp, classpath không đầy đủ, target Java version sai, annotation processor chưa chạy, framework model hoặc source/sink configuration thiếu, ruleset cũ không hỗ trợ cú pháp, plugin không tương thích hoặc task chỉ chạy trên một module.

Trước khi sửa code hoặc suppress, cần xác định cảnh báo phản ánh **code**, **mô hình analyzer** hay **cấu hình chạy**.

| Nguyên nhân | Dấu hiệu | Người phối hợp |
|---|---|---|
| Bug trong code | Rule đúng, đường đi khả thi | Module owner/developer |
| False positive do semantics | Guard/contract/ownership chứng minh an toàn | Developer + analyzer/security reviewer |
| Thiếu classpath/type | Unresolved symbol hoặc call target | Build/platform + module owner |
| Scope thiếu | Module/source set không chạy | Platform owner |
| Rule config sai | Rule/property không đúng mục tiêu | Platform + rule owner |
| Tool limitation | Rule không mô hình được framework/path | Security + platform |
| Incomplete run | Timeout/OOM/parser failure | Platform owner |

Không nên dùng một cách sửa cho mọi loại nguyên nhân.

## 12. Quản lý source set và generated code trong Java build

Một dự án Gradle có thể có source set:

```text
src/main/java
src/test/java
src/integrationTest/java
build/generated/sources/annotationProcessor/java/main
```

Một dự án Maven có thể dùng thư mục source tùy biến hoặc plugin thêm generated source. Cần xác định:

- Source nào đi vào artifact production?
- Source nào được compile/test?
- Generated code có được analyzer hỗ trợ không?
- Rule nào phải áp dụng cho test hoặc integration test?
- Analyzer cần classpath đã compile hay chỉ source?
- File generated có bị quét trùng không?

**Không mặc định exclude toàn bộ generated code là an toàn.** Nếu generated source được đóng gói và có thể tạo sink/entry point, security policy có thể cần phân tích bytecode hoặc scan nguồn sinh ra.

### 12.1. Ví dụ cấu hình Gradle mang tính minh họa

```kotlin
plugins {
    java
    pmd
}

pmd {
    toolVersion = "PINNED_VERSION"
    ruleSetFiles = files("config/pmd/ruleset.xml")
    ruleSets = emptyList()
}
```

Đây là **đoạn cấu hình ý tưởng**; cần kiểm tra plugin/Gradle version và ruleSet DSL của dự án. Không thay PINNED_VERSION bằng một phiên bản tùy ý rồi cho rằng build đã được kiểm chứng.

Sau khi sửa, xác minh task pmdMain hoặc task tương ứng có input source set đúng, ruleset thực tế được tải, report thuộc commit hiện tại, không có NO-SOURCE hoặc SKIPPED bất ngờ và parse/type errors được xử lý đúng.

### 12.2. Ví dụ Maven plugin ở mức cấu trúc

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-pmd-plugin</artifactId>
    <version>PINNED_PLUGIN_VERSION</version>
    <configuration>
        <rulesets>
            <ruleset>config/pmd/ruleset.xml</ruleset>
        </rulesets>
    </configuration>
</plugin>
```

Đây là **mẫu minh họa**, cần xác minh goal, lifecycle binding, plugin version và multi-module behavior. Việc plugin xuất hiện trong pom.xml không chứng minh mvn verify đã chạy analyzer trên mọi module.

## 13. Quy tắc review thay đổi cấu hình

Cấu hình analyzer có thể làm thay đổi hàng nghìn finding mà không sửa một dòng Java. Vì thế cần review:

- Rule nào được thêm, xóa hoặc đổi property?
- Priority/severity mapping có thay đổi không?
- Source set/module nào thêm hoặc bỏ?
- Classpath và generated source có thay đổi?
- Suppression hoặc exclude pattern có rộng hơn?
- Baseline được refresh theo commit nào?
- Số finding raw trước/sau thay đổi ra sao?
- Có sentinel test để chứng minh rule vẫn chạy không?
- Report và completion manifest có thay đổi không?
- Ai phê duyệt nếu thay đổi làm giảm coverage?

### 13.1. Ví dụ diff nguy hiểm

```diff
- include: "src/main/java/**"
+ include: "src/main/java/com/acme/shared/**"
```

Diff này có thể làm report giảm mạnh vì gần như toàn bộ module không còn nằm trong scope. Nó không phải tối ưu vô hại. PR cần nêu **lý do, module bị ảnh hưởng, rủi ro và người duyệt**.

### 13.2. Thay đổi rule cũng cần bằng chứng

Nếu một rule tạo nhiều false positive, không nên xóa rule ngay. Hãy lấy mẫu finding và gán nhãn, xác định pattern gây nhiễu, kiểm tra property/model, tạo negative fixture, thử cấu hình mới trên cùng corpus, so false positive lẫn false negative rồi mới rollout.

## 14. Suppression trong source code: hẹp và có thể truy vết

Một số analyzer hỗ trợ annotation hoặc comment suppression. Cú pháp và phạm vi phụ thuộc tool. Ví dụ minh họa một suppression dạng annotation:

```java
@SuppressWarnings("PMD.SomeRule")
void handleLegacyCallback() {
    // Ngoại lệ phải có justification ở hệ thống quản trị.
}
```

**Không coi annotation này là cú pháp áp dụng cho mọi PMD rule hoặc mọi analyzer.** Cần kiểm tra rule ID và cơ chế suppression của đúng tool/version. Một số tool dùng annotation riêng, XML exclusion hoặc baseline ngoài source.

### 14.1. Nguyên tắc suppression

- Phạm vi nhỏ nhất có thể: statement/method/class tùy khả năng.
- Chỉ rõ rule ID thay vì wildcard.
- Lý do liên kết tới issue/waiver có thể truy vết.
- Owner chịu trách nhiệm.
- Có ngày hết hạn hoặc lịch xem lại.
- Có test/evidence chứng minh ngoại lệ.
- Không che finding mới ở cùng file/module.

### 14.2. Tránh suppression toàn package

Nếu một package có một false positive do framework callback, suppression cả package có thể che SQL injection mới. Nếu tool không hỗ trợ suppression đủ hẹp, cân nhắc external waiver record hoặc cải thiện rule model; không dùng wildcard như cách giải quyết nhanh.

## 15. Waiver: khi nào có thể chấp thuận ngoại lệ?

Waiver là quyết định có kiểm soát để tạm chấp nhận một finding hoặc một chính sách không thể đáp ứng ngay. Nó không phải bằng chứng rằng finding sai.

Có thể cần waiver khi:

- Có rủi ro thật nhưng sửa ngay sẽ gây migration lớn hoặc downtime.
- Một API legacy không thể thay đổi trong release hiện tại.
- Analyzer chưa mô hình được framework nhưng có bằng chứng review bổ sung.
- Một rule maintainability xung đột với constraint kiến trúc đã duyệt.
- Một dependency/vendor code không thể sửa trực tiếp và có mitigation khác.

Không nên cấp waiver chỉ vì “cảnh báo nhiều quá”, “CI đang đỏ”, “không ai muốn sửa”, “tool chắc sai”, “code này chạy lâu rồi” hoặc “finding nằm trong baseline”.

### 15.1. Nội dung bắt buộc của waiver

```yaml
waiverId: "WAIVER-EXAMPLE-001"
finding:
  tool: "ExampleAnalyzer"
  ruleId: "JAVA_RESOURCE_002"
  logicalLocation: "com.acme.legacy.StreamAdapter#open"
  fingerprint: "reviewed-finding-identity"
decision:
  status: "APPROVED"
  justification: "Ownership is transferred to the caller by the documented API contract."
  evidence:
    - "API contract"
    - "Caller lifecycle test"
owner: "legacy-module-owner"
approver: "designated-risk-owner"
createdAt: "2026-12-14"
expiresAt: "2027-03-31"
mitigation: "Callers must close the returned stream; contract test enforces lifecycle."
reviewTrigger:
  - "Ownership contract changes"
  - "Callers are modified"
```

Đây là **schema minh họa nội bộ**, không phải định dạng chuẩn của PMD, SARIF hay sản phẩm quản lý waiver. Không đưa secret hoặc dữ liệu nhạy cảm vào record.

### 15.2. Waiver cần gắn finding logic, không chỉ rule/file

Nếu chỉ ghi ruleId + filePath, một finding mới trong cùng file có thể bị miễn nhầm. Dùng fingerprint/logical location đủ hẹp và yêu cầu review nếu mapping mơ hồ.

### 15.3. Thời hạn và điều kiện hết hiệu lực

Waiver cần hết hiệu lực khi đến ngày expiry, owner rời team hoặc module chuyển chủ, contract/implementation thay đổi, analyzer/rule version đổi đáng kể, mitigation không còn được kiểm tra, finding mở rộng sang path/sink mới hoặc risk approver thu hồi quyết định.

Không gia hạn tự động vô hạn. Mỗi lần gia hạn phải có **bằng chứng hiện tại và người duyệt**.

## 16. Chấp thuận false positive khác chấp thuận rủi ro

**False positive đã xác minh:**

- Rule nói value có thể null tại một điểm.
- Reviewer chứng minh guard chi phối đúng dereference.
- Không có mutation/alias làm thay đổi local.
- Kết luận: điều kiện rule báo không xảy ra trong scope đã phân tích.

**Accepted risk:**

- Một luồng dữ liệu chưa tin cậy có thể đến sink.
- Hệ thống có mitigation khác hoặc chưa thể sửa ngay.
- Rủi ro vẫn tồn tại hoặc chưa loại trừ hoàn toàn.
- Người có thẩm quyền chấp thuận tạm thời.

Không dùng nhãn false positive cho accepted risk để làm đẹp precision của analyzer. Báo cáo chất lượng công cụ sẽ sai và người vận hành có thể bỏ quên rủi ro.

## 17. Quy trình phê duyệt ngoại lệ

```text
Developer / module owner
          |
          v
Tạo waiver request + finding identity
          |
          v
Evidence and impact review
          |
          v
Security/architecture consultation (if needed)
          |
          v
Risk approver decision
       /        \
   Reject      Approve
     |            |
 Fix or       Owner + expiry
 investigate  + mitigation
                  |
                  v
             Register waiver
                  |
                  v
         Periodic/triggered review
                  |
           Expire / renew / revoke
```

### 17.1. Người duyệt phải đọc điều gì?

- Finding và rule cụ thể.
- Đường đi hoặc lý do false positive.
- Impact và khả năng khai thác.
- Những module/callers bị ảnh hưởng.
- Biện pháp giảm thiểu đang tồn tại.
- Lý do không thể sửa ngay.
- Kế hoạch sửa hoặc điều kiện kết thúc.
- Owner và thời hạn.

Một comment “approved by lead” không đủ để kiểm toán nếu không biết lead đã duyệt **finding nào, phạm vi nào và dựa trên bằng chứng gì**.

## 18. Baseline, waiver và suppression phải được quản lý riêng

| Cơ chế | Mục tiêu | Có đồng nghĩa finding sai? | Có cần owner/expiry? |
|---|---|---|---|
| Baseline | Đánh dấu nợ tồn tại trước mốc adoption | Không | Cần owner và kế hoạch giảm nợ |
| Suppression | Không hiển thị/không áp rule ở phạm vi nhất định | Không | Cần justification và scope review |
| False-positive disposition | Ghi nhận rule báo sai đã được xác minh | Có, trong điều kiện cụ thể | Cần evidence; có thể review khi code đổi |
| Waiver | Chấp nhận rủi ro/vi phạm có thời hạn | Không | Có, bắt buộc |
| Exclusion | Không đưa một vùng vào phân tích | Không | Cần phê duyệt scope và completeness impact |

Đừng dùng một file baseline để thay thế hệ thống waiver; đừng dùng suppression annotation để thay thế phân loại false positive.

## 19. Tổ chức rollout quality gate theo giai đoạn

Một dự án legacy nên rollout theo giai đoạn có tiêu chí hoàn thành:

| Giai đoạn | Hành động | Điều kiện chuyển bước |
|---|---|---|
| **0. Inventory** | Liệt kê module, build, source set, analyzer và owner | Có scope và owner |
| **1. Observe** | Chạy advisory, không chặn merge | Report đầy đủ, provenance đúng |
| **2. Triage** | Phân loại finding, tạo baseline và waiver hợp lệ | Finding có owner/trạng thái |
| **3. New-finding gate** | Chặn finding mới vượt policy | Diff/baseline đủ chính xác |
| **4. Risk reduction** | Sửa dần backlog cũ theo ưu tiên | Có xu hướng giảm finding rủi ro |
| **5. Stronger gate** | Mở rộng rule/scope hoặc tăng yêu cầu | Precision, coverage, vận hành ổn định |
| **6. Continuous review** | Rà soát waiver, config và tool version | Không có ngoại lệ hết hạn chưa xử lý |

Không chuyển bước chỉ vì đã qua một số tuần. Cần bằng chứng **coverage, chất lượng triage, completion và khả năng vận hành**.

### 19.1. Observe mode vẫn cần xử lý finding

Observe không có nghĩa “chạy rồi bỏ”. Mỗi finding nên có module owner, rule identity, phân loại hoặc trạng thái cần điều tra, risk level, liên kết issue nếu cần và quyết định baseline/waiver nếu áp dụng.

Nếu không triage ở observe mode, backlog sẽ lớn hơn và việc bật gate sau này khó hơn.

## 20. Quality gate cho finding mới và finding cũ

Một policy có thể phân chia:

- **Finding mới:** chặn nếu vượt ngưỡng và không có waiver hợp lệ.
- **Finding cũ không đổi:** theo dõi backlog; critical vẫn theo risk policy.
- **Finding cũ được cập nhật:** re-triage nếu đường đi, sink hoặc impact thay đổi.
- **Finding resolved:** chỉ đóng sau rerun và evidence.
- **Finding ambiguous:** không tự ghép vào baseline; yêu cầu review.
- **Scan incomplete:** gate không được PASS.

### 20.1. Pseudocode cho gate

```text
function evaluate(scan, baseline, waivers, policy):
    if not scan.complete:
        return INCOMPLETE

    if not scan.matchesExpectedCommitAndRuleset:
        return INCOMPLETE

    if not scan.coverageIsComplete:
        return INCOMPLETE

    for finding in scan.findings:
        if finding.hasValidWaiver(waivers):
            continue

        state = compareWithBaseline(finding, baseline)

        if state == NEW and violates(policy, finding):
            return FAIL

        if state == UPDATED and riskChanged(finding):
            return REQUIRE_TRIAGE

        if criticalRisk(finding):
            return FAIL_OR_ESCALATE

    return PASS
```

Đây là logic minh họa. Hệ thống thực tế phải định nghĩa complete, coverageIsComplete, fingerprint matching và hiệu lực waiver theo tool/report format. Không dùng pseudocode như một thư viện có sẵn.

## 21. Kiểm tra completeness độc lập với số finding

Một scan có thể tạo report rỗng vì module bị exclude, rule bị disable, task NO-SOURCE hoặc SKIPPED, parser không hỗ trợ Java syntax, analyzer timeout/OOM, classpath thiếu, report cũ được dùng từ cache hoặc converter làm mất findings.

Vì vậy cần inventory độc lập:

```text
Expected:
  module: gateway
  sourceSet: main
  requiredRuleGroups: nullness, taint, resource
  commit: C1

Observed:
  gateway/main: completed
  nullness: completed
  taint: timeout
  resource: completed

Decision: INCOMPLETE
```

Không chấp nhận scan là sạch nếu rule taint bắt buộc chưa hoàn tất. Baseline và waiver chỉ áp dụng **sau khi đã có kết quả đáng tin**; chúng không giải quyết incomplete analysis.

## 22. Quản lý thay đổi cấu hình như thay đổi sản phẩm

Mỗi PR thay đổi analyzer/build nên có mô tả:

1. **Mục tiêu:** sửa lỗi plugin, thêm rule, điều chỉnh scope hay giảm nhiễu?
2. **Phạm vi:** module/source set/rule nào bị tác động?
3. **Bằng chứng:** trước/sau có bao nhiêu finding, file nào đổi trạng thái?
4. **Coverage:** expected/analyzed units thay đổi thế nào?
5. **Risk:** có thể bỏ sót loại lỗi nào?
6. **Migration:** baseline hoặc waiver nào cần cập nhật?
7. **Rollback:** nếu report sai hoặc CI tăng lỗi, quay lại thế nào?
8. **Approvals:** module, platform, security/risk owner nào cần review?

### 22.1. Ví dụ thay đổi classpath

Một module dùng reflection và plugin runtime. Analyzer trước đó không thấy implementation vì thiếu dependency. Thêm classpath có thể tạo nhiều finding mới. Đây là **cải thiện bằng chứng**, không nhất thiết là regression của code.

Cần lưu lại thay đổi classpath, tool version và findings mới để reviewer phân biệt “bug mới phát sinh” với “bug cũ nay được phát hiện”.

### 22.2. Nâng version analyzer

Nâng major version có thể thay đổi parser, rule semantics, fingerprint và report. Không tự động refresh baseline ngay sau upgrade. Hãy chạy song song hoặc trên corpus đã nhãn, đối chiếu finding mới/mất/updated, rule ID/default configuration, source mapping/code flow, parse errors/coverage, thời gian/bộ nhớ và suppression behavior.

## 23. Làm việc với false positive mà không hạ chất lượng rule

Một quy trình xử lý:

1. Xác định chính xác rule và version.
2. Đọc mô tả, assumptions và mẫu test.
3. Mở source, caller/callee và trace.
4. Kiểm tra CFG, data flow, alias, ownership hoặc sanitizer.
5. Tạo fixture dương/âm nếu có thể.
6. Xác định nguyên nhân: thiếu model, bug rule, code pattern hợp lệ hay policy mismatch.
7. Chọn giải pháp hẹp: sửa code rõ ràng hơn, bổ sung contract/model, sửa rule hoặc suppression cụ thể.
8. Chạy lại corpus để bảo đảm không làm mất TP khác.
9. Ghi disposition và người review.

### 23.1. Ví dụ nullness

```java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu analyzer báo possible NPE ở dòng cuối, reviewer có thể chứng minh guard chi phối dereference với local không bị gán lại. Đây có thể là false positive của rule nullness cụ thể.

Nhưng nếu code dùng field mutable:

```java
if (this.value == null) {
    return 0;
}
callback.run();
return this.value.length();
```

callback có thể thay đổi field; không được dùng lập luận của local variable để suppress trường hợp này.

### 23.2. Sửa code để biểu đạt contract tốt hơn

Đôi khi code có thể được viết rõ hơn để analyzer hiểu:

- Dùng `Objects.requireNonNull` ở ranh giới hợp đồng.
- Dùng `try-with-resources` khi method sở hữu resource.
- Dùng `PreparedStatement` thay cho nối SQL.
- Chia method để làm rõ guard và state.
- Thêm annotation nullness/ownership nếu framework và tool hỗ trợ.

Không thêm annotation giả hoặc kiểm tra vô nghĩa chỉ để làm warning biến mất. Contract phải đúng với runtime.

## 24. Security finding cần escalation riêng

Các finding liên quan authentication/authorization bypass, SQL/command injection, path traversal, deserialization hoặc unsafe reflection, cryptographic misuse, secret exposure và sensitive data flow có thể cần security reviewer ngay cả khi code thuộc module khác.

Module owner vẫn chịu trách nhiệm phối hợp sửa; security reviewer chịu trách nhiệm đánh giá threat và mitigation.

### 24.1. Không trì hoãn rủi ro cao chỉ vì backlog đã có trước

Một finding critical đã tồn tại trước baseline không tự động được miễn. Baseline giúp quản lý thay đổi mới, còn security policy quyết định có cần xử lý ngay hay không.

Nếu không thể sửa ngay, waiver phải ghi risk owner, exposure/impact, mitigation cụ thể và cách xác minh, deadline và điều kiện hết hiệu lực, kế hoạch sửa hoặc quyết định chấp nhận dài hạn theo thẩm quyền.

## 25. Đo hiệu quả adoption mà không tạo động lực che finding

Không chỉ đo “tổng cảnh báo giảm”. Có thể theo dõi:

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
|---|---|---|
| New findings per change | Lỗi mới được đưa vào | Phải giữ scope/rule ổn định |
| Confirmed bugs fixed | Số bug thật đã xử lý | Cần phân biệt duplicate |
| Baseline backlog | Nợ cũ còn lại | Không chỉ đếm; phân tầng risk |
| Waivers active/expired | Rủi ro đang được chấp thuận | Expired waiver phải được xử lý |
| False-positive rate by rule | Nhiễu của rule | Cần corpus và nhãn nhất quán |
| Scan completion | Phạm vi đã chạy thành công | Không tính skipped là complete |
| Time to triage/fix | Hiệu quả quy trình | Tránh đổi trạng thái để dừng đồng hồ |
| Coverage by module/rule | Độ bao phủ policy | Cần inventory độc lập |
| Config drift | Scope/ruleset thay đổi | Phải giải thích thay đổi |

### 25.1. Không thưởng cho việc giảm số warning bằng suppression

Nếu KPI chỉ là giảm tổng warning, team có động lực tắt rule, exclude folder, tăng threshold, suppress cả class hoặc refresh baseline để nhận finding mới thành cũ.

Đo cả **raw findings, suppressed, baseline, new, resolved, incomplete**. Số cảnh báo giảm chỉ có ý nghĩa khi coverage và rule inventory không suy giảm.

## 26. Tình huống tổng hợp: module billing có backlog cũ

Giả sử lần scan đầu trên module billing cho kết quả:

```text
Nullness:          34
Resource:          12
Taint:               5
Maintainability:   60
Total:             111
```

Team billing chưa thể sửa tất cả trong một sprint.

### 26.1. Bước 1 — Phân loại và gán owner

- 5 taint findings được security reviewer và module owner triage trước.
- 12 resource findings được chia theo ownership và exceptional path.
- 34 nullness findings được gom duplicate theo logical issue.
- 60 maintainability findings được lập backlog theo module/callers.

### 26.2. Bước 2 — Thiết lập baseline và risk override

- Các finding còn tồn tại tại commit C0 được ghi baseline.
- Finding critical không được miễn xử lý chỉ vì cũ.
- Finding mới ở PR C1 bị gate theo policy.
- Waiver chỉ áp dụng cho logical finding được duyệt, không cho toàn folder.

### 26.3. Bước 3 — Giao trách nhiệm

- Billing owner accountable cho backlog.
- Developer phụ trách từng service thực hiện sửa.
- Platform owner sửa classpath và report task.
- Security reviewer xác minh taint/resource.
- Risk approver ký waiver nếu có.

### 26.4. Bước 4 — Xác minh tiến độ

Sau một chu kỳ:

```text
Baseline findings:       111
Resolved and verified:   28
Still open:              78
Active waivers:           3
Expired waivers:          2
New findings:             4
Scan completion:       100%
```

Không thể nói adoption thành công chỉ vì backlog giảm từ 111 xuống 78. Cần xem 4 finding mới, 2 waiver hết hạn, risk distribution và việc 28 finding đã thực sự được xác minh hay chỉ biến mất do cấu hình.

### 26.5. Quyết định tiếp theo

- Điều tra 4 finding mới và sửa theo policy.
- Thu hồi hoặc gia hạn có evidence cho 2 waiver hết hạn.
- Ưu tiên phần backlog có impact cao.
- Kiểm tra coverage/ruleset có giữ nguyên.
- Báo cáo số finding raw và logical defect sau khi loại duplicate.

## 27. Bài tập tự kiểm tra

### Bài 1 — Ownership

Một finding source-to-SQL bắt đầu ở gateway và kết thúc ở persistence. Ai nên là primary owner và những nhóm nào cần tham gia?

### Bài 2 — Phân loại

Một analyzer báo NPE nhưng guard chứng minh local không null trên đường tới dereference. Đây là false positive hay accepted risk? Bằng chứng nào cần ghi?

### Bài 3 — Baseline

Repository có 300 finding ở lần scan đầu. Baseline có nghĩa là 300 vấn đề đã được xác minh là an toàn không? Giải thích.

### Bài 4 — Finding critical cũ

Một SQL injection critical tồn tại trước baseline. Chính sách chỉ chặn finding mới. Có nên tự động miễn finding này không? Vì sao?

### Bài 5 — Config change

Một PR thay include pattern từ toàn bộ source production sang một package. Những câu hỏi nào cần review trước khi merge?

### Bài 6 — Waiver

Một resource finding được cho là false positive vì ownership chuyển cho caller. Hãy nêu các trường bắt buộc của waiver hoặc false-positive disposition và bằng chứng cần có.

### Bài 7 — Suppression

Một developer dùng wildcard để suppress cả package vì một warning. Rủi ro gì và nên thu hẹp thế nào?

### Bài 8 — SLA

Vì sao cần tách time to triage, time to fix và time to verify? Điều gì xảy ra nếu chỉ đo một SLA tổng?

### Bài 9 — Incomplete scan

Task pmdMain trả NO-SOURCE trong module có Java production files. Có thể xem report rỗng là clean không? Ai cần xử lý?

### Bài 10 — False positive và accepted risk

Một finding SQL injection có thể khai thác nhưng nhóm quyết định trì hoãn sửa do migration. Có được gắn nhãn false positive không? Quy trình đúng là gì?

### Bài 11 — Nâng tool version

Sau khi nâng analyzer, finding tăng 40%. Có nên refresh baseline ngay? Cần so sánh những dữ liệu nào?

### Bài 12 — KPI

Một team giảm 50% warning bằng cách disable hai rule. Vì sao KPI giảm cảnh báo không phản ánh adoption tốt hơn? Cần đo thêm gì?

### Bài 13 — RACI

Ai accountable cho việc sửa bug trong module? Ai accountable cho việc duy trì task build? Ai phê duyệt waiver security? Giải thích vì sao các quyền này không nên nhập nhằng.

### Bài 14 — Đóng finding

Một warning biến mất sau PR nhưng module bị exclude trong cùng PR. Có thể đánh dấu resolved không? Cần bằng chứng gì?

### Bài 15 — Waiver hết hạn

Một waiver đã hết hạn nhưng mitigation vẫn còn. Có thể tự gia hạn không? Ai cần review và thông tin gì phải cập nhật?

### Gợi ý đáp án

- **Bài 1:** Một owner điều phối được chỉ định, thường là module owner của luồng hoặc service sở hữu logical defect; gateway và persistence cùng phối hợp, security reviewer đánh giá source/sink. Không để hai module đùn trách nhiệm.
- **Bài 2:** False positive nếu chứng minh guard áp dụng cho đúng local, nhánh null kết thúc và không có mutation. Ghi rule/version, location, path reasoning và reviewer.
- **Bài 3:** Không. Baseline chỉ ghi nhận finding đã tồn tại ở mốc C0; chúng vẫn có thể là bug thật và cần phân loại/ưu tiên.
- **Bài 4:** Không tự miễn. Risk policy có thể yêu cầu xử lý ngay hoặc waiver có mitigation, owner và deadline.
- **Bài 5:** Module/file/rule bị loại, lý do, coverage, finding raw trước/sau, security impact, sentinel test và approver.
- **Bài 6:** Logical finding identity, rule/tool, justification, owner, approver, expiry, mitigation, evidence caller đóng resource và contract ownership.
- **Bài 7:** Có thể che finding mới trong package. Dùng suppression hẹp theo rule/location hoặc waiver riêng có fingerprint và expiry.
- **Bài 8:** Triage là quyết định bản chất; fix là thay đổi code; verify là chứng minh đã sửa. Một SLA tổng không cho biết bottleneck và có thể bị thao túng bằng trạng thái.
- **Bài 9:** Không. Đây là incomplete/scope gap. Platform owner kiểm tra source set/task wiring, module owner xác nhận inventory.
- **Bài 10:** Không. Đây là accepted risk hoặc unresolved risk. Cần security review, risk approver, mitigation, owner, expiry và kế hoạch sửa.
- **Bài 11:** Không. So rule semantics, TP/FP/FN trên corpus, scope, parser errors, fingerprints, report mapping và thời gian/bộ nhớ trước khi cập nhật baseline.
- **Bài 12:** Rule inventory và coverage giảm; cần đo raw/suppressed/new/resolved, scan completion, recall corpus, waiver và config diff.
- **Bài 13:** Module owner chịu trách nhiệm chất lượng module; platform owner chịu trách nhiệm build task/config; risk approver có thẩm quyền chấp nhận rủi ro security. Ranh giới rõ tránh tự phê duyệt thay đổi ảnh hưởng chính mình.
- **Bài 14:** Không. Finding có thể biến mất vì scope bị loại. Cần quét lại đúng module/rule và xác minh code condition.
- **Bài 15:** Không tự gia hạn. Owner và risk approver xem lại mitigation, risk, contract, code change và thời hạn mới; ghi decision mới.

## 28. Checklist trước khi đưa static analysis vào legacy project

- [ ] Có inventory module, source set, generated code, build system và analyzer.
- [ ] Mỗi module có owner và người điều phối finding liên module.
- [ ] Có RACI cho developer, module, platform, security và risk approver.
- [ ] Finding có trạng thái phân biệt bug, false positive, accepted risk, duplicate và incomplete.
- [ ] Có điều kiện đóng finding và bằng chứng rerun/test.
- [ ] Baseline gắn với commit, ruleset và logical finding identity.
- [ ] Baseline không tự miễn security-critical findings.
- [ ] Finding mới được so với baseline bằng fingerprint đủ hẹp.
- [ ] Rule, source set, classpath và task build được review khi thay đổi.
- [ ] Suppression không dùng wildcard rộng và có justification.
- [ ] Waiver có owner, approver, evidence, mitigation và expiry.
- [ ] Waiver hết hạn hoặc trigger thay đổi được đưa vào review.
- [ ] False positive không bị dùng để che accepted risk.
- [ ] Quality gate phân biệt PASS, FAIL và INCOMPLETE.
- [ ] NO-SOURCE, SKIPPED, timeout, OOM và parser errors được xử lý đúng.
- [ ] Có SLA riêng cho triage, fix và verify.
- [ ] Có security escalation cho auth, injection, secret và sensitive-data flow.
- [ ] Có KPI cho raw/new/resolved/suppressed/waived/incomplete và coverage.
- [ ] Có pilot/observe stage trước khi bật gate rộng.
- [ ] Có rollback và người duyệt khi thay đổi làm giảm coverage.

## 29. Tổng kết

Áp dụng phân tích tĩnh cho dự án Java lâu năm là một quá trình quản trị chất lượng liên tục. Analyzer có thể tạo hàng nghìn finding, nhưng **giá trị chỉ xuất hiện khi mỗi finding được phân loại, giao đúng người, xử lý theo rủi ro và đóng bằng bằng chứng**. Module owner chịu trách nhiệm kết quả của module; platform owner giữ build và phạm vi phân tích; security/architecture reviewer xác minh vấn đề chuyên môn; risk approver quyết định ngoại lệ trong thẩm quyền.

Baseline giúp triển khai dần mà không buộc sửa mọi nợ cũ trong một lần, nhưng không biến bug cũ thành an toàn. Suppression chỉ nên áp dụng hẹp. Waiver phải có justification, evidence, owner, approver, mitigation và expiry. Mọi thay đổi ruleset, classpath, source set, include/exclude hoặc task cần review vì chúng có thể thay đổi khả năng phát hiện mà không thay đổi source code.

Một chương trình adoption tốt kết hợp **ownership rõ, backlog có ưu tiên, cấu hình có kiểm soát, quality gate theo giai đoạn và số liệu không khuyến khích che finding**. Khi đó nhóm có thể đưa phân tích tĩnh vào IDE, build và CI từng bước, giảm nợ kỹ thuật cũ, chặn lỗi mới và giữ bằng chứng về những gì đã thực sự được phân tích.
