# Tổ chức quyền truy cập và thông tin kết nối an toàn

## 1. Một kết nối chạy được chưa phải một cấu hình phù hợp

Một dự án dbt có thể chạy thành công nhưng vẫn có vấn đề nghiêm trọng về tổ chức quyền: mọi lập trình viên dùng chung tài khoản production, CI đọc được bí mật triển khai, hoặc mật khẩu nằm trong repository để người mới “cài nhanh”. Khi đó, chỉ một câu SQL nhầm schema hoặc một lần lộ log cũng có thể ảnh hưởng nhiều dữ liệu hơn phạm vi công việc cần thiết.

Trong một nền tảng dữ liệu, dbt thường đọc dữ liệu đã được nạp vào kho hoặc lakehouse, tạo các bảng/view biến đổi và cấp quyền đọc cho một số đầu ra. Những khả năng này cần được phân tách rõ:

- **Danh tính:** ai hoặc workload nào đang kết nối?
- **Xác thực:** bằng chứng nào chứng minh danh tính đó?
- **Ủy quyền:** danh tính được làm gì trên tài nguyên nào?
- **Định tuyến:** kết nối tới host, database, catalog, schema và môi trường nào?
- **Ghi nhận:** làm sao xác định một thay đổi do người hay job nào tạo ra?

Bài học hướng đến việc tổ chức các thành phần đó để người phát triển làm được việc trong vùng được giao, CI kiểm tra mã mà không mang quyền triển khai production, và job production có một danh tính vận hành có thể theo dõi, luân chuyển bí mật và thu hồi.

Các ví dụ dùng PostgreSQL và cấu hình dbt chạy từ CLI. Với Snowflake, BigQuery, Databricks hoặc Spark, hình thức xác thực và hệ thống quyền khác nhau; các nguyên tắc về danh tính, ranh giới môi trường và vòng đời bí mật vẫn hữu ích, còn cú pháp phải theo adapter/nền tảng thực tế.

Bài này là hướng dẫn tự chứa. Mọi tên tài khoản và schema đều là ví dụ; không có mật khẩu, token hoặc thông tin kết nối thật được cung cấp.

## 2. Tách bốn lớp của một kết nối

### 2.1. Cấu hình địa chỉ không đồng nghĩa bí mật xác thực

Một cấu hình kết nối thường có:

| Nhóm | Ví dụ | Cách quản lý |
|---|---|---|
| Đích kết nối | Host, port, database | Cấu hình môi trường; hạn chế công bố nếu tiết lộ cấu trúc nội bộ |
| Danh tính | Username, service account, role | Gắn với người/workload và phạm vi trách nhiệm |
| Bí mật | Password, access token, private key | Kho bí mật hoặc cơ chế cấp danh tính phù hợp |
| Tham số thực thi | Schema đầu ra, threads, timeout | Cấu hình được kiểm soát và kiểm tra theo môi trường |
| Tin cậy đường truyền | CA certificate, chế độ TLS | Cấu hình theo chính sách hạ tầng và adapter |

Không phải mọi giá trị cấu hình đều có cùng mức nhạy cảm. Tuy nhiên việc một trường không phải mật khẩu không có nghĩa có thể đưa toàn bộ cấu hình môi trường vào log công khai.

Một private key là bí mật; chứng chỉ CA dùng xác minh máy chủ thường là tài liệu tin cậy có thể phân phối theo chính sách. Không đánh đồng hai loại file chỉ vì chúng đều có phần mở rộng liên quan chứng chỉ.

### 2.2. Authentication khác authorization

Một password đúng có thể giúp đăng nhập nhưng tài khoản vẫn không có quyền đọc source. Ngược lại, một role có đủ quyền nhưng token hết hạn thì không thể mở phiên kết nối mới.

Các lỗi thuộc hai nhóm cần xử lý khác nhau:

- Xác thực thất bại: kiểm tra phương thức đăng nhập, danh tính, thời hạn token, bí mật và cấu hình kết nối.
- Quyền truy cập thất bại: kiểm tra quyền có hiệu lực của phiên và tài nguyên cụ thể.

Không giải quyết mọi lỗi bằng việc cấp một tài khoản quản trị. Cách đó làm mất ranh giới cần kiểm tra và che nguyên nhân thật.

### 2.3. Target là lựa chọn cấu hình, không phải hàng rào quyền

Trong dbt, target chứa thông tin của kết nối đang hoạt động. Tên `dev`, `ci` hoặc `prod` giúp lựa chọn cấu hình, nhưng tên gọi tự nó không làm tài khoản bị giới hạn. [Tài liệu biến target](https://docs.getdbt.com/reference/dbt-jinja-functions/target).

Nếu một target tên dev dùng cùng tài khoản có quyền ghi production, việc đổi tên target không bảo vệ production. Phải giới hạn quyền ở hệ quản trị/nền tảng dữ liệu và giới hạn nơi bí mật production được cấp.

Tương tự, `--select`, tag hoặc một điều kiện Jinja theo `target.name` không phải cơ chế kiểm soát quyền. Mã dự án có thể thay đổi; quyền của danh tính kết nối mới là ranh giới mà database thực thi.

### 2.4. Quản lý dbt và quản lý warehouse là hai mặt khác nhau

Một người có quyền sửa job trong công cụ điều phối chưa chắc nên có quyền đọc bí mật warehouse. Một người có quyền chạy SQL trong warehouse cũng chưa chắc nên được đổi cấu hình job production.

Cần thiết kế đồng thời:

- Ai chỉnh sửa mã và cấu hình job?
- Ai có quyền yêu cầu/cấp bí mật?
- Workload nào nhận được bí mật khi chạy?
- Danh tính đó có quyền gì trong warehouse?
- Ai xem log, artifact và kết quả dữ liệu?

Không thể đánh giá an toàn chỉ bằng bảng quyền của một ứng dụng nếu đường truy cập qua CI, máy phát triển hoặc hệ thống quản lý bí mật vẫn dùng chung quyền rộng.

## 3. Tình huống mẫu: ba danh tính, ba vùng ghi

### 3.1. Tài nguyên và điều kiện

Giả sử một kho PostgreSQL có database `analytics_lab` và các schema:

| Schema | Mục đích |
|---|---|
| `raw_safe` | Chứa hai view đầu vào đã được xét duyệt cho dự án dbt |
| `raw_private` | Dữ liệu gốc có trường nhạy cảm, không cấp trực tiếp cho các danh tính dbt của bài |
| `dbt_mai` | Vùng phát triển riêng của Mai |
| `dbt_ci_418` | Vùng kiểm thử dành riêng cho lượt CI số 418 |
| `analytics_prod` | Vùng model production do job triển khai quản lý |

Hai view được phép đọc là `raw_safe.orders` và `raw_safe.customers`. Trong tình huống, nhóm quản trị nguồn đã thiết kế và kiểm tra rằng chúng chỉ cung cấp cột/hàng được dự án này phép sử dụng. Bài không suy rằng chỉ đặt tên “safe” cho schema là đã xử lý dữ liệu nhạy cảm.

View có thể được thiết kế với các cơ chế quyền và chính sách khác nhau. Người quản trị phải kiểm tra hành vi thực tế của view, quyền chủ sở hữu, row-level security nếu có và phiên bản PostgreSQL; cấp quyền SELECT lên một view là quyết định cho phép đọc dữ liệu mà view công bố.

Tất cả schema đầu ra trong bài được một bước provisioning đáng tin cậy tạo sẵn. dbt runtime không cần quyền tạo schema bất kỳ trong database. Không có custom schema bổ sung, stored procedure có quyền đặc biệt hoặc hook quản trị trong chuỗi model minh họa.

### 3.2. Các danh tính

| Danh tính | Loại | Mục tiêu |
|---|---|---|
| `dbt_dev_mai` | Danh tính phát triển cá nhân | Đọc đầu vào được phép, xây model trong `dbt_mai` |
| `dbt_ci_418` | Danh tính workload của một lượt CI | Đọc đầu vào được phép, xây model trong `dbt_ci_418` |
| `svc_dbt_prod` | Danh tính workload triển khai | Đọc đầu vào được phép, quản lý model trong `analytics_prod` |
| `bi_reader` | Role tiêu thụ đầu ra | Đọc các đầu ra production được cấp, không xây model |
| `r_dbt_inputs` | Role nhóm không đăng nhập | Gom các quyền đọc hai view đầu vào |

Trong thực tế có thể dùng identity federation, token ngắn hạn hoặc cơ chế service account do nền tảng hỗ trợ. Bài dùng tên role PostgreSQL để làm rõ mô hình; việc tạo/cấp phương thức xác thực thuộc quy trình quản trị, không nằm trong model SQL.

Danh tính CI riêng từng lượt là một phương án minh họa. Nếu tổ chức dùng một danh tính CI dùng chung theo môi trường, cần thêm cách giới hạn schema từng job, chống nhầm lượt và thu hồi/dọn dẹp có kiểm soát. Chỉ đổi tên schema không tự làm hai job có quyền tách biệt khi tài khoản vẫn ghi được cả hai vùng.

### 3.3. Ma trận quyền mong muốn

| Khả năng | Dev Mai | CI 418 | Production | BI |
|---|---|---|---|---|
| Đọc hai view `raw_safe` | Có | Có | Có | Không cấp qua mô hình này |
| Sửa/xóa dữ liệu `raw_safe` | Không | Không | Không | Không |
| Đọc trực tiếp `raw_private` | Không | Không | Không | Không |
| Tạo/thay model trong `dbt_mai` | Có | Không | Không | Không |
| Tạo/thay model trong `dbt_ci_418` | Không | Có | Không | Không |
| Tạo/thay model trong `analytics_prod` | Không | Không | Có | Không |
| Đọc mart production được cấp | Theo chính sách riêng | Theo chính sách riêng | Có | Có |
| Tạo role hoặc cấp quyền quản trị | Không | Không | Không | Không |

Ma trận là yêu cầu cần kiểm chứng, không phải kết quả tự sinh khi điền username vào profile.

“Có quyền quản lý model production” đòi hỏi job production có thể thay đổi hoặc tái tạo các đối tượng do nó quản lý. Vì thế chính danh tính production cần được cấp bí mật và chạy mã qua một đường triển khai tin cậy, thay vì phát cho mọi máy cá nhân.

## 4. Tổ chức profile mà không ghi bí mật vào mã nguồn

### 4.1. Liên kết dbt_project.yml với profile

Một phần cấu hình dự án:

```yaml
name: retail_analytics
version: '1.0.0'
config-version: 2
profile: retail_analytics
model-paths: ['models']
```

Giá trị `profile` trỏ đến tên profile tương ứng trong `profiles.yml`. Với dbt CLI local, profile chứa cấu hình kết nối/target; dbt platform có thể quản lý kết nối và credentials trong môi trường thay vì yêu cầu người dùng tạo file local. [Tài liệu profiles.yml](https://docs.getdbt.com/docs/local/profiles.yml).

File có thể chứa **tham chiếu** tới bí mật qua biến môi trường, không cần chứa giá trị bí mật trực tiếp. Một template sạch có thể quản lý cùng mã theo quy ước của nhóm, còn profile runtime, file bí mật và giá trị được cấp phải nằm ở vị trí được bảo vệ.

Không mặc định mọi phiên bản dbt tìm profile theo cùng thứ tự. Khi cần tránh nhầm profile của project khác, dùng `--profiles-dir` tường minh và kiểm tra phiên bản đang chạy.

### 4.2. Profile local chỉ có target dev

Ví dụ `profiles.yml` dành cho máy phát triển:

```yaml
retail_analytics:
  target: dev
  outputs:
    dev:
      type: postgres
      host: "{{ env_var('DBT_PG_HOST') }}"
      port: "{{ env_var('DBT_PG_PORT', '5432') | int }}"
      dbname: "{{ env_var('DBT_PG_DATABASE') }}"
      user: "{{ env_var('DBT_PG_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_PG_PASSWORD') }}"
      schema: "{{ env_var('DBT_PG_SCHEMA') }}"
      threads: 2
      connect_timeout: 10
      sslmode: verify-full
      sslrootcert: "{{ env_var('DBT_PG_SSLROOTCERT') }}"
```

Các giá trị không bí mật dự kiến trong tình huống:

| Biến | Giá trị/ý nghĩa dự kiến |
|---|---|
| `DBT_PG_HOST` | Tên DNS máy chủ được quản trị cung cấp, khớp chứng chỉ |
| `DBT_PG_PORT` | `5432` nếu môi trường dùng cổng này |
| `DBT_PG_DATABASE` | `analytics_lab` |
| `DBT_PG_USER` | `dbt_dev_mai` |
| `DBT_PG_SCHEMA` | `dbt_mai` |
| `DBT_PG_SSLROOTCERT` | Đường dẫn file CA được tin cậy |
| `DBT_ENV_SECRET_PG_PASSWORD` | Giá trị được cấp qua cơ chế bí mật, không in ra |

Không có giá trị mặc định cho password, user, database hoặc schema. Thiếu biến bắt buộc phải được xử lý như cấu hình chưa đủ, thay vì rơi về một tài khoản dùng chung. Port mặc định 5432 là tham số không bí mật và vẫn phải phù hợp hạ tầng thực tế.

Chuỗi Jinja được đặt trong dấu nháy YAML; port được ép sang số vì biến môi trường là chuỗi. Các trường `dbname`, `schema`, TLS và timeout phải tương thích với phiên bản dbt-postgres đang dùng. [Cấu hình adapter PostgreSQL](https://docs.getdbt.com/docs/local/connect-data-platform/postgres-setup).

Profile trên chỉ có dev. Bí mật production không cần có trên máy Mai để chạy phát triển. Nếu Mai thay `DBT_PG_SCHEMA` thành `analytics_prod`, danh tính dev vẫn phải bị database từ chối quyền ghi vào schema đó.

### 4.3. Tạo profile runtime riêng cho CI và production

CI dùng cùng kiểu template nhưng chỉ có target `ci`, với:

```text
user   = dbt_ci_418
schema = dbt_ci_418
database = analytics_lab
```

Job triển khai dùng profile runtime riêng chỉ có target `prod`, với:

```text
user   = svc_dbt_prod
schema = analytics_prod
database = analytics_lab
```

Các giá trị bí mật được cấp cho job đúng môi trường từ kho bí mật hoặc hệ thống danh tính; không lấy password trên máy Mai để dùng lại cho CI.

Việc chỉ đưa target phù hợp vào profile runtime giúp giảm nhầm lẫn cấu hình. Tuy nhiên quyền thực tế vẫn phải được giới hạn ở database: ai có bí mật production và danh tính production thì có khả năng tương ứng, dù target được đặt tên gì.

### 4.4. Cách gọi rõ profile và target

Giả sử quy trình đã chuẩn bị thư mục runtime chứa profile local đúng:

```bash
dbt debug --profiles-dir "./work/runtime-dbt-dev" --target dev
dbt build --profiles-dir "./work/runtime-dbt-dev" --target dev --select "+mart_order_summary"
```

`mart_order_summary` là model đầu ra của dự án thực hành. Thư mục trong ví dụ phải được chuẩn bị hợp lệ trước khi chạy; câu lệnh không tự cấp credentials hoặc tạo quyền trong database.

Không đưa password vào đối số dòng lệnh hay thêm một câu lệnh in toàn bộ biến môi trường để “xem cho chắc”. Đường truyền từ kho bí mật đến tiến trình phải bảo đảm log của shell/runner không ghi lại giá trị bí mật.

## 5. env_var và tiền tố bí mật: đúng chức năng, đúng giới hạn

### 5.1. Biến môi trường là kênh truyền cấu hình

`env_var()` đọc biến môi trường khi dbt xử lý cấu hình. Một biến môi trường không tự được mã hóa chỉ vì nó không nằm trong Git. Tiến trình, runner, người quản trị máy hoặc công cụ chẩn đoán có thể có cách tiếp cận môi trường theo quyền của họ.

Vì vậy phải xem cả nơi bí mật được lưu, ai được yêu cầu cấp, tiến trình nào nhận và thời gian tồn tại. Dùng kho bí mật nhưng cho mọi workflow đọc toàn bộ secret vẫn giữ một phạm vi truy cập rộng.

### 5.2. DBT_ENV_SECRET_ giúp hạn chế lộ trong dbt

Với dbt CLI theo cơ chế được mô tả trong tài liệu, biến có tiền tố `DBT_ENV_SECRET_` có thể được dùng tại các ngữ cảnh credentials phù hợp như `profiles.yml`; dbt hạn chế sử dụng chúng trong model SQL và có cơ chế che giá trị trong log dbt. Không áp dụng filter hoặc ghép nhiều secret vào một trường nếu cơ chế này không hỗ trợ. [Tài liệu env_var và secret](https://docs.getdbt.com/reference/dbt-jinja-functions/env_var).

Password mẫu dùng trực tiếp:

```yaml
password: "{{ env_var('DBT_ENV_SECRET_PG_PASSWORD') }}"
```

Không đưa nó vào model:

```sql
-- Không dùng mật khẩu làm một cột dữ liệu.
select '{{ env_var("DBT_ENV_SECRET_PG_PASSWORD") }}' as credential
```

Đoạn trên là ví dụ cần tránh, không phải một model để chạy.

Che log của dbt không bảo đảm mọi công cụ bên ngoài sẽ che cùng giá trị. Shell có thể echo câu lệnh, plugin có thể ghi log riêng, hoặc một người chụp màn hình cấu hình thô. Không kiểm tra masking bằng cách cố tình in secret thật.

### 5.3. Không đặt secret vào metadata hoặc biến nghiệp vụ

Tránh các vị trí có thể đưa bí mật ra ngoài ngữ cảnh xác thực:

- `vars` truyền vào model SQL.
- Mô tả YAML, comment SQL hoặc tên model.
- Tags, query tags, metadata tùy chỉnh hoặc tên schema.
- Lệnh `log()`, thông báo lỗi tự tạo hoặc nội dung tài liệu.
- Fixture, seed, notebook và ticket hỗ trợ.

Đặc biệt, các biến được thiết kế để đưa vào metadata/artifact không phù hợp làm nơi chứa credential. Không đổi một password thành “metadata vận hành” chỉ để nó tiện đi theo manifest.

### 5.4. File .env và template không chứa giá trị thật

Hành vi tự đọc `.env` phụ thuộc phiên bản và cách chạy dbt. Nếu dùng file này trong local, phải xem nó như nơi có thể chứa bí mật: hạn chế quyền file, tránh Git/đồng bộ công khai và không đưa vào image hoặc artifact. Không mặc định mọi phiên bản đều nạp nó theo cùng cách.

Một template ví dụ chỉ ghi tên biến cần cấp; không ghi một password “mẫu” mà mọi người có thể dùng thật. Với CI/production, ưu tiên cơ chế cấp biến hoặc file bí mật của runner thay vì commit `.env` có credential.

Quy tắc bỏ qua Git có thể gồm:

```gitignore
# File runtime có thể chứa cấu hình cá nhân hoặc bí mật
profiles.yml
.env
.env.*
!.env.example
*.key

# Log/artifact local theo chính sách của dự án
logs/
target/
```

Chỉ dùng ngoại lệ khi `.env.example` thật sự không chứa bí mật. Ignore không gỡ file đã được Git theo dõi và không thu hồi credential đã bị lộ; các bước đó cần xử lý riêng.

## 6. Cấp quyền theo công việc, không theo tên công cụ

### 6.1. dbt thực sự cần thực hiện thao tác nào?

Một runtime dbt thường cần đọc đầu vào và tạo/thay đổi một số đối tượng trong vùng đầu ra. Tập quyền cụ thể phụ thuộc adapter, materialization và tính năng dùng:

| Công việc | Những quyền/điều kiện cần xem xét |
|---|---|
| Đọc source | Kết nối database, truy cập schema và SELECT đối tượng được phép |
| Tạo table/view | Khả năng tạo đối tượng trong schema đầu ra |
| Thay hoặc đổi tên đối tượng | Quyền sở hữu/khả năng tương ứng theo hệ quản trị |
| Incremental | Các quyền đọc/ghi, DDL hoặc staging mà chiến lược thực tế sử dụng |
| Seed | Tạo hoặc nạp bảng trong vùng được giao |
| Snapshot | Đọc nguồn và duy trì dữ liệu lịch sử trong vùng snapshot |
| Data tests thông thường | Đọc các đối tượng được kiểm tra |
| Test lưu dòng lỗi | Có thể cần vùng ghi và quyền bổ sung để lưu kết quả |
| Grants cho người đọc | Runtime phải có quyền áp dụng grants trên đầu ra liên quan |

Không cấp tất cả quyền quản trị “vì dbt cần tạo bảng”. Hãy kiểm tra các câu lệnh adapter thực thi trong một môi trường thử nghiệm và mở đúng quyền cho công việc đã được chấp thuận.

Ngược lại, cũng không mô tả runtime dbt như một tài khoản chỉ đọc nếu nó có nhiệm vụ xây model table hoặc incremental. Giảm quyền phải giữ đủ khả năng hoàn thành công việc được giao.

### 6.2. CONNECT, USAGE, SELECT và CREATE là các lớp khác nhau

Trong PostgreSQL:

- `CONNECT` là quyền kết nối database, còn việc mở phiên vẫn chịu xác thực và chính sách kết nối.
- `USAGE` trên schema cho phép truy cập các tên đối tượng trong schema theo các quyền tương ứng.
- `SELECT` là quyền đọc đối tượng/cột được cấp.
- `CREATE` trên schema liên quan khả năng tạo đối tượng trong schema.
- Quyền sửa định nghĩa hoặc hủy đối tượng còn gắn với chủ sở hữu; SELECT hay CREATE đơn thuần không biến một role thành owner của bảng người khác.

Vì thế “đã GRANT SELECT mà vẫn báo permission denied for schema” không nhất thiết là lỗi mật khẩu. Tương tự, quyền tạo bảng mới không đủ để thay một view do tài khoản khác sở hữu. [Tài liệu quyền PostgreSQL](https://www.postgresql.org/docs/current/ddl-priv.html).

Cần biết **quyền có hiệu lực**, không chỉ một câu GRANT vừa chạy. Quyền có thể đến từ cấp trực tiếp, membership của role, PUBLIC và quyền sở hữu. Tài khoản quản trị hoặc role được thừa hưởng rộng có thể làm phép kiểm tra bằng mắt trở nên sai. [Tài liệu GRANT](https://www.postgresql.org/docs/current/sql-grant.html).

### 6.3. Provisioning mẫu do quản trị viên thực hiện

Đoạn sau dành cho quản trị viên trong môi trường học tập đã xác định, không phải hook dbt:

```sql
-- Các danh tính đăng nhập đã được tạo bằng quy trình quản trị:
-- dbt_dev_mai, dbt_ci_418, svc_dbt_prod.
-- bi_reader cũng đã tồn tại.
-- Hai view raw_safe.orders và raw_safe.customers đã tồn tại.

create role r_dbt_inputs nologin;

grant connect on database analytics_lab
to dbt_dev_mai, dbt_ci_418, svc_dbt_prod;

grant usage on schema raw_safe
to r_dbt_inputs;

grant select on raw_safe.orders, raw_safe.customers
to r_dbt_inputs;

grant r_dbt_inputs
to dbt_dev_mai, dbt_ci_418, svc_dbt_prod;

create schema dbt_mai authorization dbt_dev_mai;
create schema dbt_ci_418 authorization dbt_ci_418;
create schema analytics_prod authorization svc_dbt_prod;
```

Các câu `CREATE` giả định role nhóm và ba schema chưa tồn tại. Không chạy lại toàn bộ một cách mù quáng trên hệ thống đang dùng. Việc cấp membership phải tương thích với cấu hình kế thừa/SET ROLE của phiên bản PostgreSQL; trong fixture, ba danh tính được quản lý để nhận các quyền đọc của `r_dbt_inputs`.

Cấp role nhóm không bao gồm password. Role `r_dbt_inputs` không đăng nhập; mỗi danh tính đăng nhập có phương thức xác thực và vòng đời riêng.

Quyền owner của schema được dùng để quản lý vùng đã giao. Không cấp cho dev/CI membership của `svc_dbt_prod` hoặc role quản trị database. Các model tạo trong vùng của mình cần có ownership phù hợp để lần chạy sau có thể thay thế chúng.

Đoạn SQL này **không chứng minh toàn bộ ma trận từ chối đã đúng** nếu database có quyền từ trước. Người quản trị phải xét PUBLIC, role membership, owner và các quyền hiện hữu để đảm bảo không có đường cấp ngoài dự định. Nếu phát hiện quyền rộng, thay đổi phải được thực hiện có kiểm soát vì việc thu hồi có thể ảnh hưởng workload khác.

### 6.4. Không nhầm quyền tạo schema với quyền ghi trong schema đã có

Trong fixture, provisioning tạo sẵn `dbt_mai`, `dbt_ci_418` và `analytics_prod`. Runtime không cần `CREATE` trên database để tạo schema tùy ý.

Nếu một model dùng custom schema, dbt có thể tạo tên đầu ra khác với schema target. Theo cơ chế đặt tên mặc định, custom schema thường được nối với target schema, chẳng hạn `dbt_mai_finance`. Vì thế phải kiểm tra tên thực tế sinh ra và chuẩn bị đúng vùng/quyền. [Tài liệu custom schemas](https://docs.getdbt.com/docs/build/custom-schemas).

Không sửa macro sinh tên để mọi người đều ghi vào một schema finance chung chỉ nhằm né việc provisioning. Điều đó có thể làm mất tách biệt dev/CI/prod.

Fixture không dùng custom schema. Nếu muốn mở rộng, cần cập nhật danh sách schema được cấp, ownership, phần dọn dẹp và các kiểm tra từ chối trước khi coi cấu hình mới là hoàn tất.

### 6.5. Bảng mới và bảng hiện tại cần hai cách quản lý

`GRANT SELECT ON raw_safe.orders` chỉ áp dụng cho đối tượng đó. Nó không tự cấp quyền cho một view mới `raw_safe.refunds` được tạo sau.

Nếu nhóm chủ động coi toàn bộ đối tượng mới trong một schema chuyên dụng là đầu vào được phép, có thể quản lý default privileges theo creator. Ví dụ thay thế dưới đây chỉ phù hợp khi mọi đối tượng mới của creator đã được chấp thuận cho role đọc:

```sql
alter default privileges for role input_owner
in schema raw_safe
grant select on tables to r_dbt_inputs;
```

Cần hiểu ba điểm:

1. Lệnh áp dụng cho đối tượng tương lai do đúng creator role tạo trong phạm vi cấu hình.
2. Nó không sửa grants của các đối tượng đã tồn tại.
3. Default privileges của một role không tự được áp dụng cho mọi đối tượng do các role thành viên tạo dưới danh tính khác.

Nếu chỉ một số view được phép, tiếp tục cấp theo allowlist là lựa chọn phù hợp hơn việc tự mở mọi đối tượng mới. [Tài liệu ALTER DEFAULT PRIVILEGES](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html).

Đây là một phương án bổ sung có điều kiện, không nằm trong provisioning chính của fixture. Mục tiêu của ví dụ chính vẫn chỉ cho đọc hai view đã xét duyệt.

## 7. Cấp quyền đọc đầu ra cho người tiêu thụ

### 7.1. Runtime xây model và người đọc model có vai trò khác nhau

`svc_dbt_prod` xây mart; `bi_reader` đọc mart được cấp. BI không cần sở hữu model hay được nhận credential của runtime chỉ để xem báo cáo.

Một cấu hình theo model có thể là:

```yaml
version: 2

models:
  - name: mart_order_summary
    config:
      grants:
        select: ['bi_reader']
```

dbt có khả năng áp dụng grants trên một số tài nguyên đầu ra tùy adapter và materialization. Runtime phải có quyền thực hiện việc cấp; khai báo YAML không tự làm một tài khoản thiếu quyền trở thành quản trị viên. [Tài liệu grants của dbt](https://docs.getdbt.com/reference/resource-configs/grants).

Trong fixture, chỉ job production dùng cấu hình cấp cho BI trên mart được duyệt. Không tự áp cùng cấu hình BI cho mọi staging, bảng thử nghiệm hoặc output CI.

### 7.2. Quyền trên schema đầu ra vẫn phải được chuẩn bị

Với PostgreSQL, người tiêu thụ cần quyền phù hợp ở schema ngoài SELECT trên table/view. Quản trị viên có thể chuẩn bị:

```sql
grant usage on schema analytics_prod to bi_reader;
```

Sau khi mart được tạo và grants đã áp dụng, BI được đọc `analytics_prod.mart_order_summary` theo chính sách. Không mặc định BI được SELECT tất cả bảng trong schema chỉ vì có USAGE.

Nếu bảng/view bị thay thế trong quá trình build, phải kiểm tra grants của đối tượng sau build. Cách adapter xử lý grants và quyền của các đối tượng mới là một phần cần xác nhận trong môi trường sử dụng.

### 7.3. Model access, tag và grants không phải cùng một chức năng

Một mô tả `access: public` của model trong hệ thống governance dbt không tự có nghĩa mọi user database đều được SELECT. Tag `pii` cũng không tự bật masking. Cần phân biệt metadata của dự án với quyền đọc dữ liệu thật.

Tương tự, việc một dashboard không hiển thị bảng staging không chứng minh người dùng không có quyền truy vấn bảng đó qua công cụ khác.

Kiểm tra quyền bằng danh tính người tiêu thụ, trên Relation thực tế sau triển khai. Không chỉ xem cấu hình dự định trong repository.

## 8. Bảo vệ đường truyền và máy thực thi

### 8.1. TLS phải xác minh được đúng máy chủ

Profile mẫu dùng `sslmode: verify-full` và CA được quản trị cung cấp. Với PostgreSQL/libpq, chế độ này xác minh chuỗi chứng chỉ và tên máy chủ; cần host phù hợp với chứng chỉ và file CA hợp lệ. `require` không nên được coi là tương đương một yêu cầu xác minh đầy đủ danh tính máy chủ. [Tài liệu SSL/TLS PostgreSQL](https://www.postgresql.org/docs/current/libpq-ssl.html).

Nếu kiểm tra chứng chỉ thất bại, xử lý nguyên nhân như CA, hostname, chứng chỉ hết hạn hoặc cấu hình endpoint. Không biến việc tắt xác minh thành cấu hình chính thức chỉ để kết nối chạy qua.

Khi dùng một adapter khác, phải dùng tham số TLS của adapter đó. Không sao chép `sslmode` sang mọi loại profile.

### 8.2. Bí mật được cấp vào một tiến trình, mã của tiến trình đó phải được tin cậy

Mã dbt có thể chứa macro, hook và logic compile có truy vấn. Nếu một job đưa bí mật production vào tiến trình đang chạy mã chưa được tin cậy, giới hạn “chỉ định chạy dbt” không tự bảo vệ bí mật hoặc dữ liệu.

Trong CI:

- Mã từ thay đổi chưa được tin cậy không nhận credential production.
- Quyền lấy secret được gắn với workflow, môi trường và danh tính workload phù hợp.
- Runner dùng để kiểm thử được tách khỏi vùng triển khai có quyền cao hơn.
- Package và script mà job thực thi phải nằm trong phạm vi quản lý phụ thuộc của nhóm.

Không chỉ xét file SQL cuối cùng; các bước cài package, hook và script bao quanh có cùng ngữ cảnh credential của job nếu chúng chạy trong cùng môi trường.

### 8.3. Thông tin có thể đi vào nhiều nơi hơn Git

Bí mật có thể lộ qua:

| Nơi | Ví dụ hành vi cần tránh |
|---|---|
| Lịch sử terminal | Gõ password thật trực tiếp trong lệnh |
| Log CI | Echo biến môi trường hoặc bật shell tracing khi cấp secret |
| Artifact | Lưu toàn bộ runtime profile hoặc thư mục làm việc vào file đính kèm |
| Image/container layer | Copy file chứa password vào image để xóa ở layer sau |
| Ticket/chat | Dán nguyên cấu hình có giá trị thật để nhờ sửa lỗi |
| Dữ liệu warehouse | Dùng env_var chứa credential trong SQL hoặc metadata |
| Thiết bị cá nhân | Lưu private key ở thư mục chia sẻ rộng hoặc bản sao lưu không phù hợp |

Cơ chế che secret của một công cụ chỉ bao phủ phạm vi mà công cụ đó thực hiện. Thiết kế phải giảm việc sao chép và thời gian tồn tại của giá trị thật.

## 9. Vòng đời credential: cấp, dùng, thay và thu hồi

### 9.1. Bí mật cần có chủ sở hữu và mục đích

Một mục bí mật nên có metadata không chứa giá trị bí mật:

```text
Mục đích: kết nối workload dbt production
Danh tính: svc_dbt_prod
Môi trường: production
Người/nhóm quản lý: nhóm vận hành dữ liệu
Workload được nhận: job triển khai được chỉ định
Phạm vi: đọc hai view đầu vào, quản lý schema analytics_prod
Cách thay/thu hồi: quy trình được ghi nhận
Lần xác nhận hoạt động gần nhất: thời điểm thực tế
```

Không chỉ đặt tên “db-password” rồi không biết nó dùng cho job nào. Tên và metadata giúp thay/thu hồi có mục tiêu khi nhân sự, môi trường hoặc workload thay đổi.

### 9.2. Ưu tiên danh tính workload và thời hạn phù hợp

Nếu nền tảng và adapter hỗ trợ, có thể dùng danh tính workload hoặc token ngắn hạn thay cho password dài hạn lưu cố định. Phải xác nhận cơ chế thực tế: token dành cho ai, được cấp ở đâu, có quyền gì, hết hạn khi nào và job dài cần làm mới thế nào.

Không đặt token ngắn hạn vào một file cấu hình rồi coi việc tái sử dụng vô hạn là hợp lệ. Với password dài hạn, cần kiểm soát lưu trữ, cấp phát, thay định kỳ theo chính sách và thu hồi khi không còn dùng.

Quản lý bí mật cần bao gồm kiểm soát truy cập, audit, rotation và revocation, không chỉ một nơi cất giá trị. [Hướng dẫn quản lý secrets của OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

### 9.3. Một quy trình thay credential có thể kiểm tra

Một quy trình minh họa cho job production:

1. Xác định những workload dùng danh tính/credential cần thay.
2. Cấp credential hoặc phiên bản bí mật mới theo cơ chế nền tảng hỗ trợ.
3. Cập nhật tham chiếu ở môi trường triển khai được phép.
4. Mở một phiên kết nối mới và kiểm tra đúng danh tính, đích cùng quyền.
5. Chạy kiểm tra công việc đại diện trong phạm vi đã xác định.
6. Thu hồi credential cũ theo kế hoạch và xác nhận kết nối mới bằng credential cũ không còn được chấp nhận.
7. Ghi lại kết quả, thời điểm và người/workload thực hiện.

Khả năng song song hai credential phụ thuộc hệ thống xác thực. Một số hệ thống chỉ có một password hiệu lực cho một danh tính, nên phải lập kế hoạch chuyển đổi tương ứng thay vì giả định luôn có giai đoạn chồng lấp.

Thu hồi password hoặc token không luôn tự chấm dứt các phiên đã mở. Cần kiểm tra chính sách phiên và cơ chế hủy session của nền tảng nếu tình huống đòi hỏi dừng truy cập đang tồn tại.

### 9.4. Khi phát hiện credential đã bị lộ

Nếu một password thật từng xuất hiện trong commit hoặc log, chỉ xóa dòng đó khỏi file hiện tại không làm nó trở lại bí mật. Cần thu hồi/thay credential, hạn chế lan truyền, đánh giá nơi đã xuất hiện và kiểm tra truy cập liên quan.

Nếu cần làm sạch lịch sử repository hoặc artifact, thực hiện theo quy trình của nhóm sau khi xử lý khả năng dùng credential. Không xem một thao tác rewrite Git là thay thế cho revocation.

Báo cáo sự cố không dán lại giá trị bị lộ. Dùng mã nhận diện mục bí mật, danh tính, nơi lộ, thời gian và phạm vi liên quan.

## 10. Kiểm chứng kết nối và quyền mà không in bí mật

### 10.1. Xác nhận đích và danh tính của phiên

Sau khi kết nối bằng đúng profile/danh tính cần kiểm tra, có thể chạy truy vấn PostgreSQL chỉ trả metadata cần thiết:

```sql
select
    current_database() as database_name,
    session_user as login_identity,
    current_user as effective_identity,
    current_schema() as first_schema_in_search_path;
```

`session_user` thể hiện danh tính đăng nhập; `current_user` là ngữ cảnh thực thi hiện tại, có thể khác khi dùng SET ROLE hoặc một cơ chế thay đổi ngữ cảnh. `current_schema()` phản ánh search path, không phải một bằng chứng đầy đủ cho schema mà mọi model dbt sẽ tạo. Phải đối chiếu Relation đầu ra được dbt giải tên. [Các hàm thông tin phiên PostgreSQL](https://www.postgresql.org/docs/current/functions-info.html).

Với local dev của fixture, database phải là `analytics_lab`, danh tính đăng nhập phải là `dbt_dev_mai`. Nếu thấy `svc_dbt_prod`, dừng thực thi model và kiểm tra đường cấp cấu hình/credential trước.

Không chạy truy vấn in password, không dump cấu hình credential và không dùng giá trị bí mật làm một dấu nhận diện trong log. Tên role cùng database/schema là đủ để kiểm tra câu hỏi này theo quyền xem metadata của nhóm.

### 10.2. Kiểm tra quyền đọc và quyền bị giới hạn

Các hàm hỏi quyền có thể dùng với danh tính đang kết nối:

```sql
select
    has_schema_privilege(current_user, 'raw_safe', 'USAGE')
        as can_use_raw_safe,
    has_table_privilege(current_user, 'raw_safe.orders', 'SELECT')
        as can_select_orders,
    has_table_privilege(current_user, 'raw_safe.orders', 'INSERT')
        as can_insert_orders,
    has_table_privilege(current_user, 'raw_safe.orders', 'UPDATE')
        as can_update_orders,
    has_table_privilege(current_user, 'raw_safe.orders', 'DELETE')
        as can_delete_orders;
```

Kỳ vọng cho ba danh tính dbt trong fixture:

```text
can_use_raw_safe   = true
can_select_orders = true
can_insert_orders = false
can_update_orders = false
can_delete_orders = false
```

Lặp lại việc kiểm tra SELECT cho view `raw_safe.customers`. Dữ liệu mẫu không đòi hỏi thực hiện INSERT/UPDATE/DELETE thật lên nguồn để chứng minh một ranh giới.

Với danh tính dev Mai, kiểm tra vùng tạo đối tượng:

```sql
select
    has_schema_privilege(current_user, 'dbt_mai', 'CREATE')
        as can_create_dev,
    has_schema_privilege(current_user, 'dbt_ci_418', 'CREATE')
        as can_create_ci,
    has_schema_privilege(current_user, 'analytics_prod', 'CREATE')
        as can_create_prod,
    has_schema_privilege(current_user, 'raw_safe', 'CREATE')
        as can_create_in_source;
```

Kỳ vọng:

```text
can_create_dev       = true
can_create_ci        = false
can_create_prod      = false
can_create_in_source = false
```

Nếu có giá trị true ngoài dự định, phải kiểm tra grants, role membership, PUBLIC và ownership. Một profile đúng không làm quyền rộng trong database tự mất đi.

Các hàm kiểm tra trả lời những quyền cụ thể được hỏi. Chúng không phải một cuộc kiểm toán toàn bộ mọi đường truy cập: còn có thể có role có thể assume, function có quyền đặc biệt, view hoặc cơ chế nền tảng khác. Độ sâu kiểm tra cần tương xứng với hệ thống đang dùng.

### 10.3. Kiểm tra khả năng thay thế đối tượng qua ownership

Giả sử dbt dev tạo được bảng mới nhưng lỗi khi thay model `dbt_mai.stg_orders`. Xem metadata owner:

```sql
select
    n.nspname as schema_name,
    c.relname as object_name,
    pg_get_userbyid(c.relowner) as object_owner,
    c.relkind as object_kind
from pg_class as c
join pg_namespace as n
    on n.oid = c.relnamespace
where n.nspname = 'dbt_mai'
  and c.relname = 'stg_orders';
```

Nếu đối tượng do một tài khoản khác sở hữu, quyền CREATE trên schema của Mai không tự cho phép mọi thao tác thay đổi đối tượng đó. Người quản trị cần xác định vì sao ownership không đúng: bảng được copy từ production, job trước chạy nhầm danh tính hay quy trình khôi phục giữ owner cũ?

Cách sửa phải theo mô hình ownership đã thống nhất, chẳng hạn tái tạo vùng dev hoặc chuyển owner có chủ đích qua quản trị. Không cấp superuser cho dbt chỉ để vượt lỗi của một đối tượng.

Ở production, nên giữ ownership đầu ra nhất quán với danh tính/role triển khai đã thiết kế. Đổi tài khoản chạy job mà không xử lý ownership hiện hữu có thể làm job mới đọc được dữ liệu nhưng không thay được model.

### 10.4. Kiểm tra đọc nguồn bằng truy vấn tối thiểu

Có thể dùng truy vấn không trả dữ liệu:

```sql
select
    order_id,
    customer_id,
    amount_vnd
from raw_safe.orders
limit 0;
```

Fixture giả định view có các cột trên. Lệnh giúp xác nhận relation, cột và khả năng thực hiện truy vấn tương ứng mà không in dòng nghiệp vụ.

Nó chưa chứng minh chính sách lọc hàng/cột của view là đầy đủ, dữ liệu mới hay mọi truy vấn downstream đều có quyền. Muốn kiểm tra row-level security hoặc masking, cần bộ trường hợp đại diện cho chính sách và đúng danh tính người đọc.

Nếu kiểm tra cần đọc dữ liệu thật, chỉ lấy tập tối thiểu trong phạm vi được cho phép và kiểm soát nơi kết quả được hiển thị/lưu.

### 10.5. Kiểm tra quyền xây bằng một model thử trong vùng được giao

Một model kiểm tra quyền tạo có thể dùng dữ liệu tổng hợp:

```sql
{{ config(materialized='table') }}

select
    1 as check_id,
    'connection-check' as check_label
```

Chỉ chạy trong schema phát triển/CI đã được cấp riêng. Quan sát Relation đầu ra, owner và khả năng thay model đó trong lần chạy tiếp theo.

Model này không đọc nguồn nên không xác minh quyền SELECT source. Nó cũng không bao phủ chiến lược incremental, snapshot, grants hoặc mọi loại DDL của dự án. Sau đó cần một build đại diện của công việc thật với quyền đã giới hạn.

Dọn đối tượng kiểm tra bằng cơ chế quản lý vùng phát triển được chấp thuận. Không dùng các câu DROP thử nghiệm lên một relation production để kiểm tra “có bị từ chối hay không”.

## 11. Hiểu đúng các lệnh dbt khi xác minh

### 11.1. dbt debug kiểm tra kết nối, không chứng minh mọi quyền

```bash
dbt debug --profiles-dir "./work/runtime-dbt-dev" --target dev
```

Lệnh hỗ trợ kiểm tra cài đặt, cấu hình và kết nối. [Tài liệu dbt debug](https://docs.getdbt.com/reference/commands/debug).

Một kết quả kết nối thành công chưa chứng minh tài khoản được SELECT mọi source cần dùng, được tạo bảng ở mọi schema đầu ra hoặc được thay view của lần triển khai trước.

Không đăng nguyên log debug ra nơi rộng quyền. Log không có password vẫn có thể chứa host, database, username, đường dẫn và thông tin môi trường nội bộ. Chỉ chia sẻ phần cần thiết cho việc hỗ trợ.

### 11.2. Parse và compile có giới hạn khác nhau

`dbt parse` kiểm tra cách dbt đọc dự án và không kết nối warehouse để kiểm tra quyền dữ liệu. Parse thành công không chứng minh password đúng hoặc database cho phép build. [Tài liệu parse](https://docs.getdbt.com/reference/commands/parse).

`dbt compile` tạo SQL và có thể thực hiện introspection hoặc macro truy vấn warehouse. Không coi compile là thao tác tuyệt đối không dùng credential hoặc không chạy truy vấn chỉ vì chưa materialize model. [Tài liệu compile](https://docs.getdbt.com/reference/commands/compile).

Bảng bằng chứng:

| Bước | Điều có thể xác nhận | Điều chưa đủ cơ sở kết luận |
|---|---|---|
| Parse | Cấu trúc/Jinja/YAML được dbt xử lý trong cấu hình đó | Kết nối và quyền warehouse đúng |
| Debug | Kiểm tra cấu hình/kết nối theo khả năng lệnh | Mọi model, grants và ownership đều chạy được |
| Hỏi quyền | Những quyền cụ thể được kiểm tra | Toàn bộ mô hình bảo mật không có đường cấp khác |
| Build model thử | Một số thao tác tạo/thay đối tượng trong vùng thử | Mọi feature/materialization đều đủ quyền |
| Build đại diện | Công việc được chọn hoạt động trong môi trường đó | Mọi dữ liệu và mọi cấu hình khác đều đúng |

### 11.3. Kiểm tra cả trường hợp được phép và không được phép

Một bộ kiểm tra phù hợp với dev Mai:

| Kiểm tra | Kỳ vọng |
|---|---|
| Kết nối `analytics_lab` bằng danh tính Mai | Thành công |
| Đọc hai view được cấp | Thành công |
| Tạo/thay model dữ liệu tổng hợp trong `dbt_mai` | Thành công |
| Hỏi quyền CREATE ở `analytics_prod` | False |
| Hỏi quyền ghi hai view nguồn | False |
| Xem quyền truy cập trực tiếp `raw_private` | Không được cấp theo mô hình |
| Kiểm tra credential production trên máy Mai | Không có đường cấp cho công việc dev |
| Kiểm tra log/artifact đã chia sẻ | Không chứa secret hoặc dữ liệu vượt phạm vi cần thiết |

Dùng metadata để kiểm tra các ranh giới không cần sửa dữ liệu. Nếu một phép kiểm thử chủ động là cần thiết, thực hiện trong môi trường thử với đối tượng chuyên dụng và quy trình đã xác định.

## 12. Chẩn đoán lỗi mà không mở rộng quyền tùy tiện

| Triệu chứng | Nhóm nguyên nhân có thể có | Cách kiểm tra phù hợp |
|---|---|---|
| Không tìm thấy env var | Secret chưa cấp, tên biến sai, tiến trình chưa nhận môi trường | Kiểm tra sự tồn tại/tên biến qua cơ chế không lộ giá trị |
| Authentication failed | Sai credential/danh tính, token hết hạn, phương thức xác thực không phù hợp | Đối chiếu nguồn cấp, thời hạn và cấu hình auth |
| Không tới được host | DNS, route, firewall, endpoint hoặc cổng | Kiểm tra kết nối hạ tầng theo công cụ được cho phép |
| Certificate verification failed | CA, hostname hoặc chứng chỉ chưa đúng | Đối chiếu cấu hình TLS và chứng chỉ |
| Permission denied for schema nguồn | Thiếu quyền schema hoặc cấp nhầm role | Xem USAGE và danh tính có hiệu lực |
| Permission denied for relation nguồn | Thiếu SELECT, relation mới chưa được cấp hoặc chính sách khác | Kiểm tra đối tượng và grants chính xác |
| Tạo bảng mới được, thay model cũ không được | Owner cũ khác danh tính/role triển khai | Xem metadata owner và lịch sử provisioning |
| Dev ghi được production | Credential/quyền/membership vượt mô hình | Dừng đường chạy liên quan, sửa ranh giới quyền và xác nhận lại |
| BI không đọc được mart sau rebuild | Grants/schema quyền/ownership thay đổi theo đối tượng mới | Kiểm tra relation và quyền sau build |
| Job chạy tới bước grants rồi lỗi | Runtime thiếu khả năng cấp cho role đích hoặc cấu hình không phù hợp | Xem câu lệnh grants và quyền trên đầu ra |

Một thông báo hỗ trợ tốt có thể gồm adapter/phiên bản, tên target, tên danh tính không bí mật, database/schema cần truy cập, thao tác thất bại và đoạn lỗi đã loại thông tin nhạy cảm. Không cần gửi credential để người khác hiểu một lỗi quyền.

## 13. Thay đổi theo nền tảng khi rời PostgreSQL

Các ví dụ GRANT trong bài không phải một mẫu cấp quyền phổ quát.

| Nền tảng | Thành phần cần xem xét thêm |
|---|---|
| Snowflake | User/role, warehouse, database/schema, quyền tạo/thay đối tượng và phương thức key pair/OAuth được hỗ trợ |
| BigQuery | Principal/service account, IAM, quyền tạo job, quyền đọc dataset nguồn và ghi dataset đích |
| Databricks/lakehouse | Danh tính workload, catalog/schema, quyền compute hoặc SQL endpoint và quyền dữ liệu tương ứng |
| Spark kết nối hạ tầng tự quản | Cơ chế xác thực của cluster/metastore, catalog và vùng lưu trữ, cùng đường truyền credential |
| Kho dữ liệu dùng storage ngoài | Quyền truy cập object storage hoặc external location, không chỉ quyền SQL trên catalog |

Nếu dùng các dịch vụ này, đọc tài liệu adapter và cấu hình hạ tầng thực tế trước khi cấp quyền. Chỉ có quyền trong catalog không luôn chứng minh workload đọc được storage; ngược lại, quyền trực tiếp vào storage có thể đi vòng một số ranh giới SQL nếu thiết kế cho phép.

Một policy an toàn cần bám vào đường truy cập thực tế của nền tảng. Giữ nguyên ma trận “ai làm gì ở đâu”, rồi ánh xạ sang cơ chế cụ thể thay vì cố chuyển nguyên cú pháp PostgreSQL.

## 14. Bài tập

Dùng đúng fixture ở mục 3. Không thực hiện thay đổi quyền hoặc thử ghi dữ liệu thật chỉ để trả lời bài.

### Bài 1 — Phân loại cấu hình và bí mật

Với mỗi mục dưới đây, phân loại là định tuyến/cấu hình, danh tính, bí mật xác thực hay tài liệu tin cậy đường truyền:

1. `analytics_lab`
2. `dbt_dev_mai`
3. Password của `svc_dbt_prod`
4. Private key dùng xác thực
5. Tên host được quản trị cung cấp
6. File CA để xác minh máy chủ
7. `threads: 2`
8. `dbt_mai`

Giải thích vì sao không nên công bố toàn bộ profile chỉ vì đã xóa trường password.

### Bài 2 — Sửa profile có vấn đề

Một nhóm dùng cấu hình sau cho mọi máy và CI:

```yaml
retail_analytics:
  target: dev
  outputs:
    dev:
      type: postgres
      host: shared-warehouse.example.invalid
      port: 5432
      dbname: analytics_lab
      user: shared_admin
      password: example-static-password
      schema: analytics_prod
      sslmode: disable
      threads: 8
```

Tên host và password trong đề là giá trị giả dành cho bài tập.

1. Chỉ ra các vấn đề về danh tính, secret, vùng ghi và đường truyền.
2. Viết lại phần user/password/schema dùng biến môi trường phù hợp cho local dev.
3. Vì sao chỉ đổi `target: dev` thành `target: safe_dev` không giải quyết quyền?
4. Vì sao đưa password này sang biến môi trường vẫn chưa đủ nếu giữ danh tính dùng chung có quyền rộng?

### Bài 3 — Tính quyền theo công việc

Theo ma trận mong muốn:

1. Dev Mai có được ghi `analytics_prod` không?
2. CI 418 có cần credential của `svc_dbt_prod` để kiểm tra build trong vùng CI không?
3. BI có cần nhận credential runtime production để SELECT mart được cấp không?
4. Ba danh tính dbt có cần quyền INSERT/UPDATE/DELETE lên hai view nguồn không?
5. Runtime có cần quyền tạo role hoặc superuser chỉ để tạo table/view trong schema của nó không?

Nêu cách kiểm chứng tối thiểu cho từng câu, không dùng thao tác phá hủy trên production.

### Bài 4 — Tạo được bảng mới nhưng không thay được model cũ

Mai tạo được một bảng thử trong `dbt_mai`, nhưng build lại `dbt_mai.stg_orders` báo lỗi không phải owner.

1. Kết nối và CREATE trên schema đã chứng minh điều gì?
2. Chúng chưa chứng minh điều gì?
3. Cần xem metadata nào?
4. Đề xuất hướng xử lý có kiểm soát.
5. Tại sao cấp superuser cho Mai không phải một cách sửa đúng mô hình?

### Bài 5 — Đối tượng nguồn mới không đọc được

`raw_safe.refunds` được tạo sau. Nhóm đã cấp SELECT riêng cho orders và customers nên dbt không đọc được refunds.

1. Đây có nhất thiết là password sai không?
2. Allowlist hiện tại có tự cấp SELECT cho refunds không?
3. Nếu muốn thêm refunds vào phạm vi, cần xét những thông tin nào trước khi cấp?
4. Nếu dùng default privileges, vì sao cần xác định creator role?
5. Default privileges có sửa ngay quyền của refunds đã tồn tại không?

### Bài 6 — Secret xuất hiện trong repository

Một password thật từng bị commit rồi được xóa khỏi file ở commit tiếp theo. Người viết cho rằng sự cố đã hết.

1. Kết luận này thiếu bước nào quan trọng?
2. Xóa file khỏi Git hiện tại có thu hồi khả năng xác thực bằng password cũ không?
3. Cần kiểm tra những nơi nào có thể còn bản sao?
4. Trong báo cáo sự cố có nên dán lại password để mọi người nhận diện không?
5. Vì sao phải quan tâm cả phiên đã mở sau khi thu hồi credential?

### Bài 7 — Giải thích bằng chứng của các lệnh

Đánh giá các phát biểu:

1. “Parse thành công nên password chắc chắn đúng.”
2. “Debug kết nối thành công nên dbt thay được mọi bảng đầu ra.”
3. “Hỏi quyền SELECT trả true nên toàn bộ policy dữ liệu đã được kiểm toán.”
4. “Một model dữ liệu tổng hợp tạo được trong schema dev giúp kiểm tra một phần khả năng build.”
5. “Compile không tạo model nên luôn an toàn để chạy mã không tin cậy bằng credential production.”

Nêu lý do ngắn gọn và bằng chứng bổ sung cần thiết.

### Bài 8 — Thiết kế kiểm tra trước triển khai

Đề xuất một bộ kiểm tra cho `svc_dbt_prod` và `bi_reader` để xác nhận:

- Job dùng đúng database và danh tính.
- Job đọc được hai view đầu vào.
- Job quản lý được đầu ra trong `analytics_prod`.
- BI đọc được mart được cấp sau rebuild.
- Dev/CI không có đường ghi production theo mô hình.
- Log/artifact không trở thành nơi lưu credential.

Không yêu cầu chạy các kiểm tra trong bài; mô tả cách kiểm tra và kỳ vọng.

## 15. Hướng dẫn tự đối chiếu

### Đáp án bài 1

| Mục | Phân loại |
|---|---|
| `analytics_lab` | Định tuyến: database |
| `dbt_dev_mai` | Danh tính |
| Password production | Bí mật xác thực |
| Private key xác thực | Bí mật xác thực |
| Host | Định tuyến |
| File CA xác minh máy chủ | Tài liệu tin cậy đường truyền |
| Threads | Cấu hình thực thi |
| `dbt_mai` | Cấu hình vùng ghi/schema |

Profile còn có thể tiết lộ host nội bộ, database, username, đường dẫn, phương thức xác thực và cấu trúc môi trường. Cần chia sẻ tối thiểu thông tin cần thiết, không coi xóa một trường là đủ cho mọi hoàn cảnh.

### Đáp án bài 2

Các vấn đề gồm: dùng chung danh tính quản trị, đặt secret trực tiếp, mọi nơi cùng ghi production, tắt TLS và không tách cấu hình/quyền theo môi trường. Tên target dev không làm các khả năng thực tế trở thành quyền dev.

Phần sửa cho local:

```yaml
user: "{{ env_var('DBT_PG_USER') }}"
password: "{{ env_var('DBT_ENV_SECRET_PG_PASSWORD') }}"
schema: "{{ env_var('DBT_PG_SCHEMA') }}"
```

Các biến phải được cấp để user là `dbt_dev_mai` và schema là `dbt_mai`, cùng cấu hình host/database/TLS đúng như profile đầy đủ của bài. Password được cấp qua cơ chế quản lý bí mật.

Đổi tên target không sửa grants. Chuyển password vào môi trường giúp tách giá trị khỏi mã nhưng không giảm quyền của `shared_admin`, không tách người dùng và không làm CI mất quyền production. Phải thay cả mô hình danh tính/quyền và đường cấp secret.

### Đáp án bài 3

1. Dev không được ghi production. Kiểm tra quyền schema, quyền sở hữu/membership và đường cấp credentials; hỏi CREATE trên `analytics_prod` phải false theo fixture.
2. CI không cần credential production. Nó dùng danh tính CI và vùng `dbt_ci_418`; xác nhận job chỉ nhận secret/phương thức danh tính của môi trường này.
3. BI dùng danh tính tiêu thụ riêng với quyền schema/SELECT cần thiết. Kiểm tra truy vấn mart bằng chính danh tính BI.
4. Không cần quyền sửa nguồn trong fixture. Hỏi các quyền INSERT/UPDATE/DELETE phải false; kiểm tra SELECT và truy cập schema phải đủ để đọc hai view.
5. Không. Quản trị tạo sẵn vùng và cấp đúng khả năng; xác nhận bằng model thử cùng công việc đại diện. Tính năng khác có thể cần quyền bổ sung có lý do, nhưng không tự dẫn đến superuser.

Các phép kiểm tra cụ thể không thay một đánh giá đầy đủ nếu hệ thống có membership hoặc cơ chế truy cập khác ngoài fixture.

### Đáp án bài 4

Tạo bảng thử chứng minh danh tính có khả năng tạo đối tượng tương ứng trong vùng dev tại thời điểm đó. Nó không chứng minh ownership của đối tượng cũ hoặc quyền thay mọi đối tượng cùng schema.

Cần xem owner của `dbt_mai.stg_orders`, danh tính hiệu lực và các membership liên quan. Sau đó xác định nguyên nhân owner khác, rồi dùng quy trình quản trị để chuyển owner hoặc tái tạo vùng dev có kiểm soát theo thiết kế.

Superuser che vấn đề ownership và cho khả năng vượt xa vùng phát triển. Nó làm hỏng ma trận quyền thay vì sửa đối tượng bị lệch mô hình.

### Đáp án bài 5

1. Không nhất thiết. Kết nối có thể thành công trong khi relation mới chưa được cấp SELECT.
2. Không. Grant riêng cho hai view hiện tại không tự bao gồm refunds.
3. Cần xác nhận nội dung/cột/hàng, grain, mục đích sử dụng, mức nhạy cảm, người sở hữu nguồn và danh tính nào thực sự cần đọc.
4. Default privileges áp dụng theo role tạo đối tượng, nên phải biết creator thực tế ở thời điểm tạo.
5. Không. Cần cấp quyền phù hợp cho đối tượng đã tồn tại riêng; default privileges quản lý các đối tượng tương lai theo phạm vi cấu hình.

Không mở toàn bộ schema tương lai nếu tổ chức chỉ chấp thuận một số đầu vào theo allowlist.

### Đáp án bài 6

Cần thu hồi/thay credential đã lộ, hạn chế lan truyền, đánh giá truy cập và xử lý các bản sao theo quy trình. Xóa dòng trong file không làm password cũ tự hết hiệu lực.

Các nơi có thể còn bản sao gồm lịch sử Git, clone/fork, log, artifact, bản sao lưu, cache/image và các nơi đã dán cấu hình. Báo cáo dùng mã mục secret/danh tính/nơi lộ/thời gian, không dán lại giá trị.

Các phiên đã mở có thể còn hoạt động tùy hệ thống, nên nếu cần dừng truy cập đang tồn tại phải kiểm tra và xử lý session bằng cơ chế phù hợp, không chỉ dựa vào việc password/token đã đổi.

### Đáp án bài 7

1. Sai. Parse không xác minh kết nối warehouse; cần kiểm tra xác thực/kết nối phù hợp.
2. Sai. Debug không chứng minh ownership, grants và mọi câu lệnh materialization. Cần kiểm tra quyền cùng build đại diện.
3. Sai. Truy vấn chỉ xác nhận quyền cụ thể được hỏi; còn phải xem policy hàng/cột, membership và các đường truy cập liên quan.
4. Đúng trong phạm vi hẹp: chứng minh một phần khả năng tạo/thay đối tượng đã thử, không bao phủ mọi feature.
5. Sai. Compile có thể thực hiện macro hoặc truy vấn; mã không tin cậy không nên được nhận credential production chỉ vì nhiệm vụ mang tên compile.

Bằng chứng cần gắn với đúng danh tính, target, mã và phạm vi công việc.

### Đáp án bài 8

Một phương án phù hợp:

| Mục tiêu | Cách kiểm tra | Kỳ vọng |
|---|---|---|
| Đúng danh tính/đích | Query metadata phiên trong kết nối job | `analytics_lab` và `svc_dbt_prod` theo thiết kế |
| Đọc nguồn | Hỏi quyền và truy vấn tối thiểu hai view | Đủ USAGE/SELECT, không có quyền sửa nguồn |
| Xây đầu ra | Kiểm tra owner, build đại diện trong vùng được phép | Model được tạo/thay đúng `analytics_prod` |
| BI đọc sau rebuild | Kết nối bằng danh tính BI và SELECT mart được cấp | Đọc được mart, không cần credential runtime |
| Dev/CI không ghi prod | Xem quyền hiệu lực, membership và đường cấp secret | Không có quyền tạo/thay prod ngoài chính sách |
| Không lưu secret trong log/artifact | Xem cấu hình cấp secret, nội dung được xuất và quyền lưu trữ | Không echo secret/profile thô, quyền truy cập đúng phạm vi |

Các bước nên được làm trong môi trường kiểm tra phù hợp trước thay đổi production. Khi xác nhận trên production, chỉ thực hiện những thao tác thuộc công việc triển khai đã được cho phép và lưu bằng chứng không chứa secret.

## 16. Những câu hỏi cần trả lời khi bàn giao cấu hình

Một cấu hình được bàn giao tốt phải cho người vận hành biết:

- Danh tính nào chạy ở dev, CI và production?
- Ai sở hữu từng vùng đầu ra và ai được thay model hiện hữu?
- Nguồn nào được đọc, nguồn nào phải bị từ chối?
- Bí mật được cấp từ đâu, cho workload nào và trong bao lâu?
- TLS đang xác minh endpoint bằng cơ chế nào?
- Kết quả được cấp cho người đọc bằng grants/chính sách nào?
- Khi credential hết hạn, lộ hoặc không còn cần, ai thay và thu hồi?
- Bằng chứng nào xác nhận quyền mong muốn và giới hạn quyền trong môi trường thực tế?

Khi các câu hỏi này có câu trả lời cụ thể, thông tin kết nối không còn là một file cần “chép cho chạy được”. Nó trở thành một phần có thể quản lý, kiểm tra và thay đổi có kiểm soát trong quá trình vận hành nền tảng dữ liệu.
