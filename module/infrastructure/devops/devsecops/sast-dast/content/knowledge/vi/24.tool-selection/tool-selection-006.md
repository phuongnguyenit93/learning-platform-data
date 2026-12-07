# Kiểm tra giấy phép, tính năng theo phiên bản và chi phí vận hành

## 1. Bài toán: công cụ “miễn phí” nhưng pipeline vẫn không đáp ứng yêu cầu

Một nhóm phụ trách 12 repository Java/Spring và TypeScript chuẩn bị triển khai chương trình DevSecOps. Họ muốn dùng **Semgrep** để phản hồi nhanh trên pull request, **CodeQL** để tìm đường dữ liệu phức tạp và **OWASP ZAP** để kiểm thử ứng dụng staging đang chạy. Người quản lý hỏi: “Cả ba đều có mã nguồn công khai hoặc phiên bản miễn phí, vậy có thể dùng mọi tính năng cho hệ thống thương mại mà không phát sinh chi phí chứ?”.

Câu trả lời là **không thể suy ra từ chữ “open source” hoặc “free”**. Cần phân biệt:

- Giấy phép của **engine, CLI, bộ quy tắc, add-on và dịch vụ quản lý**; quyền sử dụng có thể khác nhau.
- Tính năng **thực sự khả dụng** trong đúng phiên bản, gói dịch vụ, môi trường CI và quyền tài khoản.
- Chi phí **sở hữu và vận hành** ngoài giá thuê bao: runner, tài nguyên build, lưu trữ, test environment, xác thực scanner, xử lý false positive, cập nhật rule và hỗ trợ sự cố.
- Phạm vi ứng dụng: kiểm tra source thương mại, dùng nội bộ, bán dịch vụ quét cho khách hàng, đưa công cụ vào sản phẩm phân phối hoặc cung cấp SaaS cho bên thứ ba là những **tình huống sử dụng khác nhau**.
- Giá trị tạo ra: một công cụ có license $0 vẫn có thể rất tốn giờ triage, trong khi một công cụ trả phí có thể giảm chi phí vận hành nếu kết quả tốt hơn.

Bài thuộc chương **Lựa chọn công cụ** của module **DEVSECOPS_SAST_DAST**. Module hướng dẫn phân biệt **SAST** với **DAST**, dùng **Semgrep, CodeQL, ZAP** để phát hiện lỗ hổng, xác minh kết quả, xử lý cảnh báo sai và đưa kiểm tra vào CI/CD. Trọng tâm bài này là **quy trình thẩm định giấy phép, kiểm tra tính năng trên bản dùng thật và ước tính tổng chi phí sở hữu**, không phải khuyến nghị mua một nhãn hiệu cụ thể.

**Phạm vi thời điểm:** tài liệu dùng các nguồn chính thức được đối chiếu tại thời điểm biên soạn **07/12/2026**. Tính năng, giới hạn gói, điều khoản, giá, tên SKU và trạng thái add-on có thể đổi. Trước khi mua/triển khai, phải xác nhận lại văn bản đang có hiệu lực và hợp đồng thực tế. Những số tiền trong bài thực hành chỉ là **giả định học tập**, không phải báo giá.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **license**, **entitlement**, **feature availability**, **runtime compatibility** và **total cost of ownership (TCO)**.
2. Kiểm tra giấy phép theo **thành phần**: engine, rules/query packs, CLI, scanner image, plugin/add-on, hosted platform và dịch vụ hỗ trợ.
3. Đặt đúng câu hỏi pháp lý về sử dụng nội bộ, quét source đóng, phân phối lại công cụ/rules và cung cấp dịch vụ cho khách hàng.
4. Xây dựng ma trận tính năng theo **tool/version/edition/plan/add-on/OS/language/build mode** rồi kiểm chứng bằng PoC.
5. Tính chi phí compute, license, runner, lưu trữ, điều tra findings, quản trị rules, hỗ trợ và downtime.
6. Thiết kế phép thử so sánh Semgrep/CodeQL/ZAP có scope, test fixtures và mẫu số coverage giống nhau.
7. Giải thích vì sao “không có alert” hoặc “scanner chạy thành công” không đồng nghĩa đạt mục tiêu bảo mật.
8. Lập hồ sơ đề xuất mua/dùng với bằng chứng, rủi ro còn lại, chủ sở hữu và trigger đánh giá lại.

## 2. Năm lớp phải thẩm định riêng

| Lớp | Câu hỏi cần trả lời | Ví dụ dễ nhầm |
|---|---|---|
| **Giấy phép (license)** | Tổ chức có quyền dùng, sửa, phân phối hoặc cung cấp như dịch vụ theo điều khoản nào? | Repository queries MIT không đồng nghĩa CLI/engine cũng MIT. |
| **Entitlement / gói sử dụng** | Tenant/tổ chức hiện được bật quyền gì, dùng bao nhiêu seat/repo/scan? | “Có bản Free” không đồng nghĩa mọi tính năng Pro đều ở Community CLI. |
| **Tính năng theo phiên bản** | Exact version/build/add-on có chức năng cần không, đang stable/beta hay bị deprecate? | Tài liệu mô tả add-on ZAP bản mới, image CI đang chứa bản cũ. |
| **Khả năng vận hành** | Scanner có chạy được trên OS, ngôn ngữ, framework, network và build của mình? | CodeQL bundle có query nhưng extractor/build không tạo database hợp lệ. |
| **Chi phí trọn đời** | License + hạ tầng + thời gian kỹ sư + nâng cấp + lưu trữ + xử lý sự cố là bao nhiêu? | Tool miễn phí nhưng cần nhiều ngày sửa scanner authentication. |

Một bảng đánh giá tốt phải có **năm kết luận độc lập**, không một cột “đáp ứng: có/không” duy nhất.

### 2.1. Bằng chứng có trọng lượng khác nhau

Ưu tiên **văn bản license chính thức/hợp đồng có hiệu lực**, tài liệu vendor cho bản cụ thể và kết quả PoC thực trên môi trường của tổ chức. Blog, slide bán hàng, bài so sánh cộng đồng và ý kiến trong issue có thể hữu ích để đặt câu hỏi, nhưng không tự thay thế legal terms hay thử nghiệm chức năng.

### 2.2. Quyết định kỹ thuật không phải tư vấn pháp lý

Kỹ sư cần **thu thập đúng giấy phép, phạm vi và bằng chứng** để bộ phận pháp chế/procurement ra quyết định khi sử dụng có rủi ro. Không nên tự suy ra “giấy phép cho phép thương mại” nghĩa là **được sao chép mọi rule, bán SaaS scanning hay bỏ qua NOTICE**.

## 3. Phân loại tài sản phần mềm trong một bộ công cụ bảo mật

Một bộ scanner có thể chứa nhiều đối tượng cấp quyền khác nhau:

| Đối tượng | Ví dụ | Nên ghi vào hồ sơ |
|---|---|---|
| **Core engine** | Semgrep Community Edition, ZAP core | Repo, revision, LICENSE, copyright/NOTICE. |
| **CLI/binary bundle** | CodeQL CLI, trình thực thi trong container | Chính xác terms và điều kiện dùng, platform support. |
| **Rules/query packs** | Semgrep Registry rules, CodeQL query packs | License riêng, nguồn, phiên bản, cách chia sẻ/chỉnh sửa. |
| **Add-ons/extensions** | ZAP marketplace add-ons, authentication integrations | Add-on ID, version, status, license/third-party deps. |
| **Container image** | Image scanner trong CI | Tag/digest, nguồn registry, SBOM/third-party notices. |
| **Hosted platform** | Dashboard/managed scanning/AI triage | ToS, DPA, dữ liệu gửi lên, entitlement, pricing metrics. |
| **Integrations** | GitHub Actions, GitLab template, IDE plugin | Version action, token scope, terms riêng, quyền API. |
| **Support/services** | Vendor support, incident SLA, onboarding | Contract, thời gian xử lý, giới hạn môi trường/coverage. |

**Giấy phép của repository nguồn không tự bao phủ tất cả artifact mà pipeline tải về.** Đặc biệt, một công cụ lõi OSS có thể có rules, add-on, dashboard hoặc hỗ trợ thương mại theo điều khoản khác.

## 4. Đọc giấy phép đúng theo use case

Hãy mô tả **hành vi định làm**, không chỉ tên công ty:

1. **Sử dụng nội bộ:** chạy tool trên mã nguồn của chính tổ chức.
2. **Phân tích mã nguồn đóng:** dùng tool cho repository không công khai.
3. **Chỉnh sửa engine/rules:** tạo bản fork, custom rule hoặc patch.
4. **Phân phối lại:** đưa binary/rules/bộ scanner vào sản phẩm, appliance hoặc image giao khách hàng.
5. **Dịch vụ cho khách hàng:** công ty tư vấn chạy scan hoặc cung cấp kết quả cho tổ chức khác.
6. **SaaS scanner:** cung cấp một ứng dụng mà khách hàng tự gửi source và sử dụng tool của mình làm backend.
7. **Hosted analysis:** gửi source/snippet/metadata lên vendor để chạy hoặc triage.
8. **Đóng góp rules:** gửi rule tự viết vào registry, chịu contributor agreement và licensing liên quan.

### 4.1. Ma trận pháp lý tối thiểu

| Câu hỏi | Minh chứng cần có |
|---|---|
| Có cho phép dùng nội bộ trên source đóng? | License/ToS phù hợp chính xác edition và use case. |
| Có cần thuê bao cho repository private? | Docs, hợp đồng và trạng thái entitlement của tổ chức. |
| Có được sửa và phân phối engine không? | Điều khoản license, bản quyền và obligations khi phân phối. |
| Có được chép/chia sẻ bộ rules cho khách hàng? | **License của rules**, không chỉ engine. |
| Có hạn chế service-bureau/SaaS/competitor không? | Điều khoản giới hạn mục đích sử dụng. |
| Khi dùng library/add-on khác license có nghĩa vụ bổ sung? | SBOM, LICENSE, NOTICE, third-party notices. |
| Dữ liệu được lưu và dùng vào mục đích gì? | Data processing terms, privacy, retention, region và hợp đồng. |
| Điều khoản có thay đổi theo bản release/contract? | Ngày có hiệu lực, URL/version và lịch review lại. |

**Lưu link/tệp snapshot của văn bản pháp lý kèm ngày thẩm định**, nhưng không sao chép toàn văn license vào mọi ticket. Nếu hợp đồng enterprise có điều kiện khác public website, **hợp đồng đã ký** mới là nguồn chính cho tổ chức.

## 5. Semgrep: tách Community engine, rules và AppSec Platform

Semgrep là ví dụ rõ nhất cho việc cần thẩm định nhiều lớp.

### 5.1. Semgrep Community Edition engine

Theo trang Community Edition và repository chính thức, **Semgrep Community Edition (CE) engine là open source theo LGPL-2.1**. Đây là thông tin về **engine**; LGPL có các nghĩa vụ cụ thể khi sử dụng, thay đổi hoặc phân phối lại tùy ngữ cảnh. Không hiểu từ “LGPL-2.1” rằng mọi rule, dịch vụ quản lý và thành phần trả phí cùng giấy phép này.

Nguồn: [Semgrep Community Edition](https://semgrep.dev/products/community-edition/) và [repository semgrep/semgrep](https://github.com/semgrep/semgrep).

### 5.2. Semgrep-maintained Community rules

Bộ rules chính thức trong repository `semgrep-rules` được cung cấp theo **Semgrep Rules License v1.0**, không phải tự động theo LGPL của engine. Tài liệu license công bố cho phép sử dụng theo mục đích **nội bộ của chính doanh nghiệp**, nhưng đặt giới hạn về **phân phối rules hoặc cung cấp cho bên khác dưới dạng dịch vụ**. Khi sử dụng rules của vendor trong một sản phẩm thương mại/quét thuê hoặc đưa vào image phân phối, phải rà soát thỏa thuận tương ứng trước.

Nguồn: [Semgrep Rules License v1.0](https://semgrep.dev/legal/rules-license/) và [repository semgrep-rules](https://github.com/semgrep/semgrep-rules).

### 5.3. Semgrep AppSec Platform và gói Free/Teams/Enterprise

Semgrep có các **gói dịch vụ/quyền sử dụng** với khả năng quản lý findings, các rules/engine/chức năng phân tích sâu và giới hạn sử dụng khác nhau. Lưu ý: một gói **hosted Free Edition** có thể cung cấp một số tính năng Pro trong giới hạn của gói; nó **không đồng nghĩa** với chạy CE engine local hoàn toàn độc lập. Các chức năng hỗ trợ cross-file/interprocedural, supply-chain, secrets, dashboard, RBAC, API, SSO và hỗ trợ vendor cần tra đúng **bảng tính năng gói hiện hành**, vì nội dung và hạn mức có thể thay đổi.

Nguồn: [Semgrep Pricing & Plans](https://semgrep.dev/pricing/) và [Semgrep Pro Engine](https://semgrep.dev/products/pro-engine/).

### 5.4. Bảng phân biệt trong hồ sơ mua sắm

| Thành phần | Kết luận thẩm định đầu tiên | Bằng chứng tiếp theo |
|---|---|---|
| CE engine | LGPL-2.1 theo repository chính thức. | Version, source/license notice, kịch bản sử dụng/phân phối. |
| Semgrep-maintained rules | Semgrep Rules License v1.0, điều kiện dùng riêng. | Ruleset ID, nguồn, có copy/redistribute/service không? |
| Custom rules do tổ chức tự tạo | Quyền do tác giả/hợp đồng nội bộ xác định. | Repository license, provenance, dependency của rule. |
| Managed Platform | Dịch vụ có ToS/subscription. | Plan, quota, dữ liệu gửi lên, tính năng và hợp đồng. |
| Pro Engine / Pro rules | Phụ thuộc entitlement/plan theo thời điểm. | PoC đúng tài khoản, ngôn ngữ, CLI mode và project. |
| Cloud/SCA/Secrets chức năng bổ sung | Không suy từ sự có mặt của CE CLI. | Edition, repo cap, contributors, API và scan mode. |

### 5.5. Ví dụ sai và đúng

Sai: “Semgrep có license LGPL nên công ty được đóng gói mọi rule registry vào SaaS bán cho khách”.

Đúng hơn: “Engine CE LGPL-2.1; bộ rules vendor có terms khác; SaaS/mục đích phục vụ khách cần legal review và có thể cần thỏa thuận riêng. Tính năng thực tế phải xác minh trong plan được mua”.

## 6. CodeQL: query repository MIT không đồng nghĩa CLI/engine MIT

### 6.1. Hai vật thể có giấy phép khác nhau

Repository [github/codeql](https://github.com/github/codeql) chứa **queries và libraries**, được công bố theo **MIT License**. Nhưng **CodeQL CLI và engine** được phát hành/điều chỉnh theo **điều khoản riêng**. Không được chỉ nhìn LICENSE của `github/codeql` rồi kết luận có thể dùng `codeql` binary cho mọi mục đích thương mại mà không có điều kiện.

GitHub Docs về [CodeQL CLI](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-cli) nêu điều kiện sử dụng theo loại repository và sản phẩm/licensing. Trang chính thức phân biệt sử dụng trên **public repositories** và việc dùng trên **private repositories thuộc tổ chức có entitlement GitHub Code Security** theo điều kiện hiện hành. Sử dụng CLI cho closed-source code trong tình huống khác cần kiểm tra điều khoản/hợp đồng tương ứng; không khẳng định một giấy phép miễn phí tự động áp dụng.

### 6.2. Những trường phải hỏi procurement

- Project là public hay private? Nằm trên GitHub, Azure DevOps, on-prem hay nơi khác?
- Organization có GitHub Code Security license/SKU hoặc điều khoản riêng không?
- CLI được chạy local, CI nội bộ, SaaS hay trong sản phẩm phân phối cho khách?
- Có dùng GitHub code scanning để upload findings không, và quyền đó có nằm trong plan?
- Số repositories/active committers/billing meters theo hợp đồng hiện tại là bao nhiêu?
- Có giới hạn language, repository size hoặc chức năng quản trị riêng cho SKU không?
- Có cần chạy CodeQL trên sản phẩm bên ngoài GitHub hoặc repository của khách hàng không?
- Terms của CLI/bundle hiện tại là gì, bản nào, có thay đổi sau lần gia hạn hợp đồng không?

**Không sử dụng một bảng giá cũ làm bằng chứng entitlement hiện nay.** Nếu cần con số thực tế, lấy từ tổ chức đã đăng nhập hoặc báo giá vendor tại thời điểm quyết định.

### 6.3. Những lệnh kỹ thuật kiểm chứng khác giấy phép

```bash
# Chạy sau khi đã cài đúng CodeQL CLI bundle trong môi trường có quyền sử dụng.
codeql version
codeql resolve languages
codeql resolve packs

# Lệnh dưới đây chỉ xem trợ giúp, không chạy scan.
codeql database create --help
```

Một lệnh chạy được **không tự chứng minh tổ chức có quyền sử dụng cho use case cụ thể**. Ngược lại, có hợp đồng hợp lệ chưa bảo đảm CLI hỗ trợ image CI, libc/OS hoặc ngôn ngữ cần phân tích.

### 6.4. Cấu hình môi trường khác chức năng query

Một CodeQL query có thể tồn tại và engine chạy được, nhưng việc xây **database đúng** cho Java/Spring, Kotlin hoặc TypeScript có thể phụ thuộc build command, compiler, dependency extraction, generated code hoặc language mode. Phải thử trên repository thật và kiểm tra **source roots được cover**, không chỉ kết quả SARIF có vài findings.

Nguồn bổ sung: [Setting up the CodeQL CLI](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/set-up-codeql-cli).

## 7. OWASP ZAP: core Apache-2.0 và add-on lifecycle

### 7.1. License của ZAP core

ZAP core được công bố theo **Apache License 2.0**. Khi đóng gói lại hoặc phân phối, cần đọc nghĩa vụ về license/NOTICE và các thư viện third-party đi kèm thay vì chỉ dựa vào nhãn “miễn phí”.

Nguồn: [zaproxy/zaproxy](https://github.com/zaproxy/zaproxy) và [ZAP Legal Notice](https://github.com/zaproxy/zaproxy/blob/main/LEGALNOTICE.md).

### 7.2. Không mặc định mọi add-on có cùng trạng thái hoặc giấy phép

[ZAP Marketplace](https://www.zaproxy.org/addons/) liệt kê add-ons theo **ID, version, release status, author và ngày cập nhật**. Các add-on có thể đến từ core team hoặc cộng đồng; tính năng active scan, API import, browser automation, authentication và reporting phụ thuộc chính xác add-ons đang được cài trong image/job. **Giấy phép và dependencies của từng add-on cần kiểm tra riêng** khi đóng gói hoặc triển khai.

Một hình ảnh ZAP Desktop phiên bản mới **không chứng minh** container image trong CI có đúng add-on hoặc đúng release status.

### 7.3. Các mức trưởng thành của add-on

| Trạng thái / nguồn | Câu hỏi cần hỏi |
|---|---|
| **Release** | Có đang được bảo trì, có regression tests và tương thích core version? |
| **Beta** | Tính năng nào chưa ổn định, có thay output/schema hoặc auth flow không? |
| **Alpha** | Có nên dùng trong gate chặn release hay chỉ pilot? |
| **Community add-on** | Ai là maintainer, license, issue response và update cadence? |
| **Add-on bundled in CI image** | Exact ID/version có được pin và audit sau nâng image không? |
| **Add-on được tải lúc job chạy** | Nguồn, chữ ký/checksum, rate limit và thay đổi bất ngờ là gì? |

Không nói “ZAP hỗ trợ OpenAPI import/GraphQL/gRPC/authentication” như một tính năng đồng nhất trong mọi distribution và version. Thay vào đó lập **test matrix với plugin ID và thao tác thật**.

### 7.4. Chi phí ZAP không đồng nghĩa giá license

ZAP core Apache-2.0 không có phí license core thông thường, nhưng còn:

- Runner compute, memory, proxy, browser driver.
- Add-on updates, image provenance và các phụ thuộc.
- Xây authentication context, test accounts, session renewal.
- Môi trường staging/fixtures, sandbox, rate-limit safeguards.
- Xử lý HTTP messages, false positives, scanner timeout và xác minh.
- Bảo vệ HAR/ZAP session/report có cookies và dữ liệu nhạy cảm.
- Chi phí phát hiện rồi sửa regressions do active scan hoặc môi trường bị ảnh hưởng.

Một công cụ license $0 có thể cần ngân sách vận hành đáng kể để **scan có xác thực và có giá trị thực**.

## 8. Bảng so sánh ban đầu: không biến thành tuyên bố tuyệt đối

| Tiêu chí | Semgrep CE / Platform | CodeQL CLI / GitHub Code Security | ZAP core + add-ons |
|---|---|---|---|
| **Kiểu kiểm thử chính** | SAST trên source; Platform có chức năng bổ sung tùy plan. | SAST phân tích code/database và queries. | DAST quan sát và gửi HTTP tới app đang chạy. |
| **Đầu vào** | Source + rules + config. | Source/build database + query packs. | Target/HTTP/OpenAPI/context/auth/test fixture. |
| **Giấy phép** | Engine CE LGPL-2.1; vendor rules license riêng; Platform terms riêng. | Query repo MIT; CLI/engine terms riêng. | Core Apache-2.0; add-ons/third-party cần rà soát. |
| **Mức “free”** | CE không giống hosted Free Edition/Pro entitlement. | Public-repo và private-repo use phụ thuộc CodeQL terms/plan. | Core free OSS, nhưng hạ tầng và công vận hành không miễn phí. |
| **Tính năng ảnh hưởng phiên bản** | Language, rules, cross-file, taint, platform integrations. | CLI bundle, extractor, query pack, language mode, upload. | Core, add-on version/status, browser/automation/auth. |
| **Điểm mạnh để thử** | PR feedback nhanh, custom rules, policy code. | Data-flow/code context theo query/model, security analysis. | Runtime, HTTP headers, auth state, deployment behavior. |
| **Điểm mù** | Runtime config, route/WAF, auth workflow. | Runtime reachability, gateway, session và browser state. | Code branches không reachable, source-to-sink khó quan sát. |
| **Nguồn chi phí đáng kể** | Plan/contributors, CI, rule upkeep, FP triage. | Entitlement, database build, CI compute, triage, upload. | Scanner resources, test env, auth automation, traffic/triage. |

**Đây là bảng định hướng**, không thay feature acceptance test. Một lựa chọn hiệu quả thường là **SAST + DAST bổ trợ**, không bắt buộc chọn độc nhất một tool.

## 9. Ma trận tính năng theo phiên bản: cách ghi để không nhầm “có tên” với “có dùng được”

Một tính năng chỉ được coi là **AVAILABLE_AND_VERIFIED** nếu đáp ứng tất cả điều kiện:

```text
License/permitted use
  ∧ Entitlement/plan enabled
  ∧ Tool/CLI version compatible
  ∧ Rules/add-on/query pack present
  ∧ OS/runtime/language supported
  ∧ Configuration + credentials correct
  ∧ Test case observed expected behavior
```

Nếu thiếu một yếu tố, ghi trạng thái rõ ràng: `LICENSE_UNVERIFIED`, `PLAN_NOT_ENABLED`, `VERSION_UNSUPPORTED`, `MISSING_ADDON`, `CONFIG_NOT_READY`, `NOT_TESTED` hoặc `VERIFIED`.

### 9.1. Mẫu feature matrix

| Feature | Tool/edition | Exact version | Dependency | Plan/license | Test | Result |
|---|---|---|---|---|---|---|
| Java SQLi pattern | Semgrep CE | `semgrep --version` | Rule set đã pin | CE + license rule hợp lệ | Fixture vulnerable/safe | Chưa chạy |
| Cross-file taint | Semgrep Pro theo plan | Version/tenant | Pro engine + rules | Entitlement được xác nhận | Source và sink khác file | Chưa chạy |
| Java data flow | CodeQL CLI | `codeql version` | Java extractor + query pack | Use case được cấp phép | Database + query test | Chưa chạy |
| SARIF upload | CodeQL/GitHub | CLI/Action SHA | Repo permission/API | Plan + token permissions | Upload SARIF thử | Chưa chạy |
| API import | ZAP | Core + add-on IDs | OpenAPI definition | Add-on/license review | Import 6 endpoints | Chưa chạy |
| Authenticated crawl | ZAP | Core + auth add-ons | BFF/session test users | Approved staging only | JSON đúng principal | Chưa chạy |
| Active scan | ZAP | Scanner rules release | Scope/limit/cleanup | Written authorization | Safe staging fixtures | Chưa chạy |

**Không điền “VERIFIED” từ brochure**. Cột kết quả phải trích job ID hoặc report trong PoC.

## 10. Chu kỳ phiên bản: ít nhất sáu thứ cần pin

Một pipeline không phải chỉ có một trường `version`.

1. **CLI/runtime version:** Semgrep CLI, CodeQL CLI bundle, ZAP core.
2. **Rule/query version:** Semgrep ruleset commit, CodeQL query pack version.
3. **Extension/add-on version:** ZAP OpenAPI/active rules/auth add-ons.
4. **Image/toolchain:** container image digest, JDK/Node/OS/libc, browser/driver.
5. **App-under-test build:** commit/image digest của API staging.
6. **CI integration version:** GitHub Action SHA, GitLab template/tag, reporter schema và upload API.

### 10.1. Hồ sơ có thể tái lập

```yaml
# Mẫu ghi nhận PoC, KHÔNG phải cấu hình chính thức của vendor.
evaluation:
  id: TOOL-EVAL-006
  date_utc: "2026-12-07"
  repository: "orders-demo"
  app_build: "orders-demo-17"
  scanner:
    name: "semgrep"
    edition: "community"
    cli_version: "<capture-from-run>"
    rules_source: "<repository-and-commit>"
    rules_license_review: "pending"
  ci:
    os_image_digest: "<sha256-approved>"
    runner_profile: "security-sandbox"
    upload_permissions: "read-only unless specifically required"
  result:
    completion: "NOT_RUN"
    license: "PENDING_REVIEW"
    features: "NOT_TESTED"
```

### 10.2. Nâng version không chỉ kiểm thử “chạy lên”

Khi update scanner/rules/add-on:

- So sánh added/removed rules, severity mapping, output schema và new fingerprints.
- Kiểm tra parser/lang/extractor thay đổi; số file/quy tắc thực sự đã scan.
- Chạy corpus có **known positive + known negative** để phát hiện drift.
- Kiểm tra SARIF/JSON compatibility với dashboard.
- Đánh giá giấy phép/terms mới nếu thành phần/nguồn thay đổi.
- Bảo đảm phiên bản image trong CI đúng với môi trường PoC.
- Lưu kế hoạch rollback nếu false positives tăng đột ngột hoặc auth scan hỏng.

Không tự động tải “latest” cho mọi add-on ngay trước gate quan trọng nếu không có kiểm soát cập nhật và smoke tests.

## 11. Semgrep PoC: kiểm tra engine, rule và coverage thật

### 11.1. Lệnh kiểm tra minh họa

```bash
# Chạy trong môi trường PoC đã cài Semgrep và được cấp quyền phù hợp.
semgrep --version

# Rule do team kiểm soát, đã review license/provenance.
semgrep scan --config ./rules/security.yml --json \
  --output semgrep-eval.json ./src
```

Chú ý `./rules/security.yml` chỉ là **đường dẫn minh họa**, bài này không sinh rule file. Cách cài đặt và flag có thể thay đổi theo CLI version; xác nhận `semgrep scan --help` của bản đã pin.

### 11.2. Bộ kiểm tra feature cần có

| Case | Đích | Expected | Lỗi diễn giải phải tránh |
|---|---|---|---|
| S01 | SQL nối chuỗi trong controller Java | Rule nhận đường pattern/source phù hợp. | “Không alert” dù file bị exclude. |
| S02 | Query parameterized | Không có alert tương ứng theo rule. | Coi hết alert là không còn mọi dạng injection. |
| S03 | Logger ghi token | Tìm secret leakage trong source theo rule được cung cấp. | Cho rằng engine tự biết token runtime. |
| S04 | Source khác file, sink ở service | Test tính năng cross-file thật theo engine/plan. | Dùng CE local nhưng chấm theo brochure Pro. |
| S05 | Generated/vendor sources | Scan scope có exclude hợp lý, nhưng coverage ghi rõ. | Loại cả source ứng dụng nhầm. |
| S06 | Parser error/unsupported syntax | Job báo partial scan, không báo 0 findings. | Suppress lỗi tool bằng shell exit code 0. |

### 11.3. Chỉ số cần lưu

- Time-to-first-result trên PR, duration p50/p95.
- Số file/thư mục được phân tích, skipped files và parser errors.
- Precision/recall **trên corpus đã gán nhãn**, không tự suy ra từ tổng số alerts.
- Số false positives/valid findings và thời gian triage.
- Rule customization effort và độ khó bảo trì khi version đổi.
- Phát hiện thêm khi bật Pro rules/engine so với CE baseline **trong cùng phạm vi test**.

## 12. CodeQL PoC: kiểm tra bundle, database và query packs

### 12.1. Những việc tối thiểu

1. Xác nhận giấy phép CLI use case của tổ chức.
2. Pin một **CodeQL bundle** theo release phù hợp, gồm CLI và compatible queries/libraries.
3. Ghi `codeql version`; kiểm tra `codeql resolve languages` và `codeql resolve packs`.
4. Tạo database từ repository sample theo build mode phù hợp.
5. Ghi command/build logs, extracted source count và warnings.
6. Chạy đúng security query suite; xuất SARIF.
7. Nếu cần, thử upload SARIF với quyền CI tối thiểu và entitlement đã xác minh.
8. Kiểm tra query custom/pack dependency và language coverage.
9. Chạy cùng corpus positives/negatives đã dùng khi so sánh với SAST khác.
10. Đánh giá resource consumption: CPU, RAM, disk, thời gian và cache.

### 12.2. Dữ liệu không được bỏ qua

Một CodeQL database tạo thành công nhưng **không chứa code path cần kiểm tra** hoặc build lỗi/partial extraction thì không thể được coi là scan PASS. Một SARIF file hợp lệ nhưng upload bị từ chối có thể là **REPORTING_ERROR**, tách với việc phân tích đã thành công.

### 12.3. Tương thích hệ điều hành và build

Tài liệu chính thức tại thời điểm kiểm tra lưu ý CodeQL CLI không tương thích với một số bản phân phối Linux **không dùng glibc** như Alpine/musl. Không chọn image theo kích thước nhỏ nhất rồi giả định mọi scanner chạy như nhau. Kiểm chứng **OS/libc/JDK/Node/build tool**, đặc biệt nếu tạo database cần thực thi build script trong môi trường cô lập.

## 13. ZAP PoC: core, add-on và trạng thái xác thực

### 13.1. Snapshot add-ons bắt buộc

Dùng ZAP Marketplace/documentation và actual installed-addons inventory để ghi:

```yaml
# Inventory minh họa, không phải format mặc định của ZAP.
zap:
  core_version: "<from-container>"
  image_digest: "<approved-sha256>"
  addons:
    - id: "openapi"
      version: "<installed-version>"
      status: "<release-beta-alpha-per-marketplace>"
      license_review: "<approved-pending>"
    - id: "ascanrules"
      version: "<installed-version>"
      status: "<verified-status>"
      license_review: "<approved-pending>"
  browser_driver: "<if-used>"
  authentication_context: "<test-context-id>"
```

ID/version được ví dụ hóa để minh họa quy trình inventory, **không khẳng định** chúng đang có hoặc có status nhất định trong bản ZAP người học dùng.

### 13.2. Kiểm tra theo một flow an toàn

| Step | Hành động | Bằng chứng |
|---|---|---|
| 1 | Import OpenAPI của staging đã duyệt. | Number + method/route templates đúng. |
| 2 | Gọi public API bằng fixture. | JSON API thật, không SPA/login fallback. |
| 3 | Đăng nhập test user A. | Session/token hợp lệ, JSON đúng principal. |
| 4 | Gọi GET object A. | 200 với own fixture, backend reached. |
| 5 | Gọi GET object A bằng user B. | Denial theo policy; không lộ owner A. |
| 6 | Passive scan traffic đã quan sát. | Alerts với HTTP messages/contexts. |
| 7 | Active scan **chỉ nếu đã phê duyệt**. | Scope, rate limit, timeout, cleanup. |
| 8 | Xuất báo cáo đã redacted. | Rule/add-on versions, coverage, skipped paths. |

Nếu step 3 thất bại và mọi operation trả `401`, không có bằng chứng kiểm thử protected API; trạng thái phải là **AUTH_NOT_READY / NOT_COVERED**, bất kể ZAP job kết thúc với exit code thuận lợi.

### 13.3. Cân nhắc chi phí browser automation

Các flow OIDC, SPA, MFA, WebSocket và browser-crawling có thể đòi thêm browser driver, CPU/RAM, session handling và artifact redaction. Đây thường là hạng mục **chi phí kỹ sư** lớn, không phản ánh ở giá license.

## 14. Feature claim phải đi qua phép thử quan sát

Một câu trên website như “supports Java”, “supports API scanning” hoặc “supports CI/CD” chưa đủ. Hãy hỏi:

- **Phiên bản nào?** Core, add-on, query pack và SaaS plan nào?
- **Mức hỗ trợ nào?** Parse syntax, semantic analysis, data flow, cross-file, source-sink, autofix hay chỉ pattern?
- **Tính năng mặc định hay optional?** Có cần license token, registry login, feature flag, plugin khác không?
- **Ổn định ra sao?** Stable/release, beta, alpha, deprecated?
- **Chi phí giới hạn?** Scan cap, repository cap, seat/contributor, API rate, compute hoặc data retention?
- **Triển khai nào?** SaaS, self-hosted, air-gapped/on-prem, public/private repository?
- **Được phép sử dụng dữ liệu gì?** Source, secrets, customer data hay chỉ synthetic data?
- **Bằng chứng?** Test case/job ID, CLI flag, exact config và kết quả đúng expected?

### 14.1. Mẫu acceptance criteria cho một feature

```text
Feature: Authenticated DAST trên JSON Orders API
Tool: ZAP core + addons được pin
Environment: staging
Inputs: test user A/B và 2 đơn fixture khác tenant
Must:
  - login A thành công
  - GET A bằng A trả JSON owner A
  - GET A bằng B không lộ data A
  - scanner báo session hết hạn
  - target chỉ nằm trên allowlist
  - report chứa request evidence đã redacted
Must not:
  - gửi credential sang host production/IdP ngoài scope
  - coi 401/302 login là test authorization PASS
Evidence: run ID, build ID, add-on inventory, auth context
```

Một tính năng chỉ được đánh dấu **đạt** nếu các assertion quan trọng chạy trên bản build/config thực tế, không phải qua demo screenshot.

## 15. Lập tiêu chí “hard gates” trước khi chấm điểm công cụ

Không nên dùng ma trận tổng điểm để hợp thức hóa một lựa chọn **vi phạm license hoặc dữ liệu**. Đặt các điều kiện bắt buộc:

1. **Legal:** use case có quyền dùng engine/rules/CLI/add-ons.
2. **Data governance:** xử lý source/PII/secrets đúng quy định; nơi lưu trữ chấp nhận được.
3. **Security:** scanner/runner không cần cấp cloud admin hoặc credential production.
4. **Compatibility:** support ngôn ngữ/framework/OS và có đường build/reproducible scan.
5. **Evidence:** export findings và scan health/coverage để triage.
6. **Scope safety:** với DAST, có quyền quét và cơ chế giới hạn target/side effect.
7. **Lifecycle:** có đường nâng cấp, patch, support hoặc phương án bảo trì.
8. **Contract:** không vượt hạn ngạch/nghĩa vụ phân phối trong mô hình kinh doanh.

Nếu không qua hard gate, quyết định là **NOT_APPROVED_FOR_THIS_USE_CASE** bất kể giá rẻ hoặc số sao trên GitHub.

## 16. Sau hard gates, dùng ma trận trọng số

Ví dụ tổ chức có thể dùng trọng số nội bộ (tổng 100%):

| Tiêu chí | Trọng số giả định | Cách đo |
|---|---:|---|
| Phạm vi phát hiện có giá trị | 25% | Corpus known positive/negative, scope và các loại lỗ hổng trọng yếu. |
| Tính tin cậy/vận hành | 20% | Scan health, p95 runtime, auth stability, retry. |
| Tích hợp CI/CD và reporting | 15% | SARIF/JSON, PR feedback, dashboards, permissions. |
| Độ khó triage và remediation | 15% | Giờ/true positive, FP rate, evidence, dev feedback. |
| TCO ba năm | 15% | License + hạ tầng + labor + support + migration. |
| Support, bảo trì, vendor risk | 10% | Advisory cadence, SLA, đào tạo và exit plan. |

**Chấm 1–5 chỉ sau khi có PoC và normalize trên cùng workload.** Điểm tổng là công cụ trao đổi giữa stakeholder, không phải chứng minh pháp lý hay bảo đảm công cụ tốt nhất.

### 16.1. Công thức

\[
\text{WeightedScore}=\sum_i w_i\cdot s_i
\]

Với trọng số \(w_i\) có tổng bằng \(1\), điểm \(s_i\) từ \(1\) đến \(5\). Nếu một hard gate không đạt, lựa chọn bị loại hoặc cần xử lý điều kiện **trước khi** so sánh WeightedScore.

## 17. Không đo “phát hiện nhiều hơn” như một lợi ích tự thân

Một rule pack tạo 300 alerts, trong đó 250 là false positive, có thể làm tăng cost và khiến developer bỏ qua những vấn đề thật. So sánh nên dùng:

- **True positives được xác minh** theo corpus và review.
- **False positives / hour-to-triage** trên cùng tập test.
- **False negatives đã biết** theo known vulnerable fixtures.
- **Scope coverage**: files/paths/operations/roles thật sự đã test.
- **Duplicate findings** giữa tools; một root cause không nên tính ba lần.
- **Remediation clarity**: trace, request/response, source-sink path và fix suggestion.
- **Pipeline availability**: tỷ lệ jobs hoàn tất và cách xử lý lỗi.
- **Time-to-feedback**: PR 5 phút so với nightly 60 phút có tác động workflow khác.

### 17.1. Ví dụ thống kê công bằng

```text
Corpus 40 known issues + 40 known-safe cases.
Tool A: 32 valid detections, 8 misses, 18 false positives.
Tool B: 28 valid detections, 12 misses, 5 false positives.

Không kết luận chỉ từ 50 vs 33 alerts.
Cần xem issue types, severity, coverage, review time và impact.
```

**Không thể suy precision/recall chính xác** nếu một bộ known-safe/known-vulnerable chỉ bao gồm một số pattern hẹp, hoặc scanner bị thiếu auth. Chỉ báo tỷ lệ **trên corpus đã biết** và ghi các giới hạn mẫu.

## 18. Thiết kế PoC 2–4 tuần có tiêu chí chấp nhận rõ

Mục tiêu PoC không phải “cài được ba công cụ”, mà là quyết định được **phạm vi sử dụng, chi phí, rủi ro và khả năng thay thế**.

### 18.1. Chuẩn bị

- 2–3 representative repositories: Java/Spring, TypeScript, một worker hoặc legacy component.
- 10–20 synthetic test cases cho các loại lỗi trong phạm vi; có positive/negative controls.
- Một môi trường staging riêng với hai account và object fixtures đã biết owner.
- Một cấu hình CI tách PR SAST và trusted staging DAST.
- Số lượng commits/PR và concurrency tương tự workload thực.
- License/ToS/entitlement đã được legal/procurement xác nhận.
- Công thức TCO và phương pháp đo giờ kỹ sư được thống nhất trước.
- Kế hoạch dừng/quay lui khi scanner gây tải, dữ liệu hoặc quyền bị ảnh hưởng.

### 18.2. Phép thử

```mermaid
flowchart TD
    A["Xác định use case + hard gates"] --> B["License/plan review"]
    B --> C["Pin versions + corpus"]
    C --> D["Chạy Semgrep/CodeQL trên cùng source"]
    C --> E["Chạy ZAP trên staging có fixture/auth"]
    D --> F["Chuẩn hóa findings + coverage"]
    E --> F
    F --> G["Đo compute, triage, maintenance"]
    G --> H["TCO + risk + scorecard"]
    H --> I{"Qua hard gates và acceptance?"}
    I -- "Có" --> J["Phê duyệt phạm vi sử dụng"]
    I -- "Không" --> K["Điều chỉnh phạm vi/plan hoặc chọn giải pháp khác"]
```

### 18.3. Không thể dùng một con số cho cả SAST và DAST

SAST hoạt động trên **mã** còn DAST trên **ứng dụng triển khai**; chức năng bổ trợ, không có cùng mẫu số. Đừng so sánh “Semgrep thấy 20 lỗi, ZAP thấy 10 lỗi” để kết luận tool nào tốt hơn. So sánh theo **mục tiêu riêng**, rồi đánh giá chất lượng kết hợp.

## 19. Đầu tư vận hành quan trọng hơn license sticker price

Các hạng mục phổ biến:

| Hạng mục | Thành phần chi phí |
|---|---|
| **License/subscription** | Seats, contributors, repos, scan units, services, modules, support. |
| **Compute CI** | Runner minutes, CPU/RAM, queue waiting, cache rebuild. |
| **Storage/artifacts** | SARIF/JSON, HTML reports, CodeQL databases, traces, retention. |
| **Staging infrastructure** | API servers, DB, test accounts, secrets, sandbox dependencies. |
| **Network/egress** | Proxy, traffic, egress gateway, browser downloads, private connectivity. |
| **Triage** | Review TP/FP, suppress hợp lý, retest, báo cáo owner. |
| **Rule/query maintenance** | Custom rules, version migration, language support, regression corpus. |
| **Security engineering** | Token refresh, ZAP context, authentication smoke, BOLA test fixtures. |
| **Platform engineering** | Runner hardening, IAM, OIDC federation, secrets rotation, audit. |
| **Support** | Vendor SLA, internal on-call, compliance/legal/procurement. |
| **Onboarding** | Training, tài liệu, CI templates, dev education. |
| **Incident/regression** | Mất cover do tool update, false positive spike, downtime và rollback. |
| **Exit/switch cost** | Chuyển rules, history, dashboards, fingerprints, API integrations. |

Một khoản chi có thể **cố định**, **theo số developer/repo**, **theo mức sử dụng** hoặc **theo phát sinh**. Đừng cộng cùng một loại chi hai lần nếu subscription đã bao gồm runner hay hosted compute.

## 20. Công thức TCO dễ kiểm toán

Với một tháng:

\[
TCO_{month}=L+C+S+E+T+M+O+R
\]

Trong đó:

- \(L\): license, SaaS subscription, support có tính phí.
- \(C\): runner compute, cache/build/storage thực hiện phân tích.
- \(S\): staging infra, browser/DB/test fixture services.
- \(E\): egress/network/artifact retention.
- \(T\): triage, false positives, xác minh true positives.
- \(M\): bảo trì rule/query/scan configuration và nâng version.
- \(O\): onboarding/operations/observability/secret management.
- \(R\): dự phòng/chi phí incident hoặc regression được ước tính theo policy.

Với \(N\) tháng và một khoản khởi tạo \(I\):

\[
TCO_N=I+\sum_{m=1}^{N}TCO_m
\]

Cần chọn **đồng tiền, đơn giá lao động loaded cost, thuế, tỷ giá, mức chiết khấu** và đơn vị thời gian nhất quán. Nếu bài chỉ ước tính kỹ thuật, các phần chưa có báo giá được ghi **PENDING** thay vì coi là 0.

## 21. Bài tính minh họa một tháng: không phải báo giá vendor

Giả định **toàn bộ số liệu trong bảng là giả**, dùng USD để luyện tính:

| Khoản mục | Giả định | Chi phí/tháng |
|---|---|---:|
| Semgrep CI compute | 400 lượt × 5 phút × $0.04/phút | $80.00 |
| CodeQL CI compute | 120 lượt × 16 phút × $0.04/phút | $76.80 |
| ZAP isolated runner | 30 lượt × 40 phút × $0.05/phút | $60.00 |
| Tool/plan license minh họa | Giả định tổng thuê bao đã chọn | $350.00 |
| Triage findings | 40 findings × 25 phút × $30/giờ | $500.00 |
| Maintenance của rules/auth/proxy | 16 giờ × $40/giờ | $640.00 |
| Test infra và observability | Giả định chi phí cố định | $150.00 |
| Reports và storage | Giả định chi phí cố định | $45.00 |
| **Tổng giả định** | Không tính khởi tạo/thuế/dự phòng | **$1,901.80** |

### 21.1. Kiểm tra phép tính

```text
Semgrep: 400 * 5 * 0.04 = 80.00
CodeQL: 120 * 16 * 0.04 = 76.80
ZAP:      30 * 40 * 0.05 = 60.00
Triage:   40 * (25/60) * 30 = 500.00
Maint.:   16 * 40 = 640.00
Fixed:    350 + 150 + 45 = 545.00

Monthly total = 80 + 76.8 + 60 + 500 + 640 + 545
              = $1,901.80
Annual run rate (12 months) = $22,821.60
```

**Bài toán này giả định trả runner theo phút và không có miễn phí/quota/cam kết**, trong khi thực tế chính sách từng CI/SaaS có thể bao gồm một số usage hoặc mức giá khác. Cột $350 là **giả định học tập**, hoàn toàn không đại diện giá của Semgrep, GitHub Code Security hay ZAP.

### 21.2. Bảng chi phí tiết lộ điều gì?

Tổng compute chỉ **$216.80/tháng**, trong khi triage và maintenance là **$1,140/tháng**. Một tool giảm false positives và thời gian bảo trì có thể đáng tiền hơn việc tối ưu vài phút runner, nhưng phải **chứng minh bằng PoC**.

## 22. Phân tích ba năm và độ nhạy

Giả sử:

- Chi phí khởi tạo \(I=\$2{,}500\) một lần.
- Chi phí vận hành không đổi là \(\$1{,}901.80\) mỗi tháng.
- Chưa tính thuế, lạm phát, tăng headcount, discount hoặc exit costs.

\[
TCO_{36}=2{,}500+36\times1{,}901.80=\$70{,}964.80
\]

### 22.1. Khi số lượt scan tăng 50%

Nếu mọi chi phí compute tăng 50%, nhưng labor và license giữ nguyên:

- Compute cũ: $216.80.
- Compute mới: $325.20.
- Tăng $108.40/tháng.
- Monthly total mới: **$2,010.20**.

Nếu đồng thời findings cần triage tăng từ 40 lên 60, mỗi finding mất 25 phút và giờ kỹ sư vẫn $30:

- Triage mới: \(60\times25/60\times30=\$750\).
- Triage tăng: **$250/tháng**.
- Tổng mới: **$2,260.20/tháng**.

**Đây chỉ là mô hình tuyến tính**; thực tế cache, p95 runtime, parallelism, tiers, quotas và tỷ lệ false positive có thể khiến chi phí phi tuyến.

### 22.2. Khi một feature trả phí giảm giờ triage

Giả sử thêm một gói có **giá giả định** $300/tháng nhưng giúp giảm 15 giờ triage/maintenance, chi phí giờ loaded $40:

```text
Added subscription = +$300 / month
Saved labor        = -15 * $40 = -$600 / month
Net change         = -$300 / month
```

Tính toán này **chưa đủ để quyết định mua**: cần xác minh 15 giờ được tiết kiệm thật, liệu đội có dùng thời gian đó cho việc khác, có chuyển data lên SaaS và có thêm chi phí onboarding/integration không.

## 23. Chi phí false positives và duplicate findings

### 23.1. Phân rã giờ review

```text
Total triage hours =
  intake / normalization
+ reproduce / read evidence
+ code or HTTP verification
+ developer discussion
+ FP documentation / suppress lifecycle
+ regression / retest
```

Một false positive không chỉ tốn một cú click để dismiss. Nếu nó lặp lại mỗi PR hoặc làm quality gate đỏ, chi phí lan sang thời gian developer chờ, người trực và thay đổi policy.

### 23.2. Không đếm một lỗi ba lần

Nếu Semgrep, CodeQL và ZAP cùng tìm lỗi BOLA do repository lookup thiếu owner binding:

- Giữ **ba mẩu bằng chứng** có ích (source path, data flow, runtime response).
- Nhóm theo **root cause và affected operation**.
- Chi phí fix thường chỉ trả một lần, nhưng triage/correlation có thể phát sinh nhiều nguồn.
- Không coi “3 findings” là ba lỗ hổng độc lập nếu cùng root cause.
- Có thể sử dụng fingerprint cross-tool nhưng phải có review để tránh gộp hai vấn đề khác nhau.

### 23.3. So sánh FP rate đúng mẫu số

Trên một tập đã review:

\[
FP\ Rate=\frac{FP\ findings}{TP\ findings+FP\ findings}
\]

Không đưa `UNREVIEWED` hoặc `NOT_COVERED` vào mẫu số như thể chúng đã được xác minh. Nếu đang đo **false discovery rate** trên một tập đã review, nêu tên/công thức rõ; tránh dùng tỷ lệ này làm khẳng định scanner có chất lượng như nhau trên mọi language/asset.

## 24. DAST có chi phí bổ sung do scope và session

Với ZAP và API tests, nhiều ngân sách nằm ở **trình tự nghiệp vụ**, không chỉ RPS:

- Tạo test users/tenants/orders và dọn fixture.
- Lập authentication context và phát hiện session hết hạn.
- Tách browser cookie jar A/B để test BOLA.
- Mock payment/email/SSO/third-party services có authorization.
- Xử lý token/refresh/redirect qua BFF.
- Gắn request/response với gateway/WAF/service logs.
- Giới hạn active scan, concurrency và kill switch.
- Lưu HAR/trace an toàn, redact tokens/PII.
- Xác minh async jobs/queue/side effects.
- Test lại sau fix và sau scanner/add-on update.

Một tool DAST có thể có nhiều rules nhưng **không tạo được bản đồ auth và workflow đúng**, nên coverage thực tế thấp. Ngược lại, một bộ test API nhỏ có positive/negative assertions chắc chắn có thể tạo giá trị cao.

## 25. SAST có chi phí khác: build, extractor và rule maintenance

| Công việc | Semgrep/CodeQL cần cân nhắc |
|---|---|
| **Source roots** | Có loại nhầm source chính, generated files hoặc vendor code không? |
| **Build** | CodeQL database creation có cần dependency/JDK/Node/compiler chính xác? |
| **Custom rules** | Ai viết, review, kiểm tra FP và bảo trì theo framework versions? |
| **Rule upgrades** | Phát sinh findings mới, changed IDs và suppressions lỗi thời. |
| **Language coverage** | Chỉ parse syntax hay có semantic/taint/cross-file support? |
| **Caching** | Có giúp giảm CI p95 nhưng ảnh hưởng reproducibility? |
| **PR gating** | Có cần fail nhanh với diff scan và full scan theo lịch? |
| **Security policies** | Quản lý exceptions/waivers với TTL và approval thế nào? |
| **License compliance** | Có rules custom/third-party được phép dùng/chia sẻ không? |
| **Source privacy** | Local analysis hay gửi snippets/metadata lên managed platform? |

Tổ chức có thể chạy **Semgrep nhanh trên PR**, **CodeQL sâu trên nightly/main** và **ZAP trên staging** để cân bằng độ phủ và thời gian feedback. Đó là chiến lược ví dụ, không phải kết luận mặc định cho mọi dự án.

## 26. SaaS, self-hosted, managed và air-gapped: so sánh đúng chi phí

| Mô hình | Điểm thuận lợi có thể có | Rủi ro/cost cần cân nhắc |
|---|---|---|
| **CLI self-managed** | Dữ liệu chủ yếu nằm trong hạ tầng tổ chức; kiểm soát runner. | Tự nâng version, hỗ trợ, compute, rule updates và dashboards. |
| **Hosted SaaS platform** | Dashboard, triage/collaboration, managed CI, support tùy plan. | Entitlement, source/metadata transfer, DPA, region, exit path và recurring fees. |
| **Hybrid** | Source scan local, metadata/report lên portal hoặc managed job. | Data flow cần phân loại; một số snippets/secrets có thể trong report. |
| **Dedicated managed** | Kiểm soát môi trường tốt hơn theo hợp đồng. | Provisioning, vận hành/phí cam kết và khả năng tích hợp. |
| **Air-gapped/on-prem** | Phù hợp hạ tầng tách mạng khi vendor hỗ trợ. | Offline update bundles, license activation, package provenance, support và patch cadence. |

**Không suy ra “local CLI” nghĩa là không có bất kỳ network call nào.** Rule fetch, telemetry, update checker, license validation hoặc uploading findings có thể cần mạng tùy cấu hình. Trong PoC, kiểm tra **outbound traffic**, settings và thông tin thực sự được gửi.

### 26.1. Data governance checklist

- Source có chứa PII/secrets hay intellectual property nhạy cảm?
- Vendor có lưu snippets, prompts, embeddings, training/AI data hay usage telemetry không?
- DPA, data residency, retention, deletion và subprocessor list có chấp nhận không?
- Người xem dashboard có RBAC/SSO/audit phù hợp?
- Có mã hóa transit/at-rest, tenant isolation và incident notification không?
- Export/delete dữ liệu khi kết thúc hợp đồng có khả thi?
- Report tải về có redacted tokens, cookies và response body?
- Nếu rules/queries được gửi lên dịch vụ, điều khoản sử dụng lại của vendor là gì?

## 27. SLA, hỗ trợ và chi phí sự cố

Một công cụ có khả năng phát hiện tốt nhưng khi scanner hỏng trước release không có ai hỗ trợ có thể gây chi phí lớn. Khi đánh giá support:

1. Thời gian phản hồi và thời gian xử lý cam kết là gì? Phân biệt `response SLA` và `resolution target`.
2. Có hỗ trợ scanner core, rules, add-ons và integration riêng không?
3. Có bản vá security và quy trình disclosure rõ?
4. Có support cho platform OS, language versions và self-hosted use case?
5. Có người phụ trách nâng cấp từ release cũ, breaking changes hoặc corrupted DB?
6. Community issue tracker có thể thay paid SLA cho loại dịch vụ này không?
7. Công ty có đội nội bộ đủ sức sửa rule, build scanner hoặc auth context?
8. Mức downtime/failed pipeline chấp nhận được là bao nhiêu?
9. Có kế hoạch dự phòng khi vendor SaaS không truy cập được?
10. Khi tool hết hỗ trợ/giấy phép thay đổi, exit plan và lịch thay thế ra sao?

Không coi “open source có nhiều sao” là bằng chứng support SLA. Ngược lại, hợp đồng support trả phí cũng cần **thử quy trình escalation** trong PoC.

## 28. Vận hành license compliance như một gate riêng

Một bộ kiểm tra license/compliance có thể làm rõ:

```mermaid
flowchart TD
    A["Tool inventory / versions / components"] --> B["Collect LICENSE + terms + addon licenses"]
    B --> C["Map use case: internal/private/SaaS/redistribution"]
    C --> D{"Legal and procurement approved?"}
    D -- "Không" --> E["HOLD use-case, negotiate or replace component"]
    D -- "Có" --> F["Entitlement and quotas verified"]
    F --> G["Feature/OS/CI PoC"]
    G --> H{"Operational acceptance passed?"}
    H -- "Không" --> I["Fix integration / select alternate"]
    H -- "Có" --> J["Approve scoped rollout + TCO budget"]
```

### 28.1. Những trigger thẩm định lại

- Nâng major version của tool hoặc đổi nguồn container image.
- Chuyển từ nội bộ sang quét source của khách hàng/scan-as-a-service.
- Phân phối lại scanner binary/rules trong sản phẩm khác.
- Chuyển CE sang hosted Free/Teams/Enterprise hoặc ngược lại.
- Thay đổi giới hạn seat/contributor/repository/scan credits.
- Vendor cập nhật Rules License/CLI terms/DPA.
- Tích hợp AI assistant hay gửi source/metadata ra SaaS.
- Thêm add-on community hoặc query pack bên thứ ba.
- Đổi vị trí lưu dữ liệu hoặc thiết lập air-gapped.
- Các bản update khiến CI cost/triage workload biến động.

## 29. Quy trình phê duyệt lựa chọn theo trách nhiệm

| Vai trò | Phần cần ký xác nhận |
|---|---|
| **AppSec lead** | Threat model, detection coverage, triage model và quality gates. |
| **Platform/DevOps** | Runner cost, image pinning, IAM, secrets, CI reliability. |
| **Tech lead** | Language/framework compatibility, developer workflow, test corpus. |
| **Legal/procurement** | License engine/rules/CLI, phân phối, ToS, entitlement và hợp đồng. |
| **Privacy/compliance** | Data residency, source/PII transfer, retention và DPA. |
| **Finance** | Budget TCO/forecast, unit economics và giới hạn gia hạn. |
| **Service owner** | Sửa findings, regression, vận hành sau rollout. |

Một đề xuất “tool tốt nhất” không được xem là hoàn tất khi **không có owner cho việc cập nhật rule hoặc không có ngân sách triage**.

### 29.1. Decision record mẫu

```yaml
# Mẫu decision record nội bộ, không phải văn bản mua hàng.
decision:
  id: DEVSECOPS-TOOL-006
  date_utc: "2026-12-07"
  service: DEVSECOPS_SAST_DAST
  use_cases:
    - "PR SAST source scanning"
    - "nightly dataflow analysis"
    - "authenticated staging DAST"
  legal:
    semgrep_ce_engine: "reviewed LGPL-2.1"
    semgrep_vendor_rules: "review terms for intended use"
    codeql_cli: "confirm entitlement for private repos"
    zap_core: "reviewed Apache-2.0"
    zap_addons: "review installed add-ons separately"
  feature_matrix: "<approved evidence link>"
  poc: "<job IDs and fixture corpus>"
  tco:
    currency: USD
    period: 36_months
    scenario: illustrative
    budget_owner: platform-finance
  constraints:
    - "No production active scanning"
    - "No raw token in reports"
    - "No tool version auto-upgrade without regression"
  review_trigger:
    - "license or plan changes"
    - "new languages or business use"
    - "monthly cost exceeds approved band"
```

Phân biệt rõ một trường `reviewed` trong YAML với **quyết định đã phê duyệt bởi người có thẩm quyền**. Nếu chưa có legal signoff, đánh dấu PENDING và không tự giải thích luật thay họ.

## 30. Ba mô hình triển khai tham khảo

### 30.1. Nhóm nhỏ, ít repository, cần phản hồi nhanh

Một lựa chọn có thể:

- Semgrep Community Edition với custom/community rules đã thẩm định license.
- CI source scan trên PR, không có credential ứng dụng.
- ZAP passive và API test có fixture trên một staging nhỏ.
- CodeQL chỉ khi điều kiện license/use case được làm rõ.
- Báo cáo cơ bản SARIF/JSON, triage thủ công có owner.
- Budget chủ yếu vào người phụ trách rules, auth scripts và fix regression.

**Rủi ro:** thiếu cross-file coverage hoặc reporting workflow mạnh nếu chỉ chọn CE; khắc phục bằng test scope minh bạch và review nhu cầu platform/plan.

### 30.2. Nhiều repository và đa ngôn ngữ, cần governance

Có thể cân nhắc:

- Managed AppSec platform nếu plan/terms và dữ liệu phù hợp.
- CodeQL cho deep analysis với entitlement chính thức.
- ZAP với add-on inventory, automated auth smoke và API coverage matrix.
- Centralized triage, deduplication, exceptions có TTL và ownership.
- Dùng full scan theo lịch, PR incremental checks và risk-based release gates.
- Đánh giá chi phí theo contributors/repos/API operations và thời gian triage.

**Rủi ro:** billing tăng theo quy mô và vận hành tích hợp phức tạp; cần đo unit economics, data egress và quy tắc tăng quota.

### 30.3. Hệ thống air-gapped hoặc dữ liệu cực nhạy

Có thể ưu tiên:

- Scanner CLI/engine được phép chạy offline theo giấy phép.
- Rules/query packs được mirror theo quy trình provenance/license.
- ZAP trong isolated staging và không active scan ra ngoài.
- Runner/registry nội bộ, artifacts retention ngắn, no raw PII.
- Quy trình offline update/pin/rollback và security advisory tracking.
- Support và xác thực entitlement offline nếu vendor có cơ chế phù hợp.

**Rủi ro:** không phải mọi plan/tính năng hỗ trợ air-gapped; cần xác nhận hợp đồng trước khi ký kiến trúc.

## 31. Bài thực hành A: phân loại giấy phép

### 31.1. Dữ kiện

Một công ty muốn:

- Chạy Semgrep CE local trên source Java nội bộ.
- Copy hàng trăm rules từ repository chính thức sang image scanner bán cho khách.
- Dùng CodeQL query repo MIT và CodeQL CLI để quét private repositories của khách.
- Phân phối ZAP core với vài add-ons và wrapper script.
- Gửi các findings có snippets/source metadata lên hosted dashboard.

### 31.2. Câu hỏi

1. Trường hợp nào cần đọc license Semgrep CE engine?
2. Trường hợp nào phải đọc **Semgrep Rules License** riêng?
3. Vì sao MIT License của CodeQL query repo không đủ để quyết định dùng CLI quét source đóng?
4. ZAP core Apache-2.0 có đồng nghĩa tất cả add-on/dependencies cùng license?
5. Hosted dashboard cần xét thêm hợp đồng và data governance nào?
6. Những hoạt động nào được coi là **phân phối** so với **sử dụng nội bộ**?
7. Nếu pháp chế chưa chốt use case bán dịch vụ, trạng thái procurement nên là gì?

### 31.3. Đáp án định hướng

| Tình huống | Quyết định đúng ở bước đầu |
|---|---|
| CE engine dùng nội bộ | Thẩm định LGPL-2.1 và obligations phù hợp. |
| Rules vendor đưa vào image bán khách | Đọc Semgrep Rules License; **không suy từ LGPL**; legal review. |
| CodeQL query MIT + CLI quét private client code | Thẩm định CLI terms/commercial licensing và hợp đồng, không suy từ query MIT. |
| ZAP core + add-ons | Thẩm định Apache-2.0 của core và licenses/NOTICES của add-ons, deps. |
| Hosted dashboard | ToS, DPA, quyền sử dụng source/snippets, data residency, retention. |
| Chưa đủ bằng chứng | `LICENSE_REVIEW_PENDING` và **không triển khai use case chưa được duyệt**. |

## 32. Bài thực hành B: ma trận phiên bản và chức năng

### 32.1. Bối cảnh

Một đội nói:

> “CodeQL đã có trong CI, nên mọi file Kotlin đều được phân tích sâu. Semgrep có tên Pro rules trên website nên bản CE local cũng chạy được. ZAP đã import OpenAPI nên toàn bộ API được kiểm thử đăng nhập.”

Hãy tìm **ít nhất sáu giả định sai hoặc chưa chứng minh**.

### 32.2. Gợi ý phân tích

1. CodeQL CLI có thể cài nhưng **database extract** có lỗi; kiểm tra warnings và source count.
2. Ngôn ngữ tồn tại trong support list chưa chứng minh **mọi framework/generated files** được phân tích.
3. Query pack và CLI bundle phải **compatible**, query suite phải thực sự chạy.
4. CE engine, hosted Free Edition và Pro plan không phải cùng entitlement.
5. ZAP OpenAPI import chỉ mang lại **danh sách operation/parameters** theo hợp đồng; chưa chứng minh backend reached.
6. ZAP authentication có thể sai, hết hạn hoặc dùng role không phù hợp.
7. Active scanner rules/add-on có thể thiếu hoặc khác version với hướng dẫn.
8. Run success không chứng minh không có `SKIPPED/ERROR/NOT_COVERED`.
9. Không có account B/fixture owner thì không thể kết luận BOLA coverage.
10. Các tính năng mới có thể phụ thuộc OS/container/browser driver/CI permissions.

**Yêu cầu nộp:** bảng `feature_id → version/plan/dependency → test_case → evidence → verdict` thay cho câu khẳng định chung.

## 33. Bài thực hành C: tính chi phí và quyết định lựa chọn

### 33.1. Dữ kiện

Sử dụng mô hình ở mục 21, giả sử:

- 400 lượt Semgrep × 5 phút × $0.04/phút.
- 120 lượt CodeQL × 16 phút × $0.04/phút.
- 30 lượt ZAP × 40 phút × $0.05/phút.
- License giả định $350/tháng.
- 40 findings × 25 phút × $30/giờ.
- 16 giờ maintenance × $40/giờ.
- Hạ tầng $150 và lưu trữ $45/tháng.
- Chi phí khởi tạo $2,500.

**Câu hỏi:**

1. Monthly TCO theo dữ kiện là bao nhiêu?
2. Annual run rate và tổng ba năm giả định chi phí không đổi?
3. Nếu compute và số findings tăng 50%, monthly total mới là bao nhiêu?
4. Nếu một plan tăng $300/tháng nhưng giảm 15 giờ lao động $40/giờ, chênh lệch ròng thế nào?
5. Vì sao không thể dùng kết quả số học này như báo giá?
6. Nếu CodeQL chỉ được phép sử dụng trong plan tổ chức chưa mua, có thể dùng tổng điểm để “cho phép thử production” không?
7. Một ZAP run 40 phút nhưng 100% API trả 401 nên được tính giá trị bảo mật thế nào?
8. Tổ chức nên ưu tiên đầu tư vào hạng mục nào nếu triage cost lớn hơn runner cost gấp nhiều lần?

### 33.2. Đáp án tính toán

```text
Compute/month = 80 + 76.8 + 60 = $216.80
Triage/month  = 40 * 25/60 * 30 = $500.00
Maint./month  = 16 * 40 = $640.00
Other/month   = 350 + 150 + 45 = $545.00
Monthly TCO   = $1,901.80
Annual run rate = $22,821.60
36-month TCO  = $2,500 + 36 * $1,901.80
              = $70,964.80

Compute +50%       = +$108.40/month
Triage 40 -> 60    = +$250.00/month
Adjusted monthly   = $2,260.20

Example paid plan  = +$300 - 15 * $40
                   = -$300/month net if labor savings are real
```

**Kết luận đúng:** TCO hỗ trợ quyết định sau khi license, quyền dữ liệu, coverage và safety đạt hard gates; không dùng một khoản tiết kiệm giả định để vượt điều khoản sử dụng hoặc chấp nhận scan không có giá trị.

## 34. Checklist trước khi chọn hoặc gia hạn công cụ

| Nhóm | Câu hỏi kiểm tra |
|---|---|
| **Use case** | Nội bộ, closed-source, phân phối hay scan-as-a-service? |
| **Engine license** | LICENSE chính thức và version đã lưu? |
| **Rules/query license** | Có terms riêng, giới hạn redistributions/service không? |
| **CLI/product terms** | Có license/ToS khác source repository không? |
| **Plan entitlement** | Org được bật đúng SKU, caps và features cần chưa? |
| **Data governance** | Source/snippets/PII/metadata có gửi vendor; DPA/region/retention rõ chưa? |
| **Core versions** | CLI/core/image digest và ngày pin được ghi? |
| **Rules/add-ons** | Exact IDs, version, status, dependencies và licenses? |
| **Language/build** | Actual extractor/parser coverage đã test trên repo phù hợp? |
| **Feature matrix** | Pro/CE, open source/hosted, release/alpha được phân biệt? |
| **CI permissions** | Job read-only khi đủ, uploader chỉ có quyền cần, secrets scoped? |
| **Runtime safety** | ZAP scope, auth state, throttling, cleanup và no-production active scan? |
| **Evidence** | Positive/negative corpus, scan logs và skipped/failed paths? |
| **False positives** | Review time, triage owner và deduplication đã đo? |
| **TCO** | License, compute, triage, maintenance, infra, support và exit cost? |
| **Sensitivity** | Cost theo contributors/repos/scans/features tăng sẽ ra sao? |
| **Support/SLA** | Khả năng hỗ trợ incidents, upgrade và OS/language cụ thể? |
| **Vendor risk** | Phụ thuộc registry/API/hosted service và exit strategy? |
| **Approvals** | Legal/procurement, AppSec, platform, privacy, finance ký đúng scope? |
| **Review triggers** | License/plan/version/use case/source transfer thay đổi thì tái thẩm định? |

## 35. Các nguồn chính thức nên theo dõi

Nguồn và phạm vi cần đối chiếu khi áp dụng vào dự án thật:

| Nguồn | Dùng để xác minh |
|---|---|
| [Semgrep Community Edition](https://semgrep.dev/products/community-edition/) | CE engine và license được công bố. |
| [Semgrep repository](https://github.com/semgrep/semgrep) | LICENSE, release, source, version. |
| [Semgrep Rules License](https://semgrep.dev/legal/rules-license/) | Điều kiện sử dụng Semgrep-maintained rules. |
| [Semgrep rules repository](https://github.com/semgrep/semgrep-rules) | Rule provenance và license. |
| [Semgrep Pricing/Plans](https://semgrep.dev/pricing/) | Editions, feature matrix, quotas và giá đang công bố. |
| [GitHub CodeQL query repo](https://github.com/github/codeql) | MIT license của queries/libraries và lưu ý CLI license riêng. |
| [GitHub Docs: CodeQL CLI](https://docs.github.com/en/code-security/concepts/code-scanning/codeql/codeql-cli) | CLI terms, use eligibility và capabilities. |
| [GitHub Docs: Set up CodeQL CLI](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/set-up-codeql-cli) | Bundle, language/query packs, OS constraints. |
| [ZAP core repository](https://github.com/zaproxy/zaproxy) | Core license, releases, project code. |
| [ZAP Legal Notice](https://github.com/zaproxy/zaproxy/blob/main/LEGALNOTICE.md) | Apache-2.0 và third-party legal notices. |
| [ZAP Marketplace](https://www.zaproxy.org/addons/) | Add-on IDs, versions, statuses, authors, ngày cập nhật. |

**Không coi danh sách này là hợp đồng.** Trước mỗi quyết định mua, phân phối hoặc quét source khách hàng, phải kiểm tra nguồn điều khoản có hiệu lực và hợp đồng của tổ chức tại thời điểm đó.

## 36. Tổng kết

**Lựa chọn Semgrep, CodeQL và ZAP cần ba phép thẩm định riêng:** (1) **được phép dùng** theo chính xác license của engine, CLI, rules và add-ons cho use case của tổ chức; (2) **thực sự có tính năng** ở đúng version, plan, query pack, add-on, OS và môi trường CI; (3) **vận hành có hiệu quả** với tổng chi phí gồm license, runner, test environment, triage, maintenance, support và exit costs.

Ví dụ quan trọng: **Semgrep CE engine LGPL-2.1** không tự cấp quyền phân phối Semgrep-maintained rules; **CodeQL query repository MIT** không đồng nghĩa CodeQL CLI/engine cũng MIT; **ZAP core Apache-2.0** không bảo đảm add-on nào cũng cùng trạng thái/giấy phép. Bảng tính năng vendor chỉ là giả thuyết cần xác minh trên bản tool, account và target thật. Nghiên cứu giấy phép phải được legal/procurement review khi xuất hiện điều kiện thương mại hoặc phân phối.

Trong module **DEVSECOPS_SAST_DAST**, **SAST** cung cấp bằng chứng từ source và data flow, còn **DAST** quan sát HTTP/runtime/authorization. Một bộ công cụ tốt là bộ công cụ **được cấp phép đúng, quét đủ phạm vi, bảo vệ bí mật, cho kết quả kiểm chứng được và có ngân sách duy trì lâu dài**. Quyết định cuối cùng nên dựa trên hard gates, PoC có positive/negative controls, ma trận feature theo version, TCO có giả định rõ và quy trình tái đánh giá khi giấy phép, tính năng hoặc chi phí thay đổi.
