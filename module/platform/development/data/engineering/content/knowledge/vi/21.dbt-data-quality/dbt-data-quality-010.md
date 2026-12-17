# Tích hợp kiểm tra dbt vào quá trình review và CI

## 1. Kết quả cần đạt: một thay đổi có thể được đánh giá bằng bằng chứng

Một pull request sửa model dbt có thể chạy đúng cú pháp nhưng làm tổng tiền thay đổi, bỏ một nhóm khách hàng hoặc phá giao diện của consumer. Review cần giải thích được hành vi mới, còn CI cần kiểm chứng những yêu cầu được chọn trên đúng mã nguồn và ngữ cảnh. Hai công việc hỗ trợ nhau; một dấu kiểm xanh không thay việc hiểu logic và phạm vi ảnh hưởng.

Sau bài học, bạn có thể:

- Xác định các kiểm tra cần có cho một thay đổi model, macro, contract hoặc cấu hình.
- Tạo một CI tự chứa với fixture, unit test và data test, chạy trong database thử nghiệm riêng.
- Giữ exit code, danh sách tài nguyên và artifact để tránh kết luận thành công khi không có kiểm tra nào chạy.
- Mở rộng phạm vi bằng state selection và defer khi có baseline đáng tin.
- Diễn giải kết quả review/CI với những giới hạn cụ thể trước khi merge và triển khai.

Bài dùng **dbt Core v1, mốc 1.10.13, dbt-postgres 1.9.1 và PostgreSQL 16**. Ví dụ workflow dùng GitHub Actions trên GitHub.com với runner Linux; cùng nguyên tắc có thể áp dụng vào hệ thống CI khác nhưng cú pháp và hành vi cần được đối chiếu riêng. Đây không phải thông báo phiên bản mới nhất.

Dữ liệu và yêu cầu nghiệp vụ trong bài là giả định, không có dataset ngoài. Các tệp và lệnh là hướng dẫn để người học tạo trong repository thực hành. Bài không khẳng định workflow đã được kích hoạt, test đã chạy, PR đã tạo hay có thay đổi nào được deploy.

Trong Data Engineering, CI là một phần của DataOps: nó nối quản lý mã nguồn, kiểm chứng SQL, chất lượng dữ liệu và bằng chứng triển khai. Nó chưa thay kiểm tra ingestion, độ mới nguồn, đối soát dữ liệu production hoặc theo dõi hệ thống sau phát hành.

## 2. Xác định các điểm cần quyết định trong một thay đổi

```mermaid
flowchart LR
    A[Thay đổi trên nhánh] --> B[Review yêu cầu và phạm vi]
    B --> C[CI trên phiên bản mã xác định]
    C --> D[Đọc bằng chứng và giới hạn]
    D --> E[Quyết định merge]
    E --> F[Triển khai theo quy trình]
    F --> G[Kiểm chứng dữ liệu phục vụ]
```

Merge và triển khai là những bước riêng. CI có thể thử mã ứng viên trên database tạm, trong khi production vẫn dùng một revision cũ. Không mô tả “đã kiểm chứng production” nếu job chỉ dùng fixture.

Một kết luận CI có ý nghĩa cần đủ bốn thành phần:

```text
Mã nguồn được thử + môi trường/đầu vào + phạm vi tài nguyên/kiểm tra
+ kết quả và bằng chứng của lần chạy đó
```

Thiếu một thành phần có thể dẫn đến hiểu nhầm. Chẳng hạn test đạt trên commit cũ không xác nhận commit vừa được push; dùng adapter PostgreSQL không xác minh một cú pháp chỉ chạy trên Spark; selector rỗng không chứng minh model không vi phạm quy tắc.

Trước khi đưa một kiểm tra thành điều kiện bắt buộc, xác định ai xử lý khi nó lỗi, thời gian/tài nguyên cần thiết và loại kết luận được phép rút ra. Không tạo một job duy nhất tên “quality” rồi để reviewer đoán job đó bao phủ gì.

## 3. Review bắt đầu từ hành vi dữ liệu

Một PR nên mô tả vấn đề bằng trigger và kết quả trước/sau. Ví dụ: “Đơn paid có refund đang bị tính bằng gross; thay đổi trừ refund trước khi tổng hợp, giữ nguyên việc loại đơn pending.” Đây là hợp đồng để thiết kế kiểm tra, thay vì chỉ liệt kê đã sửa một hàm SUM.

| Nội dung review | Câu hỏi cần giải quyết |
|---|---|
| Grain và khóa | Mỗi dòng biểu diễn gì? Join hay tổng hợp có làm thay grain không? |
| Nguồn và phạm vi | Đọc nguồn, partition, tenant và khoảng thời gian nào? |
| Logic thay đổi | Bản ghi nào có kết quả mới, bản ghi nào phải giữ nguyên? |
| Biên và thiếu dữ liệu | Null, không có dòng, trạng thái lạ, ngày biên được xử lý thế nào? |
| Giao diện consumer | Tên/kiểu cột, đơn vị, contract hoặc semantics có đổi không? |
| Trạng thái lịch sử | Incremental/snapshot cần xử lý lại dữ liệu cũ ra sao? |
| Macro và cấu hình | Có thay đổi SQL của nhiều node, hook hoặc đích đọc/ghi không? |
| Vận hành | Tải, lịch, quyền, retry và kế hoạch phục hồi thay đổi thế nào? |

Nếu người sửa code đồng thời đổi kỳ vọng test từ 180 thành 200 mà không có thay đổi hợp đồng, cần kiểm tra lý do. Một test luôn cập nhật để phản ánh implementation có thể mất khả năng phát hiện lỗi.

Review cũng cần đọc những thay đổi xóa hoặc hạ severity test. Có thể hợp lý khi hợp đồng thay đổi, nhưng phải giải thích phạm vi, người chấp thuận và cơ chế kiểm soát thay thế. Không bỏ relationship test chỉ vì fixture hoặc môi trường CI được dựng chưa đúng.

## 4. Chọn lớp kiểm tra theo loại rủi ro

| Lớp | Bằng chứng chính | Chưa chứng minh |
|---|---|---|
| Phân tích dự án | YAML/Jinja và cấu trúc tài nguyên được đọc | SQL chạy được hoặc dữ liệu đúng |
| Biên dịch | SQL được dựng theo target/biến của invocation | Model đã được materialize thành công |
| Unit test | Logic model cho các fixture và expected output cụ thể | Nguồn thật đầy đủ, đúng hoặc mới |
| Dựng model trong vùng CI | Đường thực thi SQL/materialization trên adapter thử | Tải lớn hoặc mọi trạng thái production |
| Data test | Ràng buộc trên relation đang được kiểm tra | Mọi công thức nghiệp vụ đều đúng |
| Đối soát/contract | Giá trị và giao diện nằm trong phạm vi kiểm tra | Tất cả consumer không bị ảnh hưởng |
| Kiểm tra nguồn và vận hành | Độ mới, hoàn tất lô, quyền hoặc đường triển khai | Toàn bộ lịch sử đã được xử lý lại |

Unit tests của dbt dùng đầu vào tĩnh để đánh giá logic SQL trong phạm vi được hỗ trợ, có từ v1.8. YAML unit test đặt trong model-paths; những tham chiếu đầu vào cần được khai báo phù hợp. Chúng vẫn có thể dùng database để thực thi SQL thử nghiệm. Xem [Unit tests](https://docs.getdbt.com/docs/build/unit-tests).

Một lệnh compile có thể chạy truy vấn introspection hoặc macro có kết nối; không coi compile là một sandbox không tác động. Với code PR có hook/macro, quyền và môi trường thực thi cần phù hợp ngay cả ở bước tạo SQL.

Cờ `--empty` có thể hỗ trợ dựng cấu trúc với ref/source giới hạn không có dòng, nhưng SQL vẫn chạy ở nền tảng dữ liệu. Nó không thay unit test, kiểm tra kết quả với dữ liệu hoặc phép thử cập nhật incremental. Xem [Schema-only runs](https://docs.getdbt.com/reference/commands/run#the---empty-flag).

## 5. Môi trường CI cần tách nguồn đọc và đích ghi

Một target tên ci không tự bảo đảm chỉ truy cập tài nguyên thử nghiệm. Sự tách biệt cần được thể hiện bằng database/schema, danh tính, tuyến mạng và nguồn dữ liệu thực tế.

Trong lab, PostgreSQL service được tạo cho một job rồi bỏ cùng job. Dữ liệu chỉ là các dòng fixture trong mã, không có credential kho dữ liệu thật hoặc nguồn production. Password mẫu ở workflow là giá trị của dịch vụ tạm đó, không phải secret dùng ở hệ thống khác.

Trong dự án dùng warehouse chung, cần có schema/namespace riêng cho mỗi job hoặc lần thử. Mã PR, run_id và attempt có thể được dùng qua quy tắc đặt tên đã chuẩn hóa. Không dùng tên nhánh tùy ý làm identifier mà chưa kiểm tra ký tự, độ dài và va chạm.

Tách schema ghi chưa đủ: source có thể vẫn trỏ production, hoặc defer có thể giải quyết một ref về relation của baseline. Cần ghi cả đích ghi và nguồn đọc đã được chấp thuận cho ngữ cảnh đó.

Code trong PR có thể thay macro, workflow hoặc script. Không chạy code chưa được tin cậy với credential production chỉ để CI có dữ liệu. Với GitHub, không dùng pull_request_target rồi checkout/chạy code PR như một cách lấy secret bị thiếu ở PR thường; cơ chế trigger và phạm vi quyền khác nhau. Tham chiếu [Workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows).

Với CI có quyền cao hơn ở tổ chức, cần một ranh giới tin cậy và quy trình tương ứng. Fixture CI trong bài giải quyết phạm vi tự chứa; kết quả đạt của nó không tự cho phép mở quyền hoặc triển khai.

## 6. Tái lập môi trường và xác định revision được thử

Ghi lại tối thiểu: revision checkout thực tế, revision đầu PR nếu có, baseline liên quan, phiên bản Python/Core/adapter, engine, profile/target, biến không nhạy cảm, selector và phiên bản fixture. Nếu workflow thử một merge commit của PR với nhánh đích, phải mô tả đúng đó là phiên bản tích hợp tạm.

Trên GitHub Actions, pull_request thường dùng ref merge và GITHUB_SHA của merge commit tương ứng; nó có thể khác head SHA của nhánh PR. Dùng `git rev-parse HEAD` để ghi mã thật được thử, không chỉ lấy số PR làm định danh kết quả. Xem [Pull request event semantics](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request).

Lab ghim hai gói trực tiếp:

```text
# requirements.in
dbt-core==1.10.13
dbt-postgres==1.9.1
```

Điều này chưa đóng băng mọi phụ thuộc bắc cầu. Bản vận hành cần lock/hash hoặc image đã được duyệt theo chính sách tổ chức; lab sẽ lưu `pip freeze` làm bằng chứng bộ gói thực sự được giải quyết. Python 3.11 và image postgres:16 cũng là nhánh phiên bản; ghi bản vá/image digest thực tế nếu cần tái lập chính xác hơn.

Workflow phía sau dùng các major tag action đã chỉ rõ để dễ đọc. Tag có thể thay đổi; khi áp dụng thành một quy trình được bảo vệ, chọn commit SHA đã review và quản lý cập nhật action/image cùng phụ thuộc. Không gọi tag major là một bản khóa bất biến.

Không cache toàn bộ schema hoặc artifact run cũ rồi coi là kết quả thử mới. Cache thư viện có thể giảm thời gian cài; cache dữ liệu/manifest cần được kiểm soát theo revision, trạng thái và mục tiêu sử dụng. Một schema CI cũ chứa parent có thể che lỗi dependency mà một job mới hoàn toàn sẽ gặp.

## 7. Hợp đồng và dữ kiện của repository thực hành

Model báo cáo phải trả đúng một dòng với hai cột:

| Cột | Ý nghĩa |
|---|---|
| paid_count | Số đơn có status paid |
| net_amount | Tổng gross_amount trừ refund_amount của chính các đơn paid |

Refund trong nguồn lab là số dương cần trừ. Mọi amount cùng một đơn vị tiền quy ước. Khi không có đơn paid, yêu cầu trả một dòng với hai giá trị 0, thay vì mất dòng hoặc trả NULL.

Fixture tích hợp:

| order_id | status | gross_amount | refund_amount |
|---|---|---|---|
| 101 | paid | 120.00 | 0.00 |
| 102 | paid | 80.00 | 20.00 |
| 103 | pending | 50.00 | 0.00 |

Kỳ vọng paid_count là 2, net_amount là `(120 - 0) + (80 - 20) = 180.00`. Đơn pending không đóng góp vào hai chỉ tiêu. Nếu code chỉ tổng gross của các đơn paid, kết quả thành 200.00; nếu bỏ filter status, kết quả thành 230.00 và paid_count thành 3.

Hai sai lệch này giúp thiết kế test có khả năng phân biệt thay đổi hành vi. Không cần kiểm tra bản thân hàm SUM của PostgreSQL; cần kiểm tra quy tắc chọn đơn và xử lý refund/không có đơn được chọn.

## 8. Cấu trúc project, profile và model

Ví dụ giả định project dbt nằm ở gốc repository:

```text
de_review_ci_lab/
├── requirements.in
├── dbt_project.yml
├── ci/
│   └── profiles.yml
├── models/
│   ├── stg_ci_orders.sql
│   ├── fct_ci_net.sql
│   └── quality.yml
├── tests/
│   └── assert_ci_net_fixture.sql
└── .github/workflows/dbt-ci.yml
```

Tạo `dbt_project.yml`:

```yaml
name: de_review_ci_lab
version: '1.0.0'
config-version: 2
profile: de_review_ci_lab
require-dbt-version: '==1.10.13'
model-paths: ['models']
test-paths: ['tests']
models:
  de_review_ci_lab:
    +materialized: table
data_tests:
  de_review_ci_lab:
    +severity: error
    +error_if: '!= 0'
    +warn_if: '!= 0'
```

Template `ci/profiles.yml` có thể quản lý cùng repository vì không chứa credential thật:

```yaml
de_review_ci_lab:
  target: ci
  outputs:
    ci:
      type: postgres
      host: "{{ env_var('DBT_CI_HOST') }}"
      port: "{{ env_var('DBT_CI_PORT', '5432') | int }}"
      dbname: "{{ env_var('DBT_CI_DATABASE') }}"
      user: "{{ env_var('DBT_CI_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_CI_PASSWORD') }}"
      schema: "{{ env_var('DBT_CI_SCHEMA') }}"
      threads: 2
      sslmode: disable
```

`sslmode: disable` chỉ dành kết nối loopback tới PostgreSQL service tạm trên runner của ví dụ. Kết nối tới warehouse/DB từ xa phải dùng cấu hình TLS và danh tính phù hợp môi trường đó. Không dùng profile này làm template production nguyên trạng.

Có thể ignore `.venv/`, `target/`, `logs/`, các tệp secret local và `.env` theo cấu trúc project; giữ template profile không nhạy cảm ở ci. Đừng dùng `gitignore` như cơ chế thu hồi một secret từng bị commit.

Tạo `models/stg_ci_orders.sql`:

```sql
with fixture(order_id, status, gross_amount, refund_amount) as (
    values
        (101, 'paid', 120.00, 0.00),
        (102, 'paid', 80.00, 20.00),
        (103, 'pending', 50.00, 0.00)
)
select
    cast(order_id as integer) as order_id,
    cast(status as text) as status,
    cast(gross_amount as numeric(12, 2)) as gross_amount,
    cast(refund_amount as numeric(12, 2)) as refund_amount
from fixture
```

Tạo `models/fct_ci_net.sql`:

```sql
select
    count(*) as paid_count,
    cast(
        coalesce(sum(gross_amount - refund_amount), 0)
        as numeric(12, 2)
    ) as net_amount
from {{ ref('stg_ci_orders') }}
where status = 'paid'
```

Không có GROUP BY nên query tổng hợp trả một dòng ngay cả khi tập sau filter rỗng; coalesce đưa tổng rỗng về 0 theo yêu cầu. Đây là lựa chọn nghiệp vụ của lab, không áp dụng cho mọi chỉ số mà NULL có ý nghĩa khác.

## 9. Data test và unit test đánh giá hai tập dữ kiện khác nhau

Tạo `models/quality.yml`:

```yaml
version: 2
models:
  - name: stg_ci_orders
    description: Mot dong cho moi don trong fixture CI.
    columns:
      - name: order_id
        data_tests:
          - not_null:
              name: ci_orders_id_not_null
          - unique:
              name: ci_orders_id_unique

  - name: fct_ci_net
    description: Mot dong tong hop cac don paid, da tru refund.
    columns:
      - name: paid_count
        data_tests:
          - not_null:
              name: ci_paid_count_not_null
      - name: net_amount
        data_tests:
          - not_null:
              name: ci_net_amount_not_null

unit_tests:
  - name: paid_refund_and_pending
    model: fct_ci_net
    given:
      - input: ref('stg_ci_orders')
        rows:
          - {order_id: 1, status: paid, gross_amount: 120.00, refund_amount: 0.00}
          - {order_id: 2, status: paid, gross_amount: 80.00, refund_amount: 20.00}
          - {order_id: 3, status: pending, gross_amount: 50.00, refund_amount: 0.00}
    expect:
      rows:
        - {paid_count: 2, net_amount: 180.00}

  - name: no_paid_orders
    model: fct_ci_net
    given:
      - input: ref('stg_ci_orders')
        rows:
          - {order_id: 4, status: pending, gross_amount: 50.00, refund_amount: 0.00}
    expect:
      rows:
        - {paid_count: 0, net_amount: 0.00}
```

Hai unit test thay dữ liệu đầu vào tham chiếu bằng fixture khai báo. Ca thứ hai không có đơn paid dù input còn một đơn pending, giúp phát hiện việc bỏ filter hoặc trả tổng NULL. Nó không chứng minh mọi hành vi incremental, timezone hoặc join chưa xuất hiện trong model.

Tạo `tests/assert_ci_net_fixture.sql`:

```sql
with inspected as (
    select
        count(*) as result_rows,
        coalesce(sum(paid_count), 0) as observed_count,
        coalesce(sum(net_amount), 0) as observed_amount
    from {{ ref('fct_ci_net') }}
)
select *
from inspected
where result_rows <> 1
   or observed_count <> 2
   or observed_amount <> 180.00
```

Singular data test này đối chiếu relation vật lý được dựng từ fixture tích hợp ba dòng. Nó không phải kỳ vọng của ca unit no_paid_orders; hai ca dùng tập đầu vào khác nhau. Nếu relation vật lý bị rỗng, điều kiện result_rows cũng phát vi phạm thay vì cho test xanh vì không có dòng sai.

Dự án tối thiểu có **2 model, 2 unit test và 5 data test**: bốn generic test từ YAML và một singular test. Đây là số lượng kiểm tra của ví dụ, không phải chuẩn áp mọi repository. Khi thay phạm vi thật, cập nhật danh sách cần chạy cùng bằng chứng review.

## 10. Chuỗi lệnh CI và kiểm soát trường hợp không chạy test

Ví dụ dùng Bash trong runner Linux. Môi trường đã có Python/dbt và profile ở ci; các biến DBT_CI_* phải được cấp cho database thử nghiệm. Trước mỗi lệnh, gốc làm việc là project chứa dbt_project.yml.

```bash
set -euo pipefail
common=(--project-dir . --profiles-dir ci --profile de_review_ci_lab --target ci)
mkdir -p target/evidence

git rev-parse HEAD > target/evidence/tested-revision.txt
python --version > target/evidence/python-version.txt
dbt --version > target/evidence/dbt-version.txt
python -m pip freeze > target/evidence/resolved-packages.txt

dbt parse "${common[@]}" --target-path target/parse --log-path logs/parse
dbt debug "${common[@]}"

dbt ls "${common[@]}" --select 'test_type:unit' --output name --quiet \
  > target/evidence/unit-selection.txt
dbt ls "${common[@]}" --select 'test_type:data' --output name --quiet \
  > target/evidence/data-selection.txt

# Dung parent de co schema dau vao cho unit test.
dbt run "${common[@]}" --select stg_ci_orders \
  --target-path target/prepare --log-path logs/prepare

dbt test "${common[@]}" --select 'test_type:unit' \
  --target-path target/unit --log-path logs/unit

jq -e '.results | length == 2 and all(.[]; .status == "pass")' \
  target/unit/run_results.json

dbt build "${common[@]}" --exclude 'test_type:unit' \
  --target-path target/build --log-path logs/build

jq -e '
  (.results | map(select(.unique_id | startswith("model."))) | length == 2)
  and (.results | map(select(.unique_id | startswith("test."))) | length == 5)
  and (.results | length == 7)
  and (.results | all(.[]; .status == "success" or .status == "pass"))
' target/build/run_results.json
```

Bước prepare dựng đúng ba dòng fixture nhỏ, không quét nguồn ngoài. Unit test cần metadata/schema của parent theo luồng được hỗ trợ; không giả định khai báo fixture loại bỏ mọi yêu cầu database. Sau unit, build dựng hai model và chạy năm data test; unit đã được thực hiện riêng nên được exclude khỏi bước đó.

`jq -e` kiểm tra số kết quả và trạng thái của đúng artifact. Nếu selector không khớp và result rỗng, một exit code 0 của command dbt chưa đủ làm job thành công; phép đối chiếu số lượng sẽ thất bại. Nếu một node skipped/warn/error, chính sách lab cũng không chấp nhận. `jq` cần có trong runner, workflow phía sau chuẩn bị rõ công cụ này.

Trong repository thật, nên kiểm soát danh tính tài nguyên bắt buộc khi cần, không chỉ số lượng. Hai test khác thay thế hai test quan trọng vẫn có thể giữ nguyên tổng số. File discovery và manifest giúp reviewer đối chiếu tên; một bộ policy lớn cần danh sách và quy tắc có quản lý phiên bản.

Cờ pipefail quan trọng khi có pipeline shell: không để bước tee/formatter thành công che exit code dbt thất bại. Không thêm `|| true` hoặc continue-on-error vào kiểm tra chặn merge chỉ để workflow hiện xanh. Bước lưu artifact có thể vẫn chạy sau lỗi, nhưng không được xóa trạng thái lỗi của bước kiểm chứng.

## 11. Workflow GitHub Actions tự chứa

Tạo `.github/workflows/dbt-ci.yml` cho repository lab trên GitHub.com:

```yaml
name: dbt-ci-lab

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: dbt-ci-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: true

jobs:
  dbt-quality:
    name: dbt-quality
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_USER: dbt_ci_lab
          POSTGRES_PASSWORD: ephemeral_lab_only
          POSTGRES_DB: analytics_ci
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U dbt_ci_lab -d analytics_ci"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    env:
      DBT_CI_HOST: '127.0.0.1'
      DBT_CI_PORT: '5432'
      DBT_CI_DATABASE: analytics_ci
      DBT_CI_USER: dbt_ci_lab
      DBT_ENV_SECRET_CI_PASSWORD: ephemeral_lab_only
      DBT_CI_SCHEMA: ci_${{ github.run_id }}_${{ github.run_attempt }}
    steps:
      - name: Checkout tested revision
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install tools
        shell: bash
        run: |
          set -euo pipefail
          sudo apt-get update
          sudo apt-get install -y jq
          python -m pip install -r requirements.in
          python -m pip check

      - name: Validate dbt project
        shell: bash
        run: |
          set -euo pipefail
          common=(--project-dir . --profiles-dir ci --profile de_review_ci_lab --target ci)
          mkdir -p target/evidence
          git rev-parse HEAD > target/evidence/tested-revision.txt
          python --version > target/evidence/python-version.txt
          dbt --version > target/evidence/dbt-version.txt
          python -m pip freeze > target/evidence/resolved-packages.txt
          dbt parse "${common[@]}" --target-path target/parse --log-path logs/parse
          dbt debug "${common[@]}"
          dbt ls "${common[@]}" --select 'test_type:unit' --output name --quiet > target/evidence/unit-selection.txt
          dbt ls "${common[@]}" --select 'test_type:data' --output name --quiet > target/evidence/data-selection.txt
          dbt run "${common[@]}" --select stg_ci_orders --target-path target/prepare --log-path logs/prepare
          dbt test "${common[@]}" --select 'test_type:unit' --target-path target/unit --log-path logs/unit
          jq -e '.results | length == 2 and all(.[]; .status == "pass")' target/unit/run_results.json
          dbt build "${common[@]}" --exclude 'test_type:unit' --target-path target/build --log-path logs/build
          jq -e '
            (.results | map(select(.unique_id | startswith("model."))) | length == 2)
            and (.results | map(select(.unique_id | startswith("test."))) | length == 5)
            and (.results | length == 7)
            and (.results | all(.[]; .status == "success" or .status == "pass"))
          ' target/build/run_results.json

      - name: Preserve diagnostic artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: dbt-ci-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            target/
            logs/
          retention-days: 7
          if-no-files-found: warn
```

PostgreSQL service ở job chạy trực tiếp trên runner được truy cập qua host port 127.0.0.1:5432, khác với job container thường dùng tên service làm host. Các service container cần runner Linux/Docker phù hợp. Xem [GitHub PostgreSQL services](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers).

Checkout v4 hỗ trợ tắt lưu credential trong cấu hình Git; setup-python v5 cho phép chọn nhánh Python rõ ràng. Các tag này được chọn làm mốc ví dụ, không phải khuyến nghị rằng chúng là phiên bản mới nhất. Đối chiếu [Checkout v4](https://raw.githubusercontent.com/actions/checkout/v4/README.md) và [Setup Python v5](https://raw.githubusercontent.com/actions/setup-python/v5/README.md) trước khi chuẩn hóa workflow.

Artifact luôn được cố gắng giữ sau lỗi để chẩn đoán; thiếu file khi cài đặt hỏng không biến lỗi thành thành công. Upload artifact v4 của ví dụ áp dụng GitHub.com, không mặc định tương thích mọi GitHub Enterprise Server. Xem [Upload artifact v4](https://raw.githubusercontent.com/actions/upload-artifact/v4/README.md).

Workflow không deploy hay merge và không dùng secret của một warehouse thật. PostgreSQL service chỉ sống trong job. Khi chuyển sang kho dữ liệu dùng chung, cần thay credential, giới hạn quyền, giữ/dọn schema theo owner và cấu hình nguồn đọc đã được phép; không mở mạng production để làm workflow lab chạy qua.

## 12. Review kết quả CI qua một thay đổi có lỗi

Sau khi baseline đúng đã được kiểm chứng trong môi trường của bạn, một bài thử có chủ đích là đổi công thức trong fct_ci_net từ `sum(gross_amount - refund_amount)` thành `sum(gross_amount)`. Giữ nguyên filter paid, fixture và expected output.

Kỳ vọng:

| Kiểm tra | Kết quả dự kiến sau thay đổi |
|---|---|
| Parse | Có thể đạt vì cú pháp và tài nguyên vẫn hợp lệ |
| Chuẩn bị parent | Thành công với fixture ba đơn |
| Unit paid_refund_and_pending | Không đạt: actual net 200.00 thay vì 180.00 |
| Unit no_paid_orders | Có thể đạt: vẫn không có paid và tổng được coalesce về 0 |
| Bước build ở workflow | Không chạy tiếp vì unit step đã làm job lỗi |

Không tự điền bảng dự đoán này vào báo cáo như log thật. Nếu unit phát ERROR do query không biên dịch, chưa chứng minh đã bắt đúng regression refund; cần đọc actual/expected và thông điệp.

Một reviewer cần xác định test đã phát hiện đúng thay đổi nghiệp vụ. Không sửa expected từ 180 thành 200 để “đồng bộ với SQL” khi yêu cầu vẫn là net. Khôi phục công thức đúng rồi chạy lại trên revision mới; kết quả thất bại của revision trước phải được giữ để giải thích.

Thử loại bỏ filter paid là ca độc lập khác. Khi đó fixture chính có ba đơn và net 230.00, còn ca no_paid_orders có thể thành một đơn và 50.00. Unit tests giúp phân biệt hai lỗi có nguyên nhân khác nhau; không gộp mọi fail thành một thông báo “dbt không chạy”.

Một lần rerun không đổi mã có thể hữu ích khi có bằng chứng hạ tầng tạm thời. Nếu actual/expected sai xác định, rerun nhiều lần không phải bản sửa. Cũng không rerun tới khi dữ liệu nguồn tình cờ khớp kỳ vọng rồi xem regression đã hết.

## 13. Kết quả chặn merge phải gắn với revision và policy

Một bộ điều kiện bàn giao PR có thể gồm:

- Hợp đồng và hành vi trước/sau đã được người review hiểu rõ.
- Các kiểm tra bắt buộc cho phạm vi thay đổi đã hoàn thành trên revision hợp lệ.
- Không có test quan trọng bị bỏ qua, không được chọn hoặc bị hạ thành cảnh báo ngoài quyết định đã duyệt.
- Các lỗi hạ tầng/quan sát chưa được giải quyết không bị mô tả thành “test không có vi phạm”.
- Có kế hoạch xử lý lịch sử, triển khai và consumer nếu thay đổi cần chúng.

Workflow thành công không tự tạo một quy tắc bắt buộc trên nhánh. Cần cấu hình branch protection hoặc ruleset phù hợp để yêu cầu check dbt-quality và review trước merge. Tên job nên ổn định và không trùng với check khác gây nhập nhằng. Xem [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Sau khi push commit mới, bằng chứng của commit cũ không chứng minh commit mới đạt. Sau khi base branch thay đổi, phiên bản tích hợp được thử cũng có thể khác. Quy trình cần kiểm tra kết quả tương ứng trạng thái merge được chấp nhận; nếu dùng merge queue, phải cấu hình workflow xử lý merge_group theo yêu cầu của hệ thống. Không thêm trigger đó một cách hình thức rồi bỏ qua revision mà nó kiểm tra.

Không dùng path filter quá hẹp làm job bắt buộc bị thiếu khi sửa macro, package hoặc cấu hình chung. Nếu muốn bỏ qua một thay đổi chỉ tài liệu, phải có policy phân loại rõ và một kết quả có thể giải thích, không dùng bước rỗng mang tên kiểm tra dữ liệu.

Data tests cảnh báo có thể không làm dbt trả lỗi như severity error. Trong lab, gate artifact chỉ chấp nhận success/pass cho phạm vi bắt buộc. Repository thật cần xác định cảnh báo nào được phép, ai xử lý và thời hạn; không biến mọi warn thành pass khi dựng bảng tổng hợp kết quả.

Một ngoại lệ CI cần chỉ rõ PR/revision, test, lý do, ảnh hưởng, người chấp thuận và ngày hết hạn. Nếu thiếu quyền hoặc dữ liệu để thực hiện kiểm tra quan trọng, ghi giới hạn đó thành việc cần giải quyết; không xóa kiểm tra rồi kết luận đã đủ bằng chứng.

## 14. Mở rộng sang dự án lớn bằng state selection

Chạy toàn bộ project có thể vượt ngân sách khi số model tăng. State selection so manifest hiện tại với một manifest tham chiếu để chọn các tài nguyên thay đổi và phạm vi phụ thuộc. Đây là tối ưu phạm vi kiểm chứng, không phải cơ chế tự chứng minh dữ liệu không thay đổi.

Mẫu lệnh mở rộng, **không áp dụng trực tiếp cho database service rỗng của lab**:

```bash
dbt ls --project-dir . --profiles-dir ci --target ci \
  --select 'state:modified+' --state state/baseline \
  --target-path target/candidate_inventory

dbt build --project-dir . --profiles-dir ci --target ci \
  --select 'state:modified+' --state state/baseline \
  --defer --target-path target/candidate_build
```

Dấu cộng sau selector mở rộng xuống downstream; không tự dựng toàn bộ ancestors. Các parent không được chọn cần tồn tại hoặc được giải quyết qua cơ chế như defer. Trước khi chạy, liệt kê đầy đủ tài nguyên, test, nguồn và materialization bị kéo vào.

Baseline cần có manifest từ revision và môi trường được định danh. Với mục tiêu defer, relation trong manifest còn phải phản ánh trạng thái đã áp dụng có thể đọc; một manifest từ parse chỉ mô tả mã không chứng minh relation đó đã được xây thành công. Nếu production đang triển khai một phần revision, cần biết artifact nào phản ánh phần nào.

Đặt baseline ở thư mục riêng, khác target-path của candidate. dbt ghi manifest khi phân tích; dùng cùng đường dẫn cho --state và --target-path có thể ghi đè chính bằng chứng đang cần để so sánh. Xem [State comparison caveats](https://docs.getdbt.com/reference/node-selection/state-comparison-caveats).

Khi baseline thiếu, sai phiên bản hoặc không tương thích, policy cần dừng với lỗi rõ hoặc chuyển sang một lần dựng đầy đủ trong môi trường phù hợp. Không dùng manifest rỗng để làm “không có thay đổi”. Cache miss là trạng thái của cơ chế so sánh, không phải dữ kiện model đã được kiểm tra.

Thay đổi vars, môi trường, nguồn hoặc bảng vật lý có thể làm kết quả khác dù một model không được selector đánh dấu theo cách bạn dự đoán. Macro dùng chung cũng có thể mở rộng ảnh hưởng hơn diff tệp SQL trực tiếp. Vì vậy, reviewer cần xem danh sách được chọn và bổ sung full build/kiểm tra riêng cho các thay đổi có ảnh hưởng rộng.

Một trường hợp chỉ thêm data test cũng cần được thực hiện dù model không đổi. Kiểm tra thử policy với PR đổi SQL, PR đổi macro, PR chỉ thêm test, PR đổi contract và PR đổi cấu hình nguồn; đừng chỉ xác minh một đường đổi model thuận lợi rồi gọi Slim CI hoàn tất.

## 15. Defer là định tuyến ref, không sao chép dữ liệu

Với defer, ref tới một node không được chọn có thể được giải quyết qua manifest tham chiếu thay vì dựng parent trong schema CI. Theo cơ chế thông thường, sự tồn tại relation ở target hiện tại và cờ favor-state ảnh hưởng cách lựa chọn; ephemeral không được defer thành relation vật lý riêng. Xem [Defer](https://docs.getdbt.com/reference/node-selection/defer).

Các hệ quả cần giải thích cho reviewer:

| Quan sát | Điều có thể xảy ra |
|---|---|
| CI ghi vào schema riêng | Parent không được dựng vẫn có thể được đọc từ một môi trường khác |
| Schema CI còn relation cũ | Ref có thể dùng bản cũ đó thay baseline như người vận hành mong đợi |
| Có favor-state | Thay đổi ưu tiên ref cho node không được chọn; không làm mọi node đọc baseline |
| Relationship test có hai parent | Có thể đối chiếu một parent CI và một parent từ baseline |
| Manifest chỉ được tải về | Không có dữ liệu parent được copy theo manifest |

Ví dụ CI chỉ dựng fact mới từ một dimension baseline toàn bộ dữ liệu, nhưng một source con bị giảm phạm vi theo tenant. Relationship có thể pass hoặc fail theo một cách khác với môi trường mọi bảng cùng phạm vi. Phải thiết kế fixture/sampling nhất quán, không loại relationship test hàng loạt để che việc trộn dữ liệu.

Defer không định tuyến tùy ý mọi source khai báo sang baseline. Mapping source, quyền đọc và lịch nạp vẫn cần quản lý. Một database PostgreSQL service mới không đọc được relation production ở máy chủ khác chỉ nhờ có manifest; các quyền và khả năng truy vấn chéo môi trường thực tế còn phải được đáp ứng.

Baseline dùng cho so sánh logic và baseline dùng để giải quyết ref có thể là hai trạng thái khác nhau theo thiết kế. Khi dùng các cơ chế đó, ghi cả hai revision/môi trường và lý do. Không gọi chung một chữ state nếu người đọc không biết đang so mã nào và đọc dữ liệu nào.

Nếu cần thử candidate trên dữ liệu được đóng băng, defer tới production đang đổi liên tục chưa tạo được điều đó. Có thể cần fixture, snapshot/clone được hỗ trợ hoặc một bộ dữ liệu kiểm thử được quản lý riêng. Việc chọn giải pháp phụ thuộc nền tảng, quyền và độ đại diện cần thiết.

## 16. Những đường thực thi CI fixture chưa bao phủ

### Incremental

Một schema mới chủ yếu đi qua đường tạo đầu; nó không tự kiểm tra cập nhật vào bảng có dữ liệu. Khi sửa incremental, cần các bước giữ trạng thái có chủ đích: khởi tạo, thêm/sửa, dữ liệu đến muộn, chạy lại và đối soát. Unit override is_incremental có thể kiểm tra tập dòng model trả về, nhưng chưa tự chứng minh thao tác merge/insert của engine tạo trạng thái cuối đúng.

Cũng phải kiểm tra unique_key, phạm vi watermark và thay đổi nguồn tham chiếu. Một full refresh trong CI có thể cho tổng đúng trong khi đường cập nhật thường bỏ dữ liệu cũ; đừng dùng nó làm phép thử duy nhất cho incremental.

### Snapshot và lịch sử

Thay đổi snapshot cần kiểm tra tiến trình phiên bản qua nhiều lần chụp, khóa, marker và hard-delete policy ở schema thử riêng. Không dùng snapshot production làm bảng thử PR; lịch sử có thể không còn trong current-state để dựng lại nếu đã bị làm sai.

### Contract và adapter

Một model có contract trên PostgreSQL có thể giữ tên/kiểu nhưng có constraint khác enforcement khi chạy ở một warehouse hoặc lakehouse khác. Nếu production dùng Spark/Databricks/BigQuery/Snowflake, fixture PostgreSQL chưa thay thế việc kiểm chứng adapter đích, SQL dialect, quyền và materialization đó.

### Nguồn thật, độ mới và dữ liệu lớn

Lab không kiểm tra source freshness, lô đầy đủ, độ trễ hay tải production. dbt build không tự làm phép đo source freshness của nhánh bài; khi cần, thêm tác vụ nguồn đúng môi trường và đọc artifact tương ứng. Không kiểm tra freshness trên một fixture vừa được tạo rồi xem đó là bằng chứng pipeline ingest thật hoạt động.

Một mẫu dữ liệu nhỏ có thể giúp phát hiện logic nhưng chưa đo hiệu năng đại diện. Các thay đổi join/window lớn cần kiểm tra grain/cardinality, kế hoạch, dữ liệu quét và ngân sách thích hợp. Chạy EXPLAIN ANALYZE cũng có thực thi query; môi trường đo cần phù hợp.

### Hooks và thay đổi workflow

Hook/macro có thể thêm DDL/DML hoặc truy vấn phụ trợ ngoài SELECT model. Review cần xem quyền và đường thực thi của chúng. Thay workflow cũng là thay logic kiểm chứng; nếu PR xóa gate artifact hoặc thay selector thành rỗng, reviewer phải coi đó là thay đổi phạm vi bảo đảm.

CI càng có nhiều quyền hoặc dữ liệu thật, việc hiểu code chạy trong runner càng quan trọng. Không mở rộng credential chỉ vì một PR không chạy được với fixture; xác định loại kiểm tra còn thiếu và tạo ngữ cảnh được phép cho nó.

## 17. Bằng chứng cần hiển thị cho reviewer và người vận hành

Báo cáo PR nên dẫn tới kết quả có thể đọc, không dán toàn bộ log vào mô tả. Một phần mô tả thay đổi cho ví dụ:

```text
Model net chỉ tính các đơn paid và trừ refund từ gross trước khi tổng hợp.
Fixture có hai đơn paid và một pending: kỳ vọng 2 đơn, net 180.00.
Ca không có đơn paid kỳ vọng một dòng 0/0.

Phạm vi kiểm chứng: 2 unit test, dựng 2 model, 5 data test trên PostgreSQL lab.
Kết quả thực tế: điền sau khi có invocation tương ứng.
Giới hạn: chưa kiểm tra nguồn production, tải lớn hoặc backfill lịch sử.
```

Nội dung này mô tả hành vi và phép thử, không nhận đã thành công khi chưa có log. Một PR production cần bổ sung ảnh hưởng lịch sử/consumer và kế hoạch triển khai theo thay đổi thật; không chỉ đổi tên model trong mô tả lab.

Các trường nên giữ theo run:

| Nhóm | Bằng chứng |
|---|---|
| Revision | Mã checkout thực tế, head/base PR hoặc mã merge group nếu có |
| Môi trường | Core/adapter/Python, engine, image hoặc bộ gói đã giải quyết |
| Cấu hình | Profile, target, schema, biến không nhạy cảm và selector |
| Dữ liệu | Phiên bản fixture hoặc phạm vi nguồn/baseline được đọc |
| Phạm vi | Danh sách model/unit/data test đã chọn và kết quả thực sự có |
| Kết quả | Exit code, trạng thái node, actual/expected hoặc dòng vi phạm cần thiết |
| Giới hạn | Kiểm tra chưa chạy, trạng thái lịch sử/adapter/tải chưa bao phủ |

Run results của unit và build là hai artifact của hai invocation riêng. Không chờ tới cuối rồi chỉ upload một run_results.json ở thư mục target gốc nếu lệnh sau đã ghi lại kết quả. Tách đường dẫn như lab giúp giữ quan hệ với từng bước; metadata invocation và revision vẫn cần đối chiếu.

Dữ liệu vi phạm lưu bằng store_failures có thể chứa thông tin rộng hơn tên test. Trong môi trường thật, quyền đọc, retention và nội dung artifact cần phù hợp dữ liệu. Không upload profile chứa secret, dump biến môi trường hoặc toàn bộ raw data chỉ để chứng minh một test null.

Bảy ngày retention trong workflow là lựa chọn của lab. Một sự cố hoặc yêu cầu audit có thể cần thời hạn khác và nơi lưu phù hợp. Artifact hết hạn làm giới hạn khả năng xem lại; commit code đơn thuần không tái tạo dữ liệu production ở thời điểm cũ.

Khi CI lỗi, phân loại trước khi giao việc:

| Loại | Dấu hiệu | Việc tiếp theo |
|---|---|---|
| Logic/regression | Actual khác expected hoặc đối soát sai | Đọc fixture/hợp đồng và sửa SQL/test theo bằng chứng |
| Dữ liệu vi phạm | Test chạy được, trả null/trùng/mồ côi | Điều tra dữ liệu và model tạo ra nó |
| Cấu hình/chọn phạm vi | Thiếu profile, node không chọn, baseline sai | Sửa ngữ cảnh và kiểm tra discovery |
| Hạ tầng | DB chưa sẵn sàng, cài gói/mạng lỗi | Xác minh nguyên nhân; rerun có chủ đích khi phù hợp |
| Thiếu quyền/khả năng quan sát | Không đọc được relation/artifact bắt buộc | Bổ sung ngữ cảnh được phép, không kết luận dữ liệu pass |
| Bị hủy hoặc timeout | Không hoàn thành toàn bộ bước | Giữ trạng thái chưa đạt, kiểm tra tác động và chạy lại đúng revision |

Bước upload thành công chỉ chứng minh đã upload file, không chứng minh model/test đạt. Các job ghi summary hoặc notification cần giữ trạng thái lỗi của kiểm tra chính. Không dùng một job báo cáo xanh làm check bắt buộc thay cho job đã bị skipped hoặc cancelled.

Một retry sau khi code hoặc baseline đổi là một phép thử khác. Ghi đúng revision và phạm vi của nó; không ghép unit test từ commit A với data test commit B rồi báo một kết quả “toàn bộ pass” cho cả PR.

## 18. Bài tập review và thiết kế CI

### Bài A — Đọc hợp đồng trước khi đọc kết quả xanh

Một PR đổi net_amount từ tổng gross trừ refund sang tổng gross; filter paid giữ nguyên. Tác giả mô tả “tối ưu phép tổng hợp”.

1. Đây có phải thay đổi không có ảnh hưởng dữ liệu không?
2. Tính actual dự kiến cho fixture tích hợp và chỉ ra unit test nào phát hiện.
3. Có nên đổi expected thành actual mới chỉ vì CI đang đỏ không?
4. Nếu parse và compile đạt, điều gì vẫn chưa được chứng minh?
5. Reviewer cần hỏi thêm dữ kiện gì nếu tác giả nói đây là thay đổi định nghĩa chỉ số đã được nghiệp vụ chấp thuận?

### Bài B — Phạm vi rỗng và trạng thái chưa hoàn thành

Ba ca độc lập:

- Selector test bị gõ sai, command không chọn được unit test; result có mảng rỗng.
- Hai unit test chạy nhưng một bị skipped do một lỗi trước đó trong một luồng khác.
- Build có đủ bảy node, một data test warn, còn mọi node khác success/pass.

Hãy áp policy của lab và nêu vì sao từng ca không được gọi là “đủ hai unit và năm data test đạt”. Chỉ ra bước nào phát hiện và dữ kiện nào cần xem thêm.

### Bài C — State và baseline

Giả sử DAG là `stg_orders → int_orders → fct_net → mart_daily`, có relationship test tham chiếu fct_net cùng một dimension không đổi. PR sửa int_orders.

1. `state:modified+` có thể mở rộng xuống những model nào khi int_orders được đánh dấu thay đổi?
2. stg_orders có tự được dựng chỉ vì là parent không?
3. Defer làm gì nếu parent không được chọn và điều kiện dùng baseline được đáp ứng?
4. Vì sao manifest chỉ có từ parse chưa đủ chứng minh baseline relation đã tồn tại và đúng revision?
5. Vì sao --state cùng thư mục --target-path là một thiết kế cần tránh?
6. Nếu relationship đọc một parent ở CI và một parent ở baseline, cần xác nhận gì về dữ liệu?

### Bài D — Kiểm chứng đúng nhánh và đúng adapter

Một nhóm dùng PostgreSQL fixture CI, còn production chạy Databricks với model incremental. PR chỉ thay điều kiện lọc updated_at; một full build trên schema trống đạt.

Hãy nêu những kết luận hiện có thể đưa ra và các phép thử còn cần trước khi kết luận đường incremental production đúng. Xem xét ca đến muộn, chạy lại, trạng thái đích, provider/adapter và dữ liệu đầu vào. Không tự yêu cầu chạy production để làm phép thử; thiết kế vùng kiểm chứng phù hợp.

### Bài E — Workflow và merge

Workflow dbt-quality đã xanh cho revision X. Sau đó PR có revision Y sửa một macro dùng chung, nhưng người review chỉ xem artifact của X. Nhánh chính cũng vừa thay đổi.

1. Kết quả X có xác nhận Y không?
2. Cần xác định revision nào thật sự được checkout khi chạy pull_request?
3. Nếu có merge queue, trigger/check nào cần được xem xét thêm?
4. Vì sao chỉ bật workflow chưa có nghĩa nhánh đã bắt buộc nó trước merge?
5. Nếu Y xóa một data test để giữ nguyên tổng số tài nguyên mà gate mong đợi, kiểm tra đếm có phát hiện đầy đủ thay đổi phạm vi không?

### Bài F — Thực hành với biên bản

Trong repository lab riêng, tạo đầy đủ các tệp, chạy workflow đúng rồi tạo một thay đổi refund có lỗi như phần 12. Đọc actual/expected của unit, xác nhận build sau đó không chạy, giữ artifact và sửa lại đúng công thức. Chạy lại trên revision mới.

Ghi một biên bản phân biệt phiên bản tốt, phiên bản lỗi và phiên bản đã sửa. Mỗi kết luận phải có revision, môi trường, fixture, test và trạng thái thật. Nếu chưa có runner hoặc quyền dùng dịch vụ, hoàn thành phân tích tĩnh và kế hoạch; đánh dấu các bước chưa thực hiện. Không tạo log giả hoặc ghi một dự đoán là thành công đã quan sát.

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

Đây là thay đổi định nghĩa kết quả: net của hai đơn paid tăng từ 180.00 lên 200.00. Unit paid_refund_and_pending có expected 180.00 nên dự kiến fail; no_paid_orders vẫn có thể pass vì không có paid và coalesce còn nguyên. Parse/compile chưa chứng minh giá trị hợp đồng đúng.

Không đổi expected chỉ để pipeline xanh. Nếu nghiệp vụ thật sự đổi từ net sang gross, cần mô tả định nghĩa, tên/đơn vị chỉ số, consumer, lịch sử và việc chuyển đổi. Test mới phải có căn cứ độc lập theo định nghĩa đã duyệt, thay vì chỉ chép output implementation.

### Đối chiếu bài B

Mảng unit rỗng không đạt điều kiện length bằng 2. Một unit skipped cũng không có status pass, nên policy không chấp nhận. Build có warn không đáp ứng điều kiện mọi status success/pass của lab, dù exit code command có thể không biểu diễn WARN như lỗi chặn theo một cấu hình khác.

Cần xem selector/discovery cho ca rỗng, nguyên nhân skip cho ca chưa chạy và quy tắc/threshold tạo warn cho ca cuối. Chính sách thật có thể cho phép một số cảnh báo có quản lý, nhưng phải công bố phạm vi đó; không gọi chúng là mọi test đã đạt.

### Đối chiếu bài C

Int_orders cùng downstream fct_net/mart_daily có thể được chọn theo đồ thị khi int_orders modified. Dấu cộng sau không tự thêm stg_orders là ancestor. Parent chưa được chọn cần có relation phù hợp hoặc được defer theo điều kiện của nó.

Defer dùng tên/vị trí từ manifest tham chiếu cho các ref đủ điều kiện, không copy dữ liệu. Một manifest parse mô tả tài nguyên nhưng chưa chứng minh đường build đã hoàn thành ở baseline. Tách thư mục state với output để manifest candidate không ghi lại baseline trước khi so.

Relationship nhiều parent cần các tập khóa/phạm vi/thời điểm tương thích. Một CI sample và dimension baseline có thể tạo những đặc điểm khác dữ liệu full hoặc che một vấn đề; đánh giá expected và mục tiêu test trước khi chấp nhận kết quả.

### Đối chiếu bài D

Kết quả hiện có là mã và fixture đã qua các kiểm tra được chạy trên PostgreSQL theo đường tạo đầu. Chưa chứng minh dialect, adapter/provider, constraint, merge/update và quyền ở Databricks production.

Cần kiểm tra logic incremental với đầu vào và trạng thái đích đại diện, chạy ít nhất đường khởi tạo/cập nhật/chạy lại và ca tới muộn cần thiết; đối chiếu trạng thái cuối theo hợp đồng. Thực hiện trong môi trường thử được cấp trên nền tảng phù hợp. Unit test tập dòng được chọn và một lần full build chưa thay phép thử thao tác cập nhật của engine.

### Đối chiếu bài E

X không xác nhận Y. Ghi checkout HEAD thực tế cùng head/base và trạng thái tích hợp tương ứng; pull_request có thể thử merge commit tạm. Merge queue có event merge_group cần được workflow/check đáp ứng nếu tổ chức sử dụng.

Nhánh cần ruleset/branch protection yêu cầu check và review thích hợp; workflow tồn tại không tự là điều kiện merge. Đếm node phát hiện nhiều trường hợp rỗng/thiếu nhưng chưa kiểm tra danh tính mọi test. Review diff của YAML/workflow và đối chiếu danh sách bắt buộc giúp phát hiện một test quan trọng bị thay thế bằng một test khác.

### Đối chiếu bài F

Một bản ghi có ích nêu revision tốt trả 2/180.00 theo fixture; revision lỗi có actual 200.00 ở ca refund và làm unit step fail; revision sửa được kiểm tra lại bằng invocation mới. Chỉ điền các trạng thái đó nếu đã có bằng chứng thật.

Không dùng một lần upload artifact thành công hoặc kết quả cũ của bản tốt để kết luận bản sửa đạt. Khi chưa thực thi, vẫn có thể bàn giao phân tích và cấu trúc CI rõ ràng, nhưng phải giữ trạng thái chưa kiểm chứng runner/database.

## 20. Tiêu chí bàn giao review và CI dbt

Một tích hợp review/CI có thể được bàn giao khi người nhận biết được:

- Hành vi dữ liệu nào thay đổi, ai dùng đầu ra và yêu cầu nào được giữ.
- Revision nào được thử, với runtime/adapter/engine, dữ liệu và target nào.
- Unit/data test, model và kiểm tra bổ sung nào thực sự chạy, gồm cách phát hiện không chọn tài nguyên.
- Baseline/state/defer nào được dùng và nguồn/đích có thực sự phù hợp phạm vi kiểm chứng không.
- Check bắt buộc, cách xử lý warn/skip/error và bằng chứng cho reviewer được quản lý thế nào.
- Các bước triển khai, backfill, khôi phục và kiểm chứng phục vụ nào còn cần sau merge.

Workflow lab kiểm chứng logic paid/refund, xử lý trường hợp không có paid và ràng buộc trên fixture ở PostgreSQL tạm. Nó là một kết quả có phạm vi rõ để reviewer sử dụng. Khi mở rộng sang warehouse hoặc lakehouse thật, bổ sung bằng chứng cho nguồn, trạng thái lịch sử, adapter và quá trình công bố thay vì mở rộng ý nghĩa của một dấu kiểm CI xanh.