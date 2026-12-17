# Thiết lập dự án, adapter, kết nối và môi trường chạy

## 1. Kết quả cần đạt và phạm vi bài học

Một dự án dbt chỉ có thể chạy đáng tin cậy khi mã nguồn, chương trình thực thi, adapter, kết nối và quyền trên nền tảng dữ liệu khớp nhau. Cài được lệnh `dbt` mới giải quyết một phần của việc thiết lập. Người vận hành còn phải biết lệnh đó đang dùng cấu hình nào, đăng nhập bằng danh tính nào và có thể tạo đối tượng ở đâu.

Sau bài học, bạn có thể:

- Phân biệt dự án dbt, runtime, adapter, profile và target.
- Thiết lập một dự án nhỏ có phiên bản công cụ xác định và thông tin kết nối tách khỏi mã nguồn.
- Xác minh cấu hình, kết nối và khả năng tạo một model trong schema phát triển.
- Thiết kế sự tách biệt giữa môi trường phát triển, CI và production.
- Thu thập bằng chứng đủ để người khác tái lập một lần chạy hoặc khoanh vùng lỗi.

Trong Data Engineering, dbt thường đảm nhiệm phần biến đổi dữ liệu đã có trên warehouse hoặc nền tảng lakehouse có adapter phù hợp. Việc lấy sự kiện từ Kafka, đồng bộ cơ sở dữ liệu nguồn hoặc đưa tệp vào vùng lưu trữ vẫn cần cơ chế ingestion tương ứng. Kết nối dbt thành công không chứng minh rằng luồng ingestion đã đầy đủ hay dữ liệu đã đạt yêu cầu nghiệp vụ.

Bài dùng một tình huống giả định: nhóm dữ liệu muốn kiểm tra môi trường phát triển bằng một model trả về đúng một dòng. Chưa cần bảng nguồn, dữ liệu khách hàng, luồng CDC hoặc bộ dữ liệu bên ngoài. Mọi tên tài khoản, database và schema dưới đây là ví dụ học tập. Các lệnh là hướng dẫn để thực hành trong môi trường được cấp; không phải kết quả đã được thực thi sẵn.

## 2. Năm thành phần phải nối đúng với nhau

| Thành phần | Trả lời câu hỏi | Ví dụ trong bài |
|---|---|---|
| Dự án dbt | Biến đổi nào được định nghĩa và cấu hình ra sao? | Thư mục `de_dbt_lab` có `dbt_project.yml` |
| Runtime | Chương trình nào đọc dự án và điều phối thực thi? | `dbt-core==1.10.13` trong môi trường Python riêng |
| Adapter | dbt làm việc với nền tảng dữ liệu nào, bằng cơ chế nào? | `dbt-postgres==1.9.1` |
| Profile | Tập cấu hình kết nối nào được dự án tham chiếu? | Khóa `de_lab` trong `profiles.yml` |
| Target | Cấu hình kết nối cụ thể nào được chọn cho lần gọi lệnh? | `dev`, với database và schema được cấp cho thực hành |

`profile` và `target` là hai cấp khác nhau. Một profile có thể chứa nhiều target. Tên target như `dev` chỉ là tên cấu hình; dbt không tự suy ra rằng một target tên `dev` phải có quyền hạn thấp hoặc phải kết nối vào database phát triển. Sự tách biệt thực tế đến từ endpoint, danh tính đăng nhập, database/schema và chính sách cấp quyền.

```mermaid
flowchart LR
    A[dbt_project.yml<br/>profile: de_lab] --> B[profiles.yml<br/>de_lab / outputs / dev]
    C[Biến môi trường và secret] --> B
    D[Runtime cùng adapter] --> E[Lệnh có target dev]
    A --> E
    B --> E
    E --> F[PostgreSQL<br/>database analytics_lab]
    F --> G[Schema phát triển riêng]
```

Khi chẩn đoán, hãy truy theo chuỗi này. Một lỗi tìm profile chưa phải lỗi mật khẩu. Một lỗi thiếu adapter chưa phải lỗi mạng. Một lỗi tạo view bị từ chối có thể xuất hiện sau khi việc đăng nhập đã thành công.

## 3. Chọn nhánh thực thi trước khi sao chép lệnh cài đặt

Tài liệu dbt hiện phân biệt dbt v1 với dbt v2. Adapter của nhánh v1 được phân phối dưới dạng gói Python; với dbt v2, các adapter được hỗ trợ đi kèm bản cài đặt. Vì vậy, không áp dụng một lệnh cài adapter bằng `pip` cho mọi cách chạy dbt. Xem [Supported data platforms](https://docs.getdbt.com/docs/supported-data-platforms).

Bài thực hành này cố định phạm vi **dbt Core v1 chạy cục bộ với PostgreSQL**. Bộ phiên bản minh họa là:

| Thành phần | Giá trị dùng trong ví dụ | Ý nghĩa |
|---|---|---|
| Python | Nhánh 3.11; ghi lại bản vá thực tế | Trình thông dịch của môi trường riêng |
| dbt Core | `1.10.13` | Runtime được ghim trực tiếp |
| Adapter PostgreSQL | `1.9.1` | Gói `dbt-postgres` được ghim trực tiếp |
| Hệ điều hành của lệnh mẫu | Windows, PowerShell | Đường dẫn executable dùng dấu `\` |

Đây là mốc minh họa có chủ đích, không phải tuyên bố về phiên bản mới nhất hoặc bộ phiên bản đã được kiểm thử trên máy của bạn. Metadata của hai gói công bố yêu cầu Python từ 3.9; adapter này khai báo phụ thuộc `dbt-core>=1.8.0`. Số phiên bản adapter và Core không bắt buộc bằng nhau. Khi áp dụng ở dự án thật, cần kiểm tra thêm chính sách hỗ trợ, phụ thuộc được giải quyết và khả năng tương thích của nền tảng đích. Tham chiếu [dbt-core 1.10.13](https://pypi.org/project/dbt-core/1.10.13/) và [dbt-postgres 1.9.1](https://pypi.org/project/dbt-postgres/1.9.1/).

Nếu tổ chức dùng dbt v2 hoặc dbt platform, giữ các nguyên tắc về phân tách cấu hình và kiểm chứng, nhưng chọn đúng hướng dẫn cài đặt, adapter và cơ chế quản lý kết nối của nhánh đó. Dự án chạy trên dbt platform thường cấu hình kết nối qua nền tảng; không mặc định yêu cầu người dùng phải tự tạo `profiles.yml` như ví dụ CLI cục bộ. Xem [About profiles.yml](https://docs.getdbt.com/docs/local/profiles.yml).

## 4. Chuẩn bị tài nguyên và xác định quyền cần có

Trước khi cài thư viện, hãy nhận một hợp đồng kết nối từ người quản trị môi trường thực hành:

| Thông tin | Giá trị giả định | Điều phải được xác nhận |
|---|---|---|
| Host | Do người quản trị cung cấp | Phân giải được từ máy chạy dbt |
| Port | `5432` | Đúng cổng dịch vụ được mở cho client |
| Database | `analytics_lab` | Đã tồn tại và cho phép kết nối |
| Tài khoản | `dbt_learner` | Là tài khoản phát triển, có phương thức xác thực hợp lệ |
| Schema | `dbt_lan` | Vùng riêng cho người thực hành, đã được chuẩn bị |
| TLS | `verify-full` và CA phù hợp | Chứng thư tin cậy, tên host khớp chứng thư |
| Giới hạn song song | Bắt đầu với `2` threads | Phù hợp ngân sách kết nối và tải cơ sở dữ liệu |

Trong ví dụ, schema đã được người quản trị tạo và cấp quyền phù hợp để tài khoản thực hành tạo, thay thế và đọc view của chính mình. Không cần cấp quyền quản trị toàn database chỉ để kiểm tra thiết lập. Nếu sau này model đọc bảng nguồn, phải bổ sung quyền truy cập đúng nguồn đó; quyền ghi ở schema đích không tự cấp quyền đọc schema khác.

`sslmode: verify-full` đòi hỏi cấu hình chứng thư phù hợp. Đường dẫn CA có thể được cung cấp bằng `sslrootcert` theo hướng dẫn của môi trường. Nếu dùng một PostgreSQL cục bộ có chính sách TLS khác, thay cấu hình theo hợp đồng của lab; không xử lý mọi lỗi chứng thư bằng cách tắt kiểm tra TLS. Các trường kết nối PostgreSQL được mô tả tại [Connect Postgres to dbt v1](https://docs.getdbt.com/docs/local/connect-data-platform/postgres-setup).

Một mô tả như “máy chủ đã mở mạng” vẫn chưa đủ. Cần kiểm tra từ đúng nơi chạy: laptop, runner CI và máy điều phối có thể đi qua những tuyến mạng khác nhau, dùng danh tính khác nhau và có kho chứng thư khác nhau.

## 5. Cài vào môi trường riêng và kiểm tra executable

Tạo một thư mục dự án mới `de_dbt_lab`, mở PowerShell tại đó. Python 3.11 và Python Launcher phải được cài sẵn theo quy trình của đơn vị. Không chạy các lệnh này trong một dự án đang có môi trường dùng chung nếu chưa xác định ảnh hưởng.

Tạo tệp `requirements.in`:

```text
dbt-core==1.10.13
dbt-postgres==1.9.1
```

Sau đó chạy:

```powershell
py -3.11 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.in
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe --version
& .\.venv\Scripts\dbt.exe --version
```

Việc gọi executable bằng đường dẫn đầy đủ giúp tránh dùng nhầm một lệnh `dbt` khác trong `PATH`. Không cần thay execution policy chỉ để kích hoạt virtual environment. Nếu môi trường đã được kích hoạt theo chính sách của máy, vẫn nên kiểm tra executable thực tế bằng `Get-Command dbt` và đối chiếu với thư mục mong muốn.

Đầu ra cần đọc là phiên bản Core, adapter được nhận diện và kết quả kiểm tra phụ thuộc. Nếu cài đặt thất bại, dừng ở lớp cài đặt; thay host hoặc password sẽ không sửa được lỗi resolver của `pip`.

Ghim hai phụ thuộc trực tiếp chưa đóng băng toàn bộ phụ thuộc bắc cầu. Sau khi cài và kiểm chứng trên một nền tảng xác định, có thể ghi lại tập gói đã giải quyết:

```powershell
& .\.venv\Scripts\python.exe -m pip freeze |
    Set-Content -LiteralPath requirements.lock.txt -Encoding utf8
```

Tệp này là ảnh chụp phụ thuộc của môi trường đó. Để tái lập, cài từ tệp đã được duyệt vào môi trường mới cùng nền tảng rồi chạy lại kiểm tra. Một bản `pip freeze` không tự bảo đảm tính toàn vẹn tải xuống, tương thích mọi hệ điều hành hoặc tính an toàn của chuỗi cung ứng. Dự án có yêu cầu cao hơn nên dùng quy trình khóa phụ thuộc, hash và registry đã được tổ chức chuẩn hóa.

Khi thay phiên bản, thay trong nhánh mã nguồn riêng, kiểm chứng lại và cập nhật bằng chứng. Không đưa một thao tác nâng cấp tự động vào trước mỗi lần chạy production vì khi đó cùng một commit có thể dùng bộ thư viện khác nhau theo ngày.

## 6. Tổ chức thư mục và phân loại tệp

Tạo cấu trúc tối thiểu sau trong thư mục dự án:

```text
de_dbt_lab/
├── dbt_project.yml
├── requirements.in
├── requirements.lock.txt
├── profiles.example.yml
├── .gitignore
├── config/
│   └── profiles.yml
├── models/
│   └── setup/
│       ├── environment_smoke.sql
│       └── setup_models.yml
├── tests/
│   └── assert_environment_smoke.sql
├── macros/
├── analyses/
├── seeds/
└── snapshots/
```

`profiles.example.yml` là mẫu đã loại bỏ thông tin nhạy cảm để người khác hiểu cần cung cấp những biến nào. dbt không tự dùng tệp có tên này. Tệp thực sự được đọc trong bài là `config/profiles.yml`, thông qua đường dẫn chỉ rõ ở mỗi lệnh.

Tạo `.gitignore` trước khi cung cấp thông tin kết nối:

```gitignore
.venv/
config/
target/
logs/
dbt_packages/
.env
.env.*
!.env.example
```

Đây là quy ước của bài, không phụ thuộc vào danh sách ignore do một phiên bản `dbt init` tạo ra. Mẫu cấu hình không có secret, SQL, YAML thuộc tính, tệp phụ thuộc trực tiếp và bản khóa phụ thuộc đã được duyệt là những thứ có thể quản lý cùng mã nguồn.

`.gitignore` chỉ giúp tránh thêm các tệp chưa được Git theo dõi. Nó không xóa secret khỏi lịch sử, không hạn chế quyền đọc thư mục và không làm một credential đã lộ trở nên an toàn. Nếu phát hiện credential thật từng bị commit, cần xử lý theo quy trình thu hồi/thay credential và xử lý lịch sử của tổ chức.

Trong ví dụ, toàn bộ `config/` được loại khỏi Git để giảm nguy cơ lẫn cấu hình cá nhân với mã dùng chung. Một hệ thống thực tế có thể quản lý template không nhạy cảm trong repository và dựng cấu hình lúc chạy từ secret manager. Dù chọn cách nào, nên có một nơi rõ ràng để xem cấu trúc cấu hình và một nơi có kiểm soát để cấp giá trị thật.

## 7. Khai báo dự án bằng `dbt_project.yml`

Tệp `dbt_project.yml` xác định gốc dự án. Nội dung tối thiểu cho bài:

```yaml
name: de_dbt_lab
version: '1.0.0'
config-version: 2

profile: de_lab
require-dbt-version: '==1.10.13'

model-paths: ['models']
test-paths: ['tests']
analysis-paths: ['analyses']
macro-paths: ['macros']
seed-paths: ['seeds']
snapshot-paths: ['snapshots']

models:
  de_dbt_lab:
    +materialized: view
```

Ba tên dễ bị nhầm có vai trò khác nhau:

- `name: de_dbt_lab` là tên dự án. Khóa dưới `models:` phải khớp tên này để cấu hình đúng phạm vi model của dự án.
- `profile: de_lab` là tham chiếu đến khóa cấp cao trong `profiles.yml`.
- `version: '1.0.0'` là phiên bản dự án, không phải phiên bản dbt hoặc adapter.

`config-version: 2` là phiên bản định dạng cấu hình dự án; số `2` này không có nghĩa là dự án đang chạy bằng dbt v2. `require-dbt-version` đặt điều kiện runtime cho ví dụ, còn phụ thuộc adapter vẫn được quản lý ở lớp cài đặt. Xem [dbt_project.yml reference](https://docs.getdbt.com/reference/dbt_project.yml).

Bài chọn materialization `view` để lần xác minh đầu có phạm vi nhỏ. Cấu hình này không bảo đảm mọi model trong một dự án bất kỳ đều nhẹ; truy vấn phía dưới một view vẫn có thể rất tốn tài nguyên. Model thực hành ở phần sau chỉ dùng hằng số nên chưa có tải quét bảng nguồn.

## 8. Khai báo profile và target phát triển

Tạo `config/profiles.yml`:

```yaml
de_lab:
  target: dev
  outputs:
    dev:
      type: postgres
      host: "{{ env_var('DBT_LAB_HOST') }}"
      port: "{{ env_var('DBT_LAB_PORT', '5432') | int }}"
      dbname: "{{ env_var('DBT_LAB_DATABASE') }}"
      user: "{{ env_var('DBT_LAB_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PASSWORD') }}"
      schema: "{{ env_var('DBT_LAB_SCHEMA') }}"
      threads: "{{ env_var('DBT_LAB_THREADS', '2') | int }}"
      connect_timeout: 10
      sslmode: verify-full
      sslrootcert: "{{ env_var('DBT_LAB_SSLROOTCERT') }}"
```

Đường liên kết cần đọc là `dbt_project.yml → profile: de_lab → de_lab.outputs.dev`. Adapter được chọn qua `type: postgres`; đây không phải tên gói `dbt-postgres`. `dbname` và `schema` là hai giá trị khác nhau: kết nối vào database `analytics_lab`, rồi tạo view trong schema `dbt_lan` của database đó.

Các giá trị Jinja được đặt trong dấu nháy để YAML đọc đúng. Biến môi trường là chuỗi; trường số như `port` và `threads` được chuyển kiểu bằng `int`. Tên secret có tiền tố `DBT_ENV_SECRET` được dùng trực tiếp trong profile, không đưa vào SQL hoặc tùy ý ghép chuỗi. Cơ chế này hỗ trợ che giá trị trong log dbt, nhưng vẫn cần kiểm soát log của shell và công cụ bên ngoài. Xem [env_var reference](https://docs.getdbt.com/reference/dbt-jinja-functions/env_var).

Không đặt giá trị mặc định cho password, host, database hoặc schema trong cấu hình này. Nếu môi trường thiếu chúng, ta muốn nhận lỗi rõ ràng thay vì vô tình kết nối sang tài nguyên khác. Giá trị mặc định cho port và threads là lựa chọn của lab; chúng vẫn cần được đối chiếu với hợp đồng kết nối.

Chỉ `dev` được khai báo trong tệp local. Nhờ đó, nhập nhầm `--target prod` không chọn được một target production có sẵn. Đây là một lớp hạn chế thao tác; ranh giới quyền thực tế vẫn phải được thực thi ở database và hệ thống cấp credential.

Nếu không dùng chứng thư CA dạng tệp trong môi trường của bạn, điều chỉnh các trường TLS theo cơ chế đã được quản trị xác nhận. Không để nguyên một đường dẫn CA giả rồi diễn giải lỗi thiếu tệp thành lỗi mật khẩu.

## 9. Cấp biến môi trường trong đúng tiến trình chạy

Mở PowerShell tại gốc `de_dbt_lab`. Thay host và đường dẫn CA bằng thông tin thật của môi trường thực hành trước khi gọi dbt:

```powershell
$env:DBT_LAB_HOST = 'host-do-quan-tri-cap'
$env:DBT_LAB_PORT = '5432'
$env:DBT_LAB_DATABASE = 'analytics_lab'
$env:DBT_LAB_SCHEMA = 'dbt_lan'
$env:DBT_LAB_THREADS = '2'
$env:DBT_LAB_SSLROOTCERT = 'C:\lab-certs\postgres-ca.crt'

$labCredential = Get-Credential -UserName 'dbt_learner' `
    -Message 'Nhap credential phat trien da duoc cap'
$env:DBT_LAB_USER = $labCredential.UserName
$env:DBT_ENV_SECRET_LAB_PASSWORD = $labCredential.GetNetworkCredential().Password
```

Nhập mật khẩu qua hộp thoại giúp tránh gõ mật khẩu thật thành câu lệnh lưu trong lịch sử. Tuy nhiên, password vẫn trở thành giá trị trong môi trường tiến trình để adapter sử dụng. Đây là cơ chế truyền credential cho lab, không thay thế một secret manager. Runner CI nên nhận secret qua cơ chế được quản lý của hệ thống CI, với phạm vi và thời hạn phù hợp.

Lệnh chạy trong một cửa sổ PowerShell khác sẽ không tự có các biến vừa đặt ở cửa sổ này. Tương tự, terminal có biến không có nghĩa là một IDE, container hoặc scheduler đã có chúng. Xác nhận sự hiện diện bằng tên biến, không in toàn bộ giá trị hoặc dump mọi biến môi trường ra log.

Trong nhánh Core được chọn, bài không dựa vào việc tự động đọc `.env`. Nếu dự án sử dụng tệp `.env`, phải xác định rõ công cụ nào nạp tệp và thời điểm nạp; hành vi tự động này phụ thuộc nhánh/phiên bản dbt. Chỉ đổi đuôi tệp hoặc đặt `.env` cạnh mã SQL không đủ để chứng minh credential đã đến được tiến trình dbt.

Trước khi chạy, kiểm tra giá trị schema theo quy ước lab:

```powershell
if ($env:DBT_LAB_SCHEMA -notmatch '^dbt_[a-z][a-z0-9_]{0,50}$') {
    throw 'Schema khong dung quy uoc phat trien cua lab'
}
```

Điều kiện này chỉ phát hiện một số lỗi đặt tên; nó không chứng minh schema có quyền đúng hoặc không chứa dữ liệu quan trọng. Với tên ví dụ `dbt_lan`, hãy đối chiếu thêm việc schema thuộc vùng được cấp cho bạn.

Sau buổi thực hành, có thể bỏ secret khỏi phiên shell đang dùng:

```powershell
Remove-Item Env:\DBT_ENV_SECRET_LAB_PASSWORD -ErrorAction SilentlyContinue
Remove-Variable labCredential -ErrorAction SilentlyContinue
```

Các thao tác trên không phải cam kết xóa mọi bản sao credential khỏi bộ nhớ hoặc hệ thống khác. Việc giới hạn thời hạn, quyền và khả năng thu hồi credential vẫn thuộc cơ chế quản lý danh tính của môi trường.

## 10. Phân biệt môi trường thực thi với target dữ liệu

Từ “môi trường” có thể chỉ ba lớp:

| Lớp | Ví dụ thay đổi | Hệ quả có thể xảy ra |
|---|---|---|
| Môi trường phần mềm | Python, Core, adapter, thư viện, hệ điều hành | Cách phân tích dự án và thực thi có thể thay đổi |
| Ngữ cảnh tiến trình | Thư mục hiện hành, biến môi trường, CA, mạng | Cùng executable nhưng không tìm thấy cấu hình hoặc không kết nối được |
| Môi trường dữ liệu | Host, tài khoản, database/schema, nguồn dữ liệu | Cùng mã SQL nhưng đọc/ghi sang tài nguyên khác |

Một tên target không đóng gói đầy đủ cả ba lớp. Chẳng hạn `--target dev` không chuyển Python sang phiên bản phát triển, không đổi Git branch và không tự nạp secret từ kho riêng. Ngược lại, đổi Git branch cũng không đổi database đích.

Thiết kế tham khảo cho ba ngữ cảnh:

| Thuộc tính | Phát triển | CI | Production |
|---|---|---|---|
| Mã nguồn | Nhánh cá nhân | Commit đang kiểm tra | Commit/tag đã được duyệt |
| Danh tính | Tài khoản phát triển | Tài khoản dịch vụ CI | Tài khoản dịch vụ vận hành |
| Đích ghi | Schema riêng của người dùng | Schema riêng theo lần kiểm tra | Schema phục vụ được quản lý |
| Nguồn đọc | Nguồn được phép, có thể đã giảm dữ liệu | Fixture hoặc nguồn kiểm thử xác định | Nguồn chính thức theo hợp đồng dữ liệu |
| Cấp secret | Cơ chế local được chấp thuận | Secret store của CI | Secret store của môi trường vận hành |
| Vòng đời | Có thể giữ để phát triển | Có thời hạn và chủ thể dọn tài nguyên | Theo chính sách vận hành và phục hồi |

Ví dụ CI có thể sử dụng schema `dbt_ci_482_2`, trong đó quy ước nội bộ biểu diễn yêu cầu thay đổi số 482, lần chạy số 2. Đây là tên giả định, không phải định dạng bắt buộc của dbt. Việc dọn schema phải dựa trên nhãn sở hữu, phạm vi và thời hạn rõ ràng; không xóa theo một tiền tố quá rộng trên database dùng chung.

Để tránh phải cung cấp secret cho các target không liên quan trong một tệp nhiều môi trường, có thể dựng `profiles.yml` riêng cho từng runner. Các tệp dùng cùng tên profile `de_lab`, nhưng chỉ chứa output phù hợp và nhận biến trong phạm vi runner đó. Nếu chọn một tệp nhiều target, cần kiểm chứng cách render biến của đúng phiên bản, thay vì giả định target không chọn sẽ không bao giờ được xử lý cấu hình.

## 11. Tạo model xác minh không phụ thuộc bảng nguồn

Tạo `models/setup/environment_smoke.sql`:

```sql
select
    cast(1 as integer) as smoke_id,
    cast('ready' as text) as setup_state
```

Tên tệp là tên model `environment_smoke`. Với cấu hình mặc định của bài, model sẽ được tạo thành view trong target schema. Không có `ref()` hoặc `source()` trong model này nên chưa cần dựng bảng đầu vào. Cách chọn này giúp khoanh vùng: nếu model thất bại, nguyên nhân chưa phải dữ liệu nguồn đến muộn hoặc hợp đồng cột nguồn bị thay đổi.

Tạo `models/setup/setup_models.yml`:

```yaml
version: 2

models:
  - name: environment_smoke
    description: Xac minh kha nang tao va doc mot view trong schema phat trien.
    columns:
      - name: smoke_id
        description: Khoa cua dong kiem tra duy nhat.
        data_tests:
          - not_null
          - unique
      - name: setup_state
        description: Gia tri hang dung de kiem tra noi dung.
```

Ở đây, `version: 2` thuộc định dạng tệp thuộc tính YAML, tiếp tục không phải phiên bản runtime. `data_tests` gắn các kiểm tra dữ liệu với model; `not_null` và `unique` là hai kiểm tra generic có sẵn. Xem [Data tests property](https://docs.getdbt.com/reference/resource-properties/data-tests).

Hai kiểm tra trên chưa đủ chứng minh view có đúng một dòng. Một relation rỗng có thể không chứa giá trị null hoặc trùng lặp mà vẫn không đáp ứng mục tiêu của lab. Vì vậy, thêm `tests/assert_environment_smoke.sql`:

```sql
with inspected as (
    select
        count(*) as observed_rows,
        coalesce(
            sum(
                case
                    when smoke_id = 1 and setup_state = 'ready' then 1
                    else 0
                end
            ),
            0
        ) as valid_rows
    from {{ ref('environment_smoke') }}
)

select *
from inspected
where observed_rows <> 1
   or valid_rows <> 1
```

Đây là một singular data test: truy vấn trả về các trường hợp vi phạm. Với đúng một dòng `(1, 'ready')`, nó không trả dòng vi phạm. Khi relation rỗng, có hai dòng hợp lệ giống nhau hoặc giá trị không đúng, phần tổng hợp trả ra một dòng vi phạm.

`ref()` giúp dbt biết test phụ thuộc vào model và giải quyết tên relation theo cấu hình hiện tại. Chưa cần một package bên ngoài cho ví dụ này, nên cũng chưa cần thêm bước tải package dbt.

## 12. Hiểu tác động của từng lệnh trước khi xác minh

| Lệnh | Câu hỏi chính được trả lời | Giới hạn cần nhớ |
|---|---|---|
| `dbt --version` | Đang gọi runtime và adapter nào? | Không thử kết nối hoặc quyền dữ liệu |
| `dbt parse` | Dự án có thể được đọc và phân tích không? | Không chứng minh SQL chạy được trên database |
| `dbt debug` | Cấu hình và kết nối có hoạt động không? | Chưa chứng minh quyền xây dựng mọi model |
| `dbt compile --select ...` | SQL được dựng ra cho lựa chọn là gì? | Có thể dùng kết nối và thực thi truy vấn phục vụ biên dịch |
| `dbt run --select ...` | Model đã chọn có được materialize không? | Không tự chạy toàn bộ test |
| `dbt test --select ...` | Các kiểm tra đã khai báo cho phạm vi chọn có đạt không? | Data test thường cần relation đã tồn tại |
| `dbt build --select ...` | Các tài nguyên được chọn có xây dựng/kiểm tra theo DAG không? | Có thể tác động nhiều loại tài nguyên hơn `run` |
| `dbt deps` | Các package dbt khai báo có được tải/cài vào dự án không? | Không cài adapter Python và không kiểm tra kết nối dữ liệu |

`parse` phục vụ đọc và kiểm tra cấu trúc dự án; đây là bước phù hợp khi cần phân tích dự án mà không kết nối warehouse. `compile` không phải cam kết hoạt động offline: introspection hoặc macro có thể thực thi truy vấn. Biên dịch cũng không phải bước bắt buộc trước `run`, vì lệnh xây dựng tự xử lý biên dịch. Xem [dbt parse](https://docs.getdbt.com/reference/commands/parse) và [dbt compile](https://docs.getdbt.com/reference/commands/compile).

`run` xây dựng model; `test` thực thi các kiểm tra được chọn; `build` phối hợp model, test và các tài nguyên được hỗ trợ theo thứ tự phụ thuộc. Không dùng `build` toàn dự án chỉ để kiểm tra một kết nối mới khi chưa biết phạm vi tài nguyên. Tham chiếu [dbt run](https://docs.getdbt.com/reference/commands/run), [dbt test](https://docs.getdbt.com/reference/commands/test) và [dbt build](https://docs.getdbt.com/reference/commands/build).

Có hai hệ phụ thuộc cần tách biệt: `pip` quản lý runtime/adapter và thư viện Python; `dbt deps` quản lý package của dự án dbt theo khai báo tương ứng. Cài một package macro không làm xuất hiện adapter PostgreSQL. Xem [dbt deps](https://docs.getdbt.com/reference/commands/deps).

Với dự án lấy từ nguồn khác, cần hiểu model, hook và macro trước khi gọi lệnh có kết nối. Một selector nhỏ giới hạn tài nguyên được chọn, nhưng không có nghĩa mọi hành vi cấp dự án hoặc mã macro đều bị loại bỏ. Trong lab này, chỉ sử dụng các tệp tối thiểu đã trình bày và không khai báo hook.

## 13. Quy trình xác minh theo từng lớp

### 13.1. Chỉ rõ executable, dự án, profile và target

Trong đúng cửa sổ PowerShell đã cấp biến môi trường, đứng tại gốc dự án rồi khai báo:

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$common = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_lab',
    '--target', 'dev'
)
```

`--profiles-dir` nhận **thư mục chứa** `profiles.yml`, không nhận đường dẫn tới chính tệp. Khi đường dẫn chứa khoảng trắng, cách truyền mảng tham số trên giữ mỗi đường dẫn thành một đối số. Không ghép tất cả thành một chuỗi rồi yêu cầu shell diễn giải lại.

Khai báo `$common` là tiện ích của PowerShell trong bài, không phải một biến nội tại của dbt. Khi mở phiên shell mới, phải cấp lại ngữ cảnh cần thiết. Việc chỉ rõ các đường dẫn giúp loại bớt phụ thuộc vào cơ chế tìm kiếm mặc định. Tham chiếu [Profile location](https://docs.getdbt.com/docs/local/profiles.yml).

### 13.2. Đọc và phân tích dự án

```powershell
& $dbt parse @common
if ($LASTEXITCODE -ne 0) { throw 'dbt parse that bai' }
```

Nếu lỗi, đọc nhóm nguyên nhân: YAML thụt dòng sai, tên profile không khớp, thiếu biến, yêu cầu phiên bản không thỏa hoặc đường dẫn sai. Chưa chuyển sang chỉnh firewall nếu lỗi xuất hiện trước khi có bước thử kết nối.

Parse đạt chỉ chứng minh dự án đã qua lớp phân tích tương ứng. Những tên bảng hoặc hàm SQL không hợp lệ trên PostgreSQL vẫn có thể cần đến bước biên dịch/thực thi mới được phát hiện đầy đủ.

### 13.3. Xác minh kết nối

```powershell
& $dbt debug @common
if ($LASTEXITCODE -ne 0) { throw 'dbt debug that bai' }
```

Đọc các đường dẫn và thông tin phiên bản trong kết quả; xác nhận dbt đã dùng đúng tệp chứ không chỉ tìm dòng báo thành công. `dbt debug` là lệnh kiểm tra cấu hình/kết nối; `--debug` là tùy chọn tăng chi tiết log, hai khái niệm này khác nhau. Xem [dbt debug](https://docs.getdbt.com/reference/commands/debug).

Kết nối thành công có thể đồng tồn tại với lỗi thiếu quyền tạo view. Không suy ra quyền ghi chỉ từ việc tài khoản chạy được một truy vấn kiểm tra kết nối.

### 13.4. Biên dịch model được chọn và xem SQL

```powershell
& $dbt compile @common --select environment_smoke
if ($LASTEXITCODE -ne 0) { throw 'dbt compile that bai' }
```

Mở SQL biên dịch của model trong `target/compiled/`, đối chiếu với hai cột hằng số đã định nghĩa. Đồng thời đối chiếu tên relation đích được giải quyết trong artifact khi có. Nếu thấy schema hoặc database ngoài phạm vi lab, dừng trước bước tạo relation và sửa cấu hình.

Trong dự án lớn, cũng cần xem các cấu hình schema/database/alias và macro đặt tên. Một file SQL đơn giản không cho thấy toàn bộ cách đặt tên relation.

### 13.5. Tạo model rồi chạy kiểm tra dữ liệu

Chỉ tiếp tục khi database/schema và danh tính đã được xác nhận đúng:

```powershell
& $dbt run @common --select environment_smoke
if ($LASTEXITCODE -ne 0) { throw 'dbt run that bai' }

& $dbt test @common --select environment_smoke
if ($LASTEXITCODE -ne 0) { throw 'dbt test that bai' }
```

Trong đúng dự án tối thiểu của bài, kỳ vọng có một model view và ba data test đã trình bày. Đây là kỳ vọng kiểm tra, không phải log kết quả đã được chạy. Đọc số tài nguyên thực sự được chọn và kết quả từng tài nguyên. Một thông báo không chọn được node không được coi là bằng chứng hoàn tất lab.

Có thể kiểm tra view qua SQL client được cấp, bằng cùng tài khoản hoặc danh tính quan sát được phép:

```sql
select current_database() as connected_database,
       current_user as connected_user;

select smoke_id, setup_state
from dbt_lan.environment_smoke;
```

Trong client PostgreSQL, phải kết nối trước vào database `analytics_lab`; truy vấn relation dùng `schema.relation`. Không áp dụng máy móc cách viết tên ba thành phần từ một warehouse khác vào truy vấn PostgreSQL.

Kết quả nội dung mong đợi:

| smoke_id | setup_state |
|---|---|
| 1 | ready |

Nếu bạn dùng schema được cấp khác `dbt_lan`, thay tên trong truy vấn kiểm tra cho đúng. Khi cả tạo view và test đều thành công, kết luận được giới hạn ở model, quyền, target và thời điểm vừa kiểm tra.

### 13.6. Khi chuyển sang một bước `build`

Sau khi hiểu các lớp kiểm tra, có thể dùng một invocation gộp cho đúng phạm vi:

```powershell
& $dbt build @common --select environment_smoke
if ($LASTEXITCODE -ne 0) { throw 'dbt build that bai' }
```

Không cần chạy cả chuỗi trên nhiều lần nếu mục tiêu xác minh đã đạt và không có thay đổi mới. Chuỗi tách `run` rồi `test` hữu ích khi học hoặc chẩn đoán; `build` hữu ích khi muốn phối hợp xây dựng và kiểm tra trong một lần gọi. Trong production, lựa chọn lệnh phải phù hợp thiết kế pipeline, không được suy ra chỉ từ bài lab.

## 14. Kiểm soát schema và cách tham chiếu nguồn

Một bẫy phổ biến là hiểu cấu hình custom schema như thao tác thay thế hoàn toàn schema target. Với cách tạo schema mặc định của dbt, custom schema thường được ghép sau target schema. Ví dụ:

| Target schema | Custom schema trên model | Schema kết quả mặc định |
|---|---|---|
| `dbt_lan` | Không cấu hình | `dbt_lan` |
| `dbt_lan` | `staging` | `dbt_lan_staging` |
| `dbt_ci_482_2` | `staging` | `dbt_ci_482_2_staging` |

Quy tắc này giữ vùng phát triển của các người dùng tách biệt. Một dự án có thể thay đổi bằng macro tạo schema, vì vậy phải đọc quy tắc thực tế trước khi kết luận tên đích. Không bỏ phần target schema chỉ để có tên ngắn hơn mà chưa đánh giá va chạm giữa các người dùng. Xem [Custom schemas](https://docs.getdbt.com/docs/build/custom-schemas).

Lab không đặt custom schema, nên không cần quyền tạo thêm schema `dbt_lan_staging`. Khi bổ sung tầng staging/mart, người quản trị và nhóm phát triển phải thống nhất schema nào được tạo sẵn, schema nào tài khoản dbt được phép tạo và ai chịu trách nhiệm dọn dẹp.

Ngoài đích ghi, nguồn đọc cũng cần được xác định riêng. Chuyển đích ghi từ production sang một schema CI không tự chuyển mọi bảng nguồn sang dữ liệu kiểm thử. Một model có tên nguồn viết cố định vẫn có thể đọc dữ liệu chính thức. Điều này liên quan cả chi phí, quyền và khả năng tái lập kết quả.

Khi nâng lab thành dự án nghiệp vụ, nên khai báo nguồn qua cơ chế source của dbt và kiểm soát mapping database/schema theo môi trường. Trước một lần chạy, cần trả lời đồng thời: “ghi ở đâu?” và “đọc từ đâu?”. Model hằng số của bài chỉ kiểm tra phần thiết lập; nó chưa xác minh hợp đồng nguồn, độ mới hay lineage từ hệ thống vận hành.

## 15. Cấu hình song song, mạng và timeout theo ngân sách

`threads` giới hạn mức song song của công việc dbt theo đồ thị phụ thuộc. Đặt `threads: 8` không bảo đảm luôn có tám model chạy cùng lúc: các node còn chờ phụ thuộc hoặc nền tảng dữ liệu có thể đang xếp hàng. Tăng threads cũng làm tăng áp lực lên nền tảng dùng chung. Xem [Using threads](https://docs.getdbt.com/docs/running-a-dbt-project/using-threads).

Ví dụ giả định có chuỗi A → B → C. Chỉ tăng threads không rút ngắn sự phụ thuộc bắt buộc giữa ba model. Ngược lại, nếu A, B, C độc lập và đều quét dữ liệu lớn, chạy song song có thể tăng tranh chấp CPU, I/O hoặc bộ nhớ. Quyết định cần dựa trên số node sẵn sàng, hạn mức truy vấn và tải đang dùng chung.

Với một model hằng số, lab không cung cấp phép đo có ý nghĩa để tối ưu threads. Giá trị `2` chỉ là điểm bắt đầu nhỏ. Sau này, đo trên tải đại diện và ghi lại cả thời gian chạy lẫn tải nền tảng; không đánh giá cấu hình chỉ qua thời gian của một lần chạy đơn lẻ.

`connect_timeout` liên quan bước mở kết nối, không phải cam kết hủy mọi truy vấn sau cùng số giây. Timeout truy vấn, giới hạn job và hành vi hủy phải được xác định theo adapter, driver, database và hệ thống điều phối. Khi scheduler báo job timeout, cần xác minh truy vấn trên database có thực sự đã dừng hay vẫn tiếp tục.

Đối với lỗi kết nối, kiểm tra từ lớp nền lên: tên host và DNS, tuyến mạng/cổng, TLS, xác thực, rồi quyền vào database. Một port mở không chứng minh chứng thư hợp lệ; một mật khẩu đúng không khắc phục được tuyến mạng bị chặn.

## 16. Lưu bằng chứng để tái lập và đưa vào điều phối

Một lần chạy đáng tin cậy cần nhiều hơn ảnh chụp dòng cuối của terminal. Tối thiểu nên ghi nhận:

| Nhóm bằng chứng | Nội dung cần có | Mục đích |
|---|---|---|
| Mã nguồn | Commit hoặc định danh gói triển khai, tình trạng thay đổi local | Biết chính xác mã nào được dùng |
| Runtime | Python đầy đủ, Core, adapter và bộ phụ thuộc đã khóa | Tái lập lớp thực thi |
| Cấu hình | Đường dẫn dự án/profile, tên profile/target, bản template đã duyệt | Biết cấu hình nào được nạp |
| Phạm vi dữ liệu | Endpoint được phép ghi nhận, database/schema, danh tính hoặc vai trò đã che thích hợp | Đối chiếu đúng nguồn/đích và quyền |
| Lựa chọn thực thi | Lệnh, selector, biến không nhạy cảm, tham số có ảnh hưởng | Phân biệt kiểm tra một model với toàn dự án |
| Kết quả | Exit code, kết quả từng node, thời điểm và invocation | Phân biệt đạt, lỗi, bỏ qua hoặc không chọn tài nguyên |
| Giới hạn kết luận | Chỉ smoke model; chưa đọc nguồn thật, chưa đo hiệu năng | Tránh mở rộng kết luận quá bằng chứng |

Trong các invocation có sinh `run_results.json`, artifact này lưu thông tin theo node như trạng thái và thời gian thực thi; có thể đối chiếu `unique_id` với thông tin trong manifest. Không coi một trạng thái biên dịch thành công là trạng thái materialize thành công. Xem [Run results JSON](https://docs.getdbt.com/reference/artifacts/run-results-json).

Các lệnh nối tiếp có thể ghi lại artifact trong cùng thư mục `target/`. Nếu cần giữ bằng chứng của cả `run` và `test`, lưu bản sao có định danh invocation sau từng bước hoặc cấu hình thư mục artifact riêng theo quy trình. Không chờ đến cuối chuỗi rồi giả định tệp hiện tại còn chứa nguyên kết quả của mọi invocation trước đó.

Mẫu biên bản dưới đây cố ý chưa điền kết quả, vì kết quả chỉ có sau khi thực hành:

```yaml
exercise: de_dbt_environment_setup
source_revision: '<commit-hoac-ma-phien-ban-thuc-te>'
python_version: '<phien-ban-day-du-da-quan-sat>'
dbt_core_version: '1.10.13'
adapter_package: 'dbt-postgres'
adapter_version: '1.9.1'
dependency_record: 'requirements.lock.txt'
profile: 'de_lab'
target: 'dev'
database: 'analytics_lab'
schema: 'dbt_lan'
selected_model: 'environment_smoke'
parse_result: '<chua-chay-hoac-ket-qua-thuc-te>'
connection_result: '<chua-chay-hoac-ket-qua-thuc-te>'
model_result: '<chua-chay-hoac-ket-qua-thuc-te>'
data_test_result: '<chua-chay-hoac-ket-qua-thuc-te>'
observed_invocation: '<dinh-danh-thuc-te-neu-co>'
conclusion_scope: 'Mot view hang so trong schema phat trien; chua xac minh nguon nghiep vu'
```

Không đưa password, token, private key hoặc bản dump môi trường vào biên bản. Artifact cũng cần được phân loại trước khi chia sẻ: SQL biên dịch và metadata có thể chứa tên bảng, cấu trúc nghiệp vụ hoặc giá trị đã được render.

Khi chuyển sang Airflow, một scheduler khác hoặc dịch vụ CI, giữ nguyên hợp đồng chạy thay vì chỉ sao chép `dbt run` vào một task. Task cần có image/môi trường đã khóa, thư mục làm việc rõ ràng, cơ chế cấp secret, tuyến mạng và nơi lưu artifact. Scheduler phải nhận exit code và trạng thái phù hợp để báo lỗi; một tiến trình kết thúc không tự có nghĩa là dữ liệu đúng.

Cũng cần ngăn hai job cùng ghi một schema mà không có thiết kế đồng thời. Retry của scheduler có thể gọi lại câu lệnh sau khi một phần công việc đã hoàn thành. Mức an toàn của việc chạy lại phụ thuộc materialization, hook, nguồn và cơ chế giao dịch của nền tảng; bài thiết lập chưa chứng minh tính đúng của một chiến lược retry cho pipeline nghiệp vụ.

## 17. Khoanh vùng lỗi bằng bằng chứng

| Biểu hiện | Nhóm nguyên nhân cần kiểm tra trước | Hành động có ích |
|---|---|---|
| Không tìm thấy `dbt` | Sai executable hoặc chưa cài vào môi trường mong muốn | Gọi đường dẫn trong `.venv`, xem lại bước cài |
| Core/adapter khác mốc đã định | Dùng nhầm môi trường hoặc bộ phụ thuộc khác | So sánh đường dẫn, `--version` và bản khóa |
| Không có adapter `postgres` | Thiếu gói adapter trong môi trường đang gọi | Kiểm tra cài đặt `dbt-postgres` của đúng interpreter |
| Không tìm thấy profile `de_lab` | Sai tên profile hoặc sai thư mục cấu hình | Đối chiếu `profile` với khóa YAML và `--profiles-dir` |
| Lỗi YAML/Jinja hoặc biến chưa đặt | Cấu hình chưa render được | Kiểm tra thụt dòng, dấu nháy và tên biến trong đúng tiến trình |
| Sai kiểu số cho port/threads | Giá trị vẫn là chuỗi hoặc dữ liệu nhập sai | Kiểm tra phép chuyển kiểu và giá trị được cấp |
| Connection timeout/refused | Sai endpoint, cổng, route hoặc dịch vụ chưa sẵn sàng | Kiểm tra mạng từ chính runner, không chỉ từ laptop khác |
| Lỗi chứng thư hoặc tên host | CA, tên miền hoặc chế độ TLS không phù hợp | Đối chiếu chứng thư và hợp đồng kết nối |
| Authentication failed | Sai danh tính/secret hoặc chính sách xác thực | Kiểm tra credential được cấp mà không in secret |
| Debug đạt nhưng tạo view bị từ chối | Thiếu quyền database/schema hoặc quyền trên đối tượng liên quan | Xác nhận danh tính và quyền cho đúng schema |
| Không tìm thấy model được chọn | Sai tên, model nằm ngoài đường dẫn hoặc chưa được phát hiện | Đối chiếu tên tệp, đường dẫn và phạm vi lựa chọn |
| Model chạy nhưng test không đạt | Relation không đáp ứng kiểm tra đã khai báo | Xem test vi phạm, nội dung relation và artifact đúng invocation |
| CI ghi đè kết quả của nhau | Các runner dùng chung đích ghi | Cấp schema/đích riêng và kiểm tra chính sách đồng thời |
| Cấu hình đúng trên máy, lỗi trên runner | Khác môi trường phần mềm hoặc ngữ cảnh tiến trình | So sánh phiên bản, biến, CA, thư mục và tuyến mạng |

Không thay nhiều lớp cùng lúc khi chưa có bằng chứng. Chẳng hạn khi lỗi “profile không tồn tại”, hãy sửa đường dẫn/tên profile trước, rồi gọi lại đúng bước thất bại. Nếu đồng thời đổi runtime, password, schema và TLS, kết quả mới sẽ khó giải thích và khó tái lập.

Khi cần nhờ người khác hỗ trợ, gửi thông báo lỗi đã được xử lý thông tin nhạy cảm, bước/lệnh thất bại, phiên bản, target, đường dẫn cấu hình và phạm vi đã kiểm tra. Giữ nguyên phần mã lỗi và ngữ cảnh kỹ thuật có ích. Không chỉ gửi một câu “dbt không chạy”.

## 18. Bài thực hành tự triển khai

### Bài A — Dựng một môi trường phát triển có thể giải thích được

Bạn được cấp một PostgreSQL phục vụ lab với database `analytics_lab`, schema `dbt_lan`, tài khoản phát triển và thông tin CA. Nếu chưa được cấp tài nguyên tương ứng, thực hiện phần thiết kế cấu hình trên giấy và ghi rõ bước kết nối chưa thực hiện; không tự thay bằng credential production.

Yêu cầu:

1. Dựng cấu trúc dự án tối thiểu, bộ phụ thuộc và profile như bài hướng dẫn.
2. Chỉ ra ba vị trí phải khớp tên: tên dự án trong cấu hình model, tên profile giữa hai tệp và tên target được chọn.
3. Xác nhận secret không nằm trong SQL, `dbt_project.yml` hoặc mẫu cấu hình được commit.
4. Thực hiện các bước xác minh phù hợp quyền được cấp, dừng khi một bước thất bại và ghi lại nguyên nhân.
5. Đối chiếu view mong đợi và ba data test của dự án tối thiểu.
6. Lập biên bản có phiên bản, cấu hình, phạm vi, kết quả thật và giới hạn kết luận.

Tiêu chí tự đánh giá: một người khác đọc biên bản có thể biết phải dùng mã nguồn và môi trường nào, kết nối bằng phạm vi quyền nào, chạy model nào và vì sao bạn kết luận bước thiết lập đã đạt hoặc chưa đạt.

### Bài B — Phát hiện lỗi trong cấu hình giả định

Một đồng nghiệp gửi hai tệp sau và nói đã cài đúng adapter:

```yaml
# dbt_project.yml
name: de_dbt_lab
version: '1.0.0'
config-version: 2
profile: de_lab
models:
  de_dbt_lab:
    +materialized: view
    +schema: staging
```

```yaml
# profiles.yml
de_labs:
  target: dev
  outputs:
    dev:
      type: postgres
      host: lab-host.example.invalid
      port: 5432
      dbname: analytics_lab
      user: dbt_learner
      password: "{{ env_var('DBT_ENV_SECRET_LAB_PASSWORD') }}"
      schema: dbt_lan
      threads: 2
```

Giả sử bài chỉ dùng cách tạo schema mặc định của dbt. Hãy trả lời trước khi chạy:

1. Lỗi liên kết nào ngăn dự án tìm được profile?
2. Sau khi sửa đúng tên profile, model dự kiến nằm ở schema nào?
3. Có thể kết luận tài khoản có quyền tạo model ở schema đó chỉ từ `debug` đạt không?
4. Vì sao host trong đoạn này phải được thay bằng endpoint được cấp?
5. Có được kết luận cấu hình TLS đã đáp ứng yêu cầu chỉ vì đoạn mẫu không báo lỗi YAML không?

Đây là đoạn cấu hình dành để phân tích, không phải bản thay thế cho cấu hình thực hành có TLS ở phần trước.

### Bài C — Tách hai lần CI chạy đồng thời

Giả định có hai runner kiểm tra cùng commit. Cả hai dùng tài khoản dịch vụ được phép ghi trong vùng CI, cùng database kiểm thử và cùng mã nguồn. Runner thứ nhất dành cho yêu cầu thay đổi 482, lần chạy 1; runner thứ hai cho yêu cầu thay đổi 483, lần chạy 1.

Hãy thiết kế:

- Hai schema đầu ra khác nhau theo một quy ước bạn nêu rõ.
- Cách cấp biến môi trường để mỗi runner nhận đúng schema, credential và cấu hình của mình.
- Cách chỉ ra profile/target và đường dẫn trong câu lệnh mà không phụ thuộc cấu hình trên máy cá nhân.
- Cách lưu artifact để kết quả runner sau không làm mất bằng chứng của runner trước.
- Một quy tắc dọn tài nguyên kiểm thử có phạm vi sở hữu rõ ràng.

Sau đó trả lời: nếu cả hai runner ghi riêng schema nhưng model đọc trực tiếp nguồn production, bạn đã chứng minh hai lần kiểm tra sử dụng dữ liệu kiểm thử cô lập hay chưa?

### Bài D — Đánh giá một kết luận quá rộng

Một biên bản ghi: “`debug` thành công, vì vậy ingestion đầy đủ, model nghiệp vụ chính xác và có thể triển khai production”.

Hãy tách thành ba nhóm: bằng chứng hiện có, điều chưa được kiểm tra và bước tiếp theo phù hợp. Không bổ sung kết quả giả định thành công cho các bước chưa chạy.

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

Kết quả đạt không chỉ là có một thư mục `.venv`. Cần đối chiếu executable, phiên bản, tên dự án/profile/target, phạm vi database/schema và kết quả xây dựng/kiểm tra thực tế. Với các tệp đã trình bày và không thêm tài nguyên khác, nội dung kỳ vọng là một view trả đúng một dòng `(1, 'ready')`; các data test gồm `not_null`, `unique` và singular test kiểm tra số dòng/nội dung.

Nếu không có tài nguyên hoặc quyền thực hành, đáp án đúng là một thiết kế hoàn chỉnh cùng trạng thái “chưa xác minh kết nối/thực thi”. Việc viết cấu hình đầy đủ không được đổi thành một kết quả chạy thành công trên biên bản.

### Đối chiếu bài B

1. `profile: de_lab` tham chiếu một khóa không tồn tại vì tệp kết nối đang dùng `de_labs`. Hai tên phải khớp chính xác; sửa tên theo thiết kế thống nhất.
2. Khi quy tắc mặc định còn nguyên, target schema `dbt_lan` và custom schema `staging` tạo ra `dbt_lan_staging`.
3. Chưa thể kết luận quyền tạo model. Kết nối thành công cần được tiếp nối bằng kiểm tra tạo/đọc relation trong đúng vùng được cấp. Đặc biệt, quyền trên `dbt_lan` chưa chắc đáp ứng schema ghép mới.
4. `lab-host.example.invalid` là tên minh họa có chủ đích, không phải dịch vụ đã được cấp. Cần endpoint có thể truy cập từ runner thực tế.
5. Chưa thể kết luận về TLS. YAML hợp lệ không kiểm chứng danh tính máy chủ, CA, chế độ xác minh hoặc chính sách kết nối. Phải thiết lập và kiểm tra đúng yêu cầu môi trường.

### Đối chiếu bài C

Có thể chọn `dbt_ci_482_1` và `dbt_ci_483_1`. Mỗi runner nhận `DBT_LAB_SCHEMA` riêng nếu tái sử dụng template biến của bài; tên biến chỉ là giao diện cấu hình. Template CI cần output `ci` và câu lệnh chọn `--target ci`, hoặc một thiết kế khác có tên rõ ràng và nhất quán. Không giả định tệp local chỉ có output `dev` tự nhiên sẽ dùng được target `ci`.

Đường dẫn dự án và cấu hình được runner cung cấp rõ ràng. Credential được cấp qua secret store của CI, không lấy từ profile trong thư mục người dùng trên một máy phát triển. Artifact được lưu theo mã job/invocation riêng. Chính sách dọn kiểm tra schema thuộc đúng vùng CI, đúng chủ sở hữu và hết thời hạn trước khi thực hiện thao tác xóa.

Hai schema đầu ra khác nhau mới giải quyết một phần va chạm ghi. Nguồn đọc vẫn phải được chỉ rõ. Nếu model còn đọc nguồn production, chưa chứng minh dữ liệu đầu vào được cô lập, cố định hoặc phù hợp quyền của bài kiểm tra. Để tái lập kết quả, cần thêm hợp đồng về snapshot/fixture hoặc phạm vi dữ liệu đầu vào phù hợp.

### Đối chiếu bài D

Bằng chứng hiện có là kết quả của lệnh kiểm tra cấu hình/kết nối trong một ngữ cảnh cụ thể. Cần ghi rõ runtime, profile/target, danh tính và thời điểm. Chưa có bằng chứng về độ đầy đủ ingestion, tính đúng nghiệp vụ, khả năng ghi mọi model, tải đại diện hoặc cơ chế triển khai/phục hồi production.

Bước tiếp theo cho mục tiêu thiết lập là xây dựng và kiểm tra một model nhỏ trong schema phát triển. Các mục tiêu ingestion và nghiệp vụ cần kiểm tra nguồn, đối soát, quy tắc dữ liệu và các tình huống liên quan riêng. Triển khai production cần bằng chứng và quy trình vận hành tương ứng; không mở rộng kết luận của smoke test sang các mục tiêu đó.

## 20. Tiêu chí bàn giao phần thiết lập

Một phần thiết lập có thể được bàn giao khi người nhận xác định được đồng thời:

- Phiên bản và executable được dùng, cùng cách dựng lại môi trường phần mềm.
- Cấu trúc dự án và quan hệ giữa tên dự án, profile và target.
- Nơi cấp credential, ai quản lý quyền và database/schema nào được phép đọc/ghi.
- Câu lệnh kiểm chứng có phạm vi rõ ràng, kết quả thực tế và vị trí bằng chứng.
- Khác biệt cần thiết giữa local, CI và production, bao gồm cả nguồn đọc.
- Những khả năng chưa được xác minh và người chịu trách nhiệm xử lý phần còn lại.

Nếu chỉ parse đạt, ghi trạng thái ở mức phân tích cấu hình. Nếu debug đạt, ghi mức kết nối. Nếu view và test của lab đạt, ghi khả năng tạo/đọc/kiểm tra đúng smoke model trong vùng phát triển. Cách mô tả này giúp nhóm Data Engineering đưa dbt vào chuỗi DataOps với bằng chứng rõ ràng trước khi mở rộng sang các model nghiệp vụ, nguồn lakehouse hoặc lịch chạy vận hành.