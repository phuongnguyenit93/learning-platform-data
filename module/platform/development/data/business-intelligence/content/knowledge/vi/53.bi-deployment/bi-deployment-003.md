# Quản lý mã nguồn, cấu hình và phiên bản mô hình dữ liệu

> **Chương:** Triển khai  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một thay đổi nhỏ trong mô hình BI có thể ảnh hưởng đến hàng chục dashboard: đổi tên cột làm hỏng measure, sửa định nghĩa doanh thu khiến báo cáo lịch sử không còn so sánh được, hoặc đổi connection khiến môi trường production truy cập nhầm dữ liệu thử nghiệm. Nếu chỉ lưu file mới với tên FINAL hoặc FINAL_V2, nhóm khó biết thay đổi nào đã được duyệt, đang chạy ở môi trường nào và có thể quay lại phiên bản nào.

Quản lý mã nguồn và phiên bản giúp lưu lịch sử thay đổi có thể kiểm tra, review trước khi triển khai, tái tạo môi trường và rollback khi có sự cố. Bài này hướng dẫn quản lý SQL/ELT, semantic model, dashboard và cấu hình môi trường bằng Git cùng quy trình CI/CD; đồng thời phân biệt cách triển khai trên Power BI, Tableau và Looker.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định thành phần BI nào cần quản lý phiên bản.
2. Phân biệt source code, cấu hình môi trường, secret và dữ liệu runtime.
3. Tổ chức repository cho SQL, pipeline, semantic model, dashboard và tài liệu.
4. Dùng branch, commit, pull request và code review để kiểm soát thay đổi.
5. Đặt quy tắc version cho mô hình dữ liệu và KPI.
6. Quản lý cấu hình riêng cho development, test và production.
7. Tránh đưa password, token, extract nhạy cảm hoặc dữ liệu production vào Git.
8. Thiết kế CI/CD để kiểm tra và triển khai artifact nhất quán.
9. Xử lý thay đổi schema có khả năng phá vỡ báo cáo.
10. Ghi nhận release, xác minh production và rollback an toàn.

## 2. Vì sao BI cần quản lý mã nguồn?

Một sản phẩm BI thường gồm nhiều thành phần có quan hệ phụ thuộc:

- SQL view, stored procedure và dbt models.
- Quy tắc làm sạch, mapping và transformation.
- Semantic model, relationship, measure DAX hoặc LookML.
- Tableau workbook, data source và calculated field.
- Power BI report, semantic model và parameters.
- Dashboard, filter, KPI definition và metadata.
- Cấu hình connection, refresh, gateway và deployment.
- Test case, data contract, tài liệu và release notes.

Nếu chỉ version hóa dashboard, nhóm có thể không biết SQL hoặc semantic model nào tạo ra số liệu. Nếu chỉ version hóa SQL, nhóm có thể không biết measure DAX hoặc LookML ở lớp báo cáo đã thay đổi ra sao.

Mục tiêu là truy vết được một bản báo cáo về đúng phiên bản:

~~~text
Report
  -> Semantic model
  -> Transformation
  -> Source schema
  -> Configuration
  -> Release
~~~

Mỗi lần phát hành cần trả lời được:

1. Artifact nào thay đổi?
2. Ai thay đổi và ai review?
3. Thay đổi ảnh hưởng KPI, schema hoặc quyền nào?
4. Đã chạy test gì và kết quả ra sao?
5. Commit/build nào đang chạy ở production?
6. Nếu lỗi, có thể khôi phục artifact nào?

## 3. Phân loại những gì cần quản lý phiên bản

| Thành phần | Nên quản lý trong Git? | Ghi chú |
|---|---|---|
| SQL, dbt model, macro | Có | Mã nguồn biến đổi dữ liệu |
| LookML | Có | Thường được Looker tích hợp Git trực tiếp |
| Power BI PBIP/PBIR/TMDL | Có | Dạng project và metadata dạng văn bản |
| Tableau TWB | Có thể | Workbook dạng XML/text; cần kiểm tra diff |
| Tableau TWBX | Có chọn lọc | Gói zip có thể chứa extract và dữ liệu |
| YAML/JSON cấu hình không bí mật | Có | Mô tả môi trường hoặc pipeline |
| Test, data contract, glossary | Có | Giúp review tác động và tái lập |
| Secret, password, token | Không | Dùng secret manager hoặc credential store |
| Extract chứa dữ liệu nhạy cảm | Không mặc định | Lưu ở kho dữ liệu được kiểm soát |
| Cache/runtime/local settings | Thường không | Theo dõi theo hướng dẫn từng công cụ |
| Log production lớn | Không | Lưu trong hệ thống log/audit |
| Release manifest | Có | Gắn artifact với commit, version và môi trường |

Không phải mọi file xuất ra từ công cụ BI đều phù hợp để Git diff hoặc merge. Với file nhị phân hoặc gói chứa dữ liệu, dùng Git để lưu mã nguồn/metadata có thể so sánh; lưu artifact phát hành trong kho artifact hoặc nền tảng BI có version history.

## 4. Thiết kế cấu trúc repository

Một cấu trúc tham khảo:

~~~text
bi-platform/
├── README.md
├── docs/
│   ├── architecture.md
│   ├── metric-definitions.md
│   └── release-process.md
├── warehouse/
│   ├── models/
│   ├── macros/
│   ├── seeds/
│   └── tests/
├── semantic/
│   ├── powerbi/
│   │   └── Sales.SemanticModel/
│   ├── looker/
│   │   └── sales_model/
│   └── tableau/
│       └── data-sources/
├── reports/
│   ├── powerbi/
│   └── tableau/
├── config/
│   ├── dev/
│   ├── test/
│   └── prod/
├── scripts/
├── tests/
│   ├── data-quality/
│   ├── semantic/
│   └── security/
└── releases/
~~~

Đây là cách chia thư mục logic, không phải cấu trúc bắt buộc của mọi nền tảng. Nếu công cụ đã sinh một project layout chuẩn như PBIP hoặc LookML project, giữ cấu trúc đó và đặt nó trong repository; tránh di chuyển hoặc đổi tên file bắt buộc nếu chưa kiểm tra tác động.

### 4.1. Quy tắc đặt tên

- Tên thư mục mô tả domain hoặc sản phẩm dữ liệu: **sales**, **finance**, **inventory**.
- Tên model mô tả grain và nội dung: **fct_orders**, **dim_customer**, **agg_sales_monthly**.
- Tên branch có mã ticket và mục đích: **feature/BI-142-sales-channel**.
- Tên release có version rõ ràng: **sales-model-v2.3.0**.
- Không dùng tên mơ hồ như **new**, **latest**, **final-final**.

### 4.2. Tách cấu hình theo môi trường

Không nhân bản toàn bộ source code thành ba thư mục dev/test/prod. Giữ một bộ logic và đưa khác biệt môi trường vào parameters/configuration:

| Thuộc tính | Development | Test | Production |
|---|---|---|---|
| Database/schema | dev_analytics | qa_analytics | analytics |
| Dataset | Synthetic hoặc masked | Masked/test fixture | Production |
| Credential | Developer identity | Test service account | Managed identity/service account |
| Refresh | Theo nhu cầu | Theo lịch test | Theo SLA |
| Logging | Debug | Test evidence | Monitoring/audit |
| Deployment | Developer branch | Release candidate | Approved release |

Các tên trên là ví dụ. Giá trị thực tế phải do quản trị nền tảng và data owner phê duyệt.

## 5. Quy trình Git cơ bản

Git lưu lịch sử thay đổi của source; remote repository như GitHub, GitLab hoặc Azure Repos giúp nhóm cộng tác và review.

Quy trình phổ biến:

~~~text
main
  |
  +---- feature/BI-142-sales-channel
  |          |
  |          +-- edit SQL / model / report metadata
  |          +-- run local checks
  |          +-- commit
  |          +-- pull request
  |                 |
  |                 +-- review + CI
  |                 +-- merge
  |
  +---- release/v2.3.0
              |
              +-- deploy to test
              +-- UAT + approval
              +-- deploy exact artifact to production
~~~

### 5.1. Tạo branch cho một thay đổi

~~~bash
git switch main
git pull --ff-only
git switch -c feature/BI-142-sales-channel
~~~

Branch nên có phạm vi nhỏ và giải quyết một mục tiêu. Tránh gom việc đổi KPI, thay connection và thiết kế lại dashboard vào cùng một pull request nếu có thể tách thành các thay đổi độc lập.

Với nhánh chính và nhánh release, bật branch protection theo chính sách tổ chức: cấm force-push, yêu cầu PR, số lượng reviewer tối thiểu và CI status checks phải đạt trước khi merge. Giới hạn quyền bypass cho một nhóm nhỏ và ghi nhận mọi ngoại lệ.

### 5.2. Commit có ý nghĩa

~~~bash
git status
git diff --check
git diff
git add warehouse/models/fct_sales.sql docs/metric-definitions.md
git commit -m "feat(sales): add sales channel dimension"
~~~

Commit message cần nói rõ hành động và phạm vi. Ví dụ:

- **feat(sales): add paid revenue by channel**
- **fix(finance): exclude cancelled invoices from net revenue**
- **refactor(model): split customer attributes into dim_customer**
- **test(sales): add duplicate order key check**
- **docs(bi): clarify average order value definition**

Không đưa file chưa hiểu rõ vào commit. Kiểm tra **git status** và **git diff** trước khi stage để tránh thêm nhầm export, local cache hoặc secret.

## 6. Pull request và code review

Pull request (PR) là cổng review trước khi thay đổi được merge vào nhánh tích hợp hoặc release.

Một PR BI nên có:

| Nội dung | Câu hỏi review |
|---|---|
| Mục tiêu | Thay đổi giải quyết vấn đề gì? |
| Data impact | Bảng, cột, grain hoặc relationship nào đổi? |
| KPI impact | Công thức, filter hoặc định nghĩa chỉ số có đổi không? |
| Report impact | Dashboard, workbook hoặc export nào bị ảnh hưởng? |
| Security impact | RLS, user attribute, access filter hoặc export có đổi? |
| Configuration | Connection/parameter nào cần map theo môi trường? |
| Tests | Đã chạy unit, data quality, semantic và regression test nào? |
| Rollback | Có thể quay về artifact nào và dữ liệu có tương thích không? |

Reviewer cần kiểm tra cả kết quả số liệu và cách triển khai. SQL chạy thành công không đủ để kết luận measure DAX hoặc LookML vẫn đúng.

### 6.1. Checklist review

- Có thay đổi không cần thiết hoặc file nhị phân lớn không?
- Có hard-code tên database, workspace hoặc URL production không?
- Có secret, token hoặc dữ liệu cá nhân trong diff không?
- Có đổi tên/xóa cột được downstream sử dụng không?
- Có cập nhật test và tài liệu KPI không?
- Có thay đổi quyền hoặc filter mà chưa có security review không?
- Có cách deploy và rollback rõ ràng không?

## 7. Phiên bản mô hình dữ liệu và KPI

Git commit version hóa từng thay đổi kỹ thuật. Version của mô hình dữ liệu giúp người dùng hiểu mức độ tương thích của sản phẩm dữ liệu.

Có thể dùng quy ước semantic versioning:

**MAJOR.MINOR.PATCH**

| Phần version | Khi tăng | Ví dụ |
|---|---|---|
| MAJOR | Thay đổi không tương thích: đổi grain, xóa/đổi tên cột, đổi nghĩa KPI | 2.4.1 → 3.0.0 |
| MINOR | Thêm tính năng tương thích ngược: thêm dimension hoặc measure mới | 2.4.1 → 2.5.0 |
| PATCH | Sửa lỗi không làm đổi hợp đồng dữ liệu đã công bố | 2.4.1 → 2.4.2 |

Đây là quy ước quản trị gợi ý. Tổ chức cần xác định rõ một thay đổi nào được xem là breaking change, đặc biệt với KPI có ảnh hưởng đến báo cáo tài chính hoặc điều hành.

### 7.1. Hợp đồng dữ liệu (data contract)

Mỗi bảng hoặc semantic model quan trọng nên mô tả:

- Tên và mục đích.
- Grain.
- Primary key và quan hệ.
- Tên cột, kiểu dữ liệu và nullability.
- Định nghĩa KPI, đơn vị và timezone.
- Quy tắc cập nhật và độ mới.
- Owner và downstream consumers.
- Chính sách bảo mật và phân loại dữ liệu.
- Version hiện tại và quy tắc tương thích.

Ví dụ: **fct_sales** có grain một dòng cho một order line. Nếu đổi sang một dòng cho một đơn hàng, đó là thay đổi grain và có thể làm sai mọi measure đang cộng **line_amount**. Cần tăng major version hoặc cung cấp model mới song song để người dùng chuyển đổi.

## 8. Quản lý thay đổi schema an toàn

Thay đổi schema có thể làm hỏng pipeline hoặc dashboard downstream. Với thay đổi không tương thích, dùng chiến lược mở rộng rồi thu hẹp (expand-and-contract):

1. **Expand:** thêm cột/bảng mới mà chưa xóa cấu trúc cũ.
2. **Backfill:** nạp dữ liệu lịch sử cho trường mới.
3. **Dual support:** duy trì cả trường cũ và mới trong giai đoạn chuyển đổi.
4. **Migrate consumers:** cập nhật semantic model, dashboard và export để dùng trường mới.
5. **Validate:** đối chiếu số liệu và kiểm tra tất cả consumer.
6. **Deprecate:** thông báo ngày ngừng trường cũ.
7. **Contract:** chỉ xóa trường cũ sau khi xác nhận không còn dependency.

Ví dụ đổi **sales_amount** thành **paid_revenue**:

~~~sql
-- Giai đoạn mở rộng: giữ cột cũ và thêm cột mới
ALTER TABLE mart.fct_sales
ADD COLUMN paid_revenue DECIMAL(18, 2);

-- Backfill theo định nghĩa KPI đã duyệt
UPDATE mart.fct_sales
SET paid_revenue = CASE
  WHEN payment_status = 'paid' THEN sales_amount
  ELSE 0
END;
~~~

SQL trên chỉ minh họa cú pháp phổ biến; cách thêm cột, backfill và transaction phụ thuộc database. Trước khi chạy ở production, cần xác nhận grain, partition, dung lượng, khóa và khả năng chạy lại an toàn.

Không xóa hoặc đổi tên cột ngay trong một release nếu dashboard, extract hoặc API còn phụ thuộc. Nếu cần sửa khẩn cấp, lập danh sách consumer, đánh giá phạm vi và có kế hoạch phục hồi dữ liệu.

## 9. Cấu hình môi trường và secret management

Source code cần giống nhau giữa các môi trường; cấu hình quyết định code kết nối đến đâu và chạy với danh tính nào.

### 9.1. Những giá trị thường thay đổi theo môi trường

- Database host, database, schema và warehouse.
- Workspace, project, site hoặc folder.
- API endpoint và service URL.
- Storage location và file path.
- Refresh schedule và timeout.
- Gateway/connection reference.
- Feature flags hoặc tham số bật/tắt.
- Identity/service principal hoặc managed identity.

Đưa giá trị không nhạy cảm vào config file hoặc deployment parameters. Secret phải lấy từ secret manager, variable group bảo mật hoặc credential store của nền tảng.

### 9.2. Ví dụ dbt dùng environment variables

Trong **profiles.yml**, có thể tham chiếu biến môi trường thay vì ghi password trực tiếp:

~~~yaml
sales_warehouse:
  target: dev
  outputs:
    dev:
      type: snowflake
      account: "{{ env_var('DBT_ACCOUNT') }}"
      user: "{{ env_var('DBT_USER') }}"
      password: "{{ env_var('DBT_PASSWORD') }}"
      role: ANALYST_DEV
      database: ANALYTICS_DEV
      warehouse: BI_DEV_WH
      schema: "{{ env_var('DBT_SCHEMA', 'dbt_dev') }}"
      threads: 4
~~~

Đây là ví dụ cấu hình; adapter và các trường bắt buộc khác nhau theo data platform. File **profiles.yml** thường được quản lý ở vị trí người dùng hoặc được cấp qua CI secret, không commit password vào repository.

### 9.3. Git ignore

Một **.gitignore** minh họa:

~~~gitignore
# Local secrets and environment files
.env
.env.*
!.env.example
profiles.yml
secrets/

# Local caches and temporary exports
*.log
*.tmp
exports/
local-cache/

# Power BI per-user/local state and data cache
**/.pbi/localSettings.json
**/.pbi/cache.abf
~~~

Điều chỉnh theo cấu trúc repository và tài liệu công cụ. Không ignore toàn bộ thư mục chứa project definition; chỉ loại các file local, cache hoặc secret được xác định rõ. Power BI có các file như **localSettings.json** và **cache.abf** mang trạng thái cục bộ/cache, thường không nên đưa vào source control.

Nếu secret từng được commit, xóa file khỏi commit mới là chưa đủ. Phải thu hồi/rotate secret ngay, xử lý lịch sử Git theo quy trình bảo mật và điều tra nơi secret có thể đã bị sao chép.

## 10. Kiểm soát cấu hình và kết nối theo môi trường

Một release candidate phải có cùng logic giữa test và production; chỉ các binding được phê duyệt mới khác nhau.

| Thành phần | Test | Production |
|---|---|---|
| Connection | wh_test | wh_prod |
| Schema | qa_sales | mart_sales |
| Credentials | Test identity | Managed identity/service account |
| Parameters | Sample date range | Business date range |
| Refresh | On demand | Approved schedule |
| Notifications | QA mailbox | Support/on-call group |

Khi deploy:

1. Kiểm tra parameter rules hoặc environment variables.
2. Xác nhận connection được bind vào nguồn đúng.
3. Xác nhận credential tồn tại và có quyền tối thiểu.
4. Kiểm tra refresh policy và gateway/Bridge.
5. Kiểm tra không có đường dẫn hoặc endpoint test còn sót trong production.
6. Chạy smoke test và đối chiếu một số KPI chuẩn.

Không thay đổi công thức KPI giữa các môi trường bằng cách sửa code thủ công trong production. Nếu có khác biệt nghiệp vụ thật, phải đưa thay đổi về Git, review và phát hành lại.

## 11. Tự động hóa kiểm tra bằng CI

Continuous Integration (CI) chạy kiểm tra tự động khi có commit hoặc pull request. Một pipeline BI có thể gồm:

~~~text
Pull request
    |
    v
Validate repository structure
    |
    v
Lint / format SQL and configuration
    |
    v
Compile transformation project
    |
    v
Run unit and data quality tests
    |
    v
Validate semantic model / LookML
    |
    v
Security scan (secrets, permissions, dependencies)
    |
    v
Build release artifact
    |
    v
Review result and approve merge
~~~

Tùy công cụ, không phải bước nào cũng chạy được hoàn toàn trên CI agent. Cần xác định công cụ CLI, runtime, license, credentials và quyền test cần thiết.

### 11.1. Kiểm tra SQL và dữ liệu

- Format và lint SQL.
- Compile dbt project.
- Kiểm tra schema, not-null, unique và relationships.
- Kiểm tra accepted values và freshness của source.
- Chạy unit test cho logic biến đổi quan trọng.
- So sánh control totals trước/sau.
- Chạy regression test cho downstream model.

### 11.2. Kiểm tra semantic model và báo cáo

- Validate LookML hoặc metadata theo công cụ.
- Kiểm tra tên field, relationship và measure.
- Chạy truy vấn mẫu cho KPI quan trọng.
- Kiểm tra RLS/access filter bằng role test.
- Kiểm tra report/dashboard có tham chiếu đến field bị xóa/đổi tên.
- Kiểm tra định dạng, filter mặc định và data-as-of.

## 12. Triển khai liên tục và release artifact

Continuous Delivery/Deployment (CD) đưa artifact đã kiểm tra sang môi trường kế tiếp.

Quy trình đề xuất:

1. Merge PR vào nhánh tích hợp.
2. CI chạy lại các kiểm tra bắt buộc.
3. Tạo release artifact hoặc xác định commit SHA chính xác.
4. Deploy vào test/staging.
5. Chạy integration test, permission test và UAT.
6. Phê duyệt release.
7. Deploy đúng artifact/commit đã được duyệt lên production.
8. Ghi release manifest và deployment ID.
9. Chạy smoke test và xác nhận refresh.
10. Theo dõi lỗi, latency và freshness sau release.

Không build lại một artifact khác cho production từ source đã thay đổi sau UAT. Nếu source thay đổi, cần chạy lại các kiểm tra liên quan và phê duyệt lại.

### 12.1. Ví dụ release manifest

~~~yaml
release:
  product: sales-bi
  version: 2.3.0
  git_commit: "a84d31f"
  source_snapshot: "2026-12-14T23:59:00Z"
  semantic_model: "sales-model"
  environment: "production"
  deployed_at: "2026-12-15T02:30:00Z"
  approved_by: "sales-data-owner"
  migration: "2026-12-15-add-paid-revenue"
~~~

Giá trị trên chỉ là ví dụ. Manifest không nên chứa credential, token hoặc thông tin nhạy cảm. Lưu thêm link PR, CI run, test report và deployment run ID ở hệ thống release nếu có.

## 13. Version hóa Power BI

Power BI có thể được phát triển và version hóa qua nhiều hình thức:

- **PBIX** là file dự án gộp; phù hợp trao đổi hoặc lưu artifact nhưng không thuận lợi cho Git diff/merge vì là file nhị phân.
- **PBIP (Power BI Project)** lưu định nghĩa report và semantic model thành cấu trúc thư mục/file, thuận lợi hơn cho source control.
- **TMDL** biểu diễn semantic model bằng cấu trúc văn bản chia theo đối tượng, giúp review thay đổi bảng, measure, role và relationship.
- **PBIR** biểu diễn report definition theo file JSON có cấu trúc, giúp theo dõi thay đổi page, visual và bookmark.

### 13.1. Quy trình tham khảo

1. Lưu report/model dưới dạng PBIP nếu phiên bản và tính năng của tổ chức hỗ trợ.
2. Chọn TMDL cho semantic model và định dạng report source phù hợp.
3. Commit các file định nghĩa cần thiết vào Git.
4. Loại file local/cache khỏi Git theo hướng dẫn, ví dụ **.pbi/localSettings.json** và **.pbi/cache.abf**.
5. Review diff để xác định measure, relationship, role hoặc visual nào thay đổi.
6. Dùng CI/validation và deployment pipeline để triển khai.
7. Áp dụng parameter/connection rules cho môi trường đích.
8. Kiểm tra semantic model, report, refresh và app sau deploy.

Không chỉnh sửa file metadata bên ngoài Power BI Desktop nếu chưa hiểu schema và giới hạn hỗ trợ. Microsoft lưu ý một số thao tác chỉnh metadata trực tiếp có thể tạo hành vi không mong muốn hoặc trạng thái model không nhất quán. Dùng format được hỗ trợ, lưu bản sao và chạy validation trước khi deploy.

Tài liệu Microsoft:

- [Power BI Desktop projects (PBIP)](https://learn.microsoft.com/power-bi/developer/projects/projects-overview)
- [Semantic model folder and TMDL](https://learn.microsoft.com/power-bi/developer/projects/projects-dataset)
- [Enhanced report format (PBIR)](https://learn.microsoft.com/power-bi/developer/embedded/projects-enhanced-report-format)
- [Fabric deployment pipelines process](https://learn.microsoft.com/power-bi/create-reports/deployment-pipelines-process)

## 14. Version hóa Tableau

Tableau có nhiều loại file:

- **.twb:** workbook definition; thường là file XML/text, có thể xem diff ở mức văn bản nhưng không phải lúc nào diff cũng dễ hiểu.
- **.twbx:** packaged workbook; là gói nén có thể chứa workbook, local data và ảnh. Nếu có extract, gói có thể chứa dữ liệu thực.
- **.tds / .tdsx:** data source definition hoặc packaged data source.
- Extract và workbook published có thể được quản lý thêm bằng revision history trên Tableau Server/Cloud tùy cấu hình.

Quy trình:

1. Lưu workbook/data source theo quy ước tên và project.
2. Nếu đưa **.twb** vào Git, kiểm tra diff trước khi merge.
3. Chỉ đưa **.twbx** vào repository khi đã đánh giá nội dung gói, dung lượng và dữ liệu.
4. Không commit extract chứa PII hoặc dữ liệu production nếu chưa có phê duyệt.
5. Dùng Tableau Server/Cloud revision history để khôi phục revision khi phù hợp.
6. Ghi version, owner, connection mode (Live/Extract) và refresh schedule trong release manifest.

Tệp **.twb** hoặc **.twbx** có thể chứa filter values hoặc thông tin gợi ý dữ liệu khi mở dưới dạng văn bản. Không coi việc đóng gói workbook là biện pháp bảo vệ dữ liệu.

Tài liệu Tableau:

- [Tableau file types and folders](https://help.tableau.com/current/pro/desktop/en-us/environ_filesandfolders.htm)
- [Save your work](https://help.tableau.com/current/pro/desktop/en-us/save_savework.htm)
- [Workbook revision history REST API](https://help.tableau.com/current/api/rest_api/en-us/REST/rest_api_ref_revisions.htm)

## 15. Version hóa Looker / LookML

Looker tích hợp Git ở cấp LookML project:

- Mỗi project tương ứng một Git repository.
- Developer làm việc trên nhánh riêng trong Development Mode.
- Thay đổi chỉ ảnh hưởng người dùng Production sau khi được merge/deploy.
- Có thể yêu cầu pull request qua Git provider.
- Advanced deploy mode cho phép triển khai commit SHA hoặc tag cụ thể thay vì luôn dùng commit mới nhất trên nhánh production.

Quy trình:

1. Tạo developer branch.
2. Chỉnh LookML và chạy validation.
3. Chạy data tests nếu project có cấu hình.
4. Commit và push thay đổi.
5. Mở PR và review.
6. Merge vào production branch.
7. Deploy đúng commit/tag bằng workflow được cấu hình.
8. Kiểm tra Explore, dashboard, PDT và schedule sau deploy.

Không mặc định mọi Looker project đều có cùng tên production branch hoặc cùng cách deploy. Kiểm tra Git settings, pull request requirement và advanced deploy mode của project trước khi viết automation.

Tài liệu Google Cloud:

- [Looker version control and deploying](https://docs.cloud.google.com/looker/docs/version-control-and-deploying-changes)
- [Setting up a Git connection](https://docs.cloud.google.com/looker/docs/setting-up-git-connection)
- [Advanced deploy mode](https://docs.cloud.google.com/looker/docs/advanced-deploy-mode)
- [Configuring project version control settings](https://docs.cloud.google.com/looker/docs/git-options)

## 16. Kiểm soát phiên bản SQL và dbt

Với dbt hoặc SQL project, version hóa cả model và các hợp đồng liên quan:

- **models/**: SQL transformations.
- **schema.yml**: tests và descriptions.
- **macros/**: logic dùng chung.
- **seeds/**: dữ liệu tham chiếu nhỏ, không chứa dữ liệu nhạy cảm.
- **snapshots/**: logic theo dõi thay đổi lịch sử.
- **tests/**: kiểm tra nghiệp vụ và chất lượng.
- **dbt_project.yml**: cấu hình dự án không chứa secret.
- **packages.yml/lock file**: dependency và phiên bản package theo quy trình dự án.

Một pipeline CI có thể chạy:

~~~bash
dbt deps
dbt parse
dbt compile --target ci
dbt build --select state:modified+ --state artifacts/previous
~~~

Các lệnh và selector phụ thuộc phiên bản dbt, adapter và cách pipeline lưu manifest của nhánh trước. Thư mục **artifacts/previous** trong ví dụ phải chứa manifest hợp lệ của trạng thái cần so sánh; pipeline phải tải hoặc tạo state artifact đó trước khi chạy lệnh. Không sao chép nguyên lệnh vào mọi dự án nếu chưa cấu hình state comparison.

Tài liệu dbt:

- [About dbt projects](https://docs.getdbt.com/docs/build/projects)
- [Data tests](https://docs.getdbt.com/docs/build/data-tests)

## 17. Kiểm thử tương thích và regression

Mỗi thay đổi cần xác định các consumer bị ảnh hưởng:

| Thay đổi | Kiểm tra bắt buộc |
|---|---|
| Thêm dimension | Relationship, filter, cardinality và report fields |
| Đổi grain | Aggregation, fanout, total và downstream contract |
| Đổi định nghĩa KPI | Đối chiếu lịch sử, DAX/LookML/SQL và release notes |
| Đổi tên/xóa cột | Tất cả model, dashboard, export và API phụ thuộc |
| Đổi connection | Data source, credentials, gateway, refresh |
| Đổi RLS/access filter | Role test, cross-region test và export |
| Đổi incremental logic | Late-arriving updates, deletes và backfill |
| Đổi package/runtime | Compile, build và regression test |

Không chỉ kiểm tra bảng vừa sửa. Chạy các test downstream và kiểm tra những dashboard quan trọng nhất có dùng model đó.

## 18. Quản lý migration và rollback

Rollback code và rollback dữ liệu là hai việc khác nhau:

- Git revert có thể khôi phục định nghĩa SQL, LookML hoặc metadata.
- Deploy artifact cũ có thể khôi phục model/report đã phát hành.
- Database migration đã xóa hoặc biến đổi dữ liệu có thể không đảo ngược được chỉ bằng Git.
- Extract/semantic model có thể cần refresh hoặc rebuild sau khi quay về version cũ.

Trước release, chuẩn bị:

1. Commit/tag của bản đang chạy tốt.
2. Artifact đã build và test.
3. Database migration và hướng khôi phục.
4. Backup/snapshot phù hợp với dữ liệu có rủi ro.
5. Danh sách consumer và owner cần thông báo.
6. Tiêu chí kích hoạt rollback.

Với thay đổi schema, ưu tiên expand-and-contract để có thời gian chuyển consumer. Nếu đã xóa cột hoặc thay đổi dữ liệu, đôi khi cần forward-fix thay vì rollback đơn giản.

Ví dụ revert một commit:

~~~bash
git revert a84d31f
git push origin main
~~~

Chỉ dùng khi commit đó đã được xác định là nguyên nhân và revert không tạo xung đột với thay đổi mới. Với release production, phải chạy lại CI, review và deploy theo quy trình; không force-push để xóa lịch sử của nhánh dùng chung.

## 19. Ví dụ xuyên suốt: thay đổi định nghĩa Paid Revenue

Giả sử nhóm BI phát hiện báo cáo doanh thu đang cộng cả đơn pending. Business owner duyệt định nghĩa mới:

**Paid Revenue = SUM(order_total) WHERE status = 'paid'.**

Quy trình quản lý phiên bản:

1. Tạo ticket **BI-142** mô tả sai lệch và KPI contract mới.
2. Tạo branch **fix/BI-142-paid-revenue**.
3. Sửa SQL model và measure semantic model.
4. Thêm test xác nhận pending/cancelled không được tính.
5. Cập nhật metric definition và release notes.
6. Mở PR, đính kèm kết quả đối soát và ảnh hưởng dashboard.
7. CI chạy compile, data tests và semantic validation.
8. Reviewer kiểm tra logic và owner xác nhận KPI.
9. Merge, tạo release **sales-model-v3.0.0** vì định nghĩa KPI đã thay đổi không tương thích với số liệu cũ.
10. Deploy vào test, chạy UAT và xác nhận các dashboard downstream.
11. Deploy đúng artifact đã duyệt lên production.
12. Ghi commit SHA, model version, thời điểm và người phê duyệt.

Nếu cần giữ khả năng so sánh lịch sử, có thể công bố metric mới song song hoặc ghi rõ ngày hiệu lực của định nghĩa. Không âm thầm tính lại số liệu cũ rồi khiến người dùng so sánh hai kỳ theo hai định nghĩa khác nhau.

## 20. Những lỗi quản lý phiên bản thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ lưu PBIX/TWBX nhị phân | Khó review diff và merge | Dùng định dạng project/text khi hỗ trợ |
| Commit file .env hoặc password | Lộ credential | Secret scan, ignore file và rotate ngay nếu lộ |
| Sửa trực tiếp production | Không truy vết và khó tái lập | Mọi thay đổi đi qua Git/PR/release |
| Dùng branch quá lâu | Conflict và khó tích hợp | Branch ngắn, merge thường xuyên |
| Không version KPI | Người dùng không biết định nghĩa nào đang áp dụng | Semantic version và metric contract |
| Xóa cột ngay | Dashboard downstream hỏng | Expand-and-contract |
| Build lại artifact sau UAT | Production khác bản đã duyệt | Promote cùng artifact/commit |
| Cấu hình khác nhau ngoài kiểm soát | Dev/test pass nhưng prod fail | Environment parameters và release manifest |
| Không lưu dependency | Không biết ai bị ảnh hưởng | Lineage và impact analysis |
| Rollback code nhưng không xử lý dữ liệu | Model lỗi hoặc dữ liệu sai còn tồn tại | Kế hoạch migration và data recovery riêng |

## 21. Checklist trước khi phát hành

- [ ] Source SQL, semantic model và report metadata đã nằm trong repository phù hợp?
- [ ] Branch và commit có mã ticket, mục tiêu rõ?
- [ ] PR có data impact, KPI impact, security impact và rollback plan?
- [ ] Code review đã được hoàn tất bởi người có chuyên môn?
- [ ] Không có secret, token, local cache hoặc extract nhạy cảm trong commit?
- [ ] Version model và KPI contract đã được cập nhật?
- [ ] Breaking schema changes có migration và consumer plan?
- [ ] Config dev/test/prod tách biệt và được quản lý an toàn?
- [ ] CI đã compile, lint, test và validate?
- [ ] Artifact production đúng commit/build đã được duyệt?
- [ ] Parameter, connection, credentials và refresh đã được xác nhận?
- [ ] RLS và quyền truy cập đã được kiểm tra?
- [ ] Release manifest, test evidence và release notes đã lưu?
- [ ] Có artifact/version trước đó và kế hoạch rollback?
- [ ] Sau deploy đã smoke test và kiểm tra data freshness?

**Ghi nhớ:** Git giữ lịch sử thay đổi; data contract giữ ý nghĩa và tính tương thích của mô hình; cấu hình môi trường quyết định artifact kết nối và chạy ở đâu; CI/CD kiểm tra và đưa đúng artifact qua các stage. Khi bốn phần này được liên kết bằng commit, version, test evidence và release manifest, nhóm BI có thể giải thích, tái lập và khôi phục một bản phát hành có kiểm soát.

**Tài liệu tham khảo chính thức:**

- [Power BI Desktop projects (PBIP)](https://learn.microsoft.com/power-bi/developer/projects/projects-overview)
- [Power BI semantic model folder and TMDL](https://learn.microsoft.com/power-bi/developer/projects/projects-dataset)
- [Power BI enhanced report format (PBIR)](https://learn.microsoft.com/power-bi/developer/embedded/projects-enhanced-report-format)
- [Fabric deployment pipelines process](https://learn.microsoft.com/power-bi/create-reports/deployment-pipelines-process)
- [Tableau file types and folders](https://help.tableau.com/current/pro/desktop/en-us/environ_filesandfolders.htm)
- [Tableau workbook revisions REST API](https://help.tableau.com/current/api/rest_api/en-us/REST/rest_api_ref_revisions.htm)
- [Looker version control and deploying](https://docs.cloud.google.com/looker/docs/version-control-and-deploying-changes)
- [Looker advanced deploy mode](https://docs.cloud.google.com/looker/docs/advanced-deploy-mode)
- [dbt projects](https://docs.getdbt.com/docs/build/projects)
- [dbt data tests](https://docs.getdbt.com/docs/build/data-tests)
