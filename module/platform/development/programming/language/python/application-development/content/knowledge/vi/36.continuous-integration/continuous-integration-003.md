# Cài đặt phụ thuộc tái lập và quản lý cache trong CI

> **Trọng tâm bài học:** Xác định đầu vào phụ thuộc đã duyệt và phân tích khóa cache bằng hồ sơ tĩnh của ứng dụng Python. **Nguyên tắc cốt lõi:** Cache chỉ cung cấp ứng viên để tăng tốc, không được quyết định tập phụ thuộc hay thay thế bằng chứng cài đặt và kiểm thử, kể cả khi khớp chính xác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt khai báo nhu cầu, tập phiên bản đã khóa, hash của tệp phân phối và cache.
- Giải thích vì sao phải tính cả phụ thuộc gián tiếp, nhóm công cụ kiểm thử và môi trường đích.
- Thiết kế khóa cache đủ phân biệt nhưng không thay đổi vô ích theo từng commit.
- Xử lý đúng ba tình huống: khớp chính xác, khôi phục một phần và không có cache.
- Đọc bản ghi tĩnh để xác định kết luận nào đã có bằng chứng và kết luận nào còn thiếu.

Một lần kiểm tra tích hợp liên tục (CI) không nên đổi tập thư viện chỉ vì chạy muộn hơn một ngày hoặc vì cache đã hết hạn. Với ứng dụng Python, từ công cụ dòng lệnh đến API, dịch vụ WSGI/ASGI và tác vụ nền, điều cần bảo toàn là **đầu vào cài đặt đã được duyệt**, không phải trạng thái còn sót lại trên máy chạy.

Bài này dùng pip để giải thích cơ chế, sau đó thiết kế khóa cache và đọc bằng chứng tĩnh. Mọi tên ứng dụng, gói `study-*`, dấu vân tay và bản ghi thực hành bên dưới đều là dữ liệu học tập tự tạo do nhóm giả định sở hữu. Không có gói thật cần tìm, không có workflow để kích hoạt. Không cài phụ thuộc, chạy kiểm thử, truy cập registry, dùng thông tin đăng nhập hay thao tác dịch vụ CI trong bài.

## Kiến thức cần có

Người học nên biết môi trường ảo, phụ thuộc trực tiếp/gián tiếp, tệp requirements và ý nghĩa cơ bản của CI. Không cần tài khoản CI hoặc quyền vận hành máy chạy.

## 1. Đặt tính đúng trước tốc độ

Xét một ứng dụng có ba nhóm phụ thuộc:

- **Runtime:** framework web, bộ điều khiển cơ sở dữ liệu, thư viện HTTP, máy chủ WSGI/ASGI hoặc thư viện CLI.
- **CI:** công cụ kiểm thử, đo độ bao phủ, phân tích kiểu và kiểm tra định dạng.
- **Build:** backend đóng gói cùng các công cụ cần để tạo wheel khi có bước xây dựng từ mã nguồn.

Chỉ khóa framework web mà để thư viện gián tiếp hoặc công cụ CI tự chọn phiên bản mới vẫn làm đầu vào thay đổi. Ngược lại, cache giữ được tệp cũ cũng không có nghĩa tệp đó là tập phụ thuộc mà lần kiểm tra hiện tại yêu cầu.

Mô hình mong muốn:

```text
Đầu vào đã duyệt + môi trường đích + chính sách công cụ
                         |
                         v
              Tập phụ thuộc phải cài
                         ^
                         |
Cache chỉ cung cấp ứng viên để giảm chi phí lấy hoặc tạo tệp
```

Một bất biến thiết kế hữu ích:

> Với cùng bộ đầu vào đã duyệt và cùng môi trường đích, cache nóng hoặc cache rỗng không được làm thay đổi tập phiên bản và tập tệp được chấp nhận.

Đây là yêu cầu thiết kế, không phải lời bảo đảm rằng mọi chương trình sẽ cho kết quả giống từng byte. Thời gian, hệ điều hành, thư viện hệ thống và dịch vụ ngoài vẫn có thể ảnh hưởng hành vi. Bài này tập trung vào đầu vào phụ thuộc của ứng dụng Python, không chứng minh toàn bộ bản phát hành tái tạo nhị phân tuyệt đối.

### Các mức tái lập khác nhau

| Mức | Câu hỏi cần trả lời | Bằng chứng tương ứng |
|---|---|---|
| Phiên bản | Tập tên gói và phiên bản có cố định không? | Danh sách đầy đủ đã khóa |
| Tệp phân phối | Các byte nào được phép dùng cho mỗi phiên bản? | Hash của từng tệp được duyệt |
| Môi trường | Tập tệp đó có phù hợp Python và nền tảng này không? | Hồ sơ interpreter, OS, kiến trúc, ABI |
| Xây dựng | Nếu phải build, đầu vào build đã được quản lý chưa? | Hồ sơ backend, công cụ, thư viện hệ thống |
| Hành vi | Ứng dụng có đáp ứng yêu cầu không? | Bằng chứng kiểm thử độc lập với cache |

Không suy từ một hàng lên tất cả các hàng còn lại. Đặc biệt, “cache hit” không trả lời bất kỳ câu hỏi nào về việc ứng dụng đã vượt qua kiểm thử.

## 2. Tách khai báo nhu cầu khỏi đầu vào cài đặt

### 2.1. Khai báo trực tiếp chưa phải một bản khóa

Ví dụ thuần văn bản, không dùng để cài:

```text
# requirements.in giả định: chỉ thể hiện ý định của nhóm
study-web>=2,<3
study-db>=4,<5
```

Các khoảng phiên bản để lại nhiều nghiệm. Giả sử `study-web` cần `study-core`, phiên bản của `study-core` cũng phải được xác định. Một danh sách khóa dùng cho CI cần mô tả đủ tập được chọn cho môi trường đích, không chỉ hai dòng trực tiếp.

Tài liệu pip phân biệt việc cố định phiên bản bằng `==`, bổ sung hash và đóng gói các wheel thành bộ cài. Tên `requirements-ci.lock` trong bài chỉ là quy ước của dự án cho một tệp requirements đã cố định, không hàm ý mọi tệp đuôi `.lock` có chung định dạng. [pip: Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/)

### 2.2. Quy trình quản lý bản khóa

Nên tách hai hoạt động:

1. **Thay đổi phụ thuộc:** chọn phiên bản theo chủ đích, ghi nhận công cụ tạo bản khóa, xem chênh lệch và duyệt đầu vào mới.
2. **Tiêu thụ phụ thuộc:** CI thông thường đọc đúng bản khóa đã duyệt, không âm thầm cập nhật nó để đạt trạng thái thành công.

Hồ sơ thay đổi nên trả lời: gói trực tiếp nào đổi, gói gián tiếp nào đổi theo, nhóm runtime/CI nào bị ảnh hưởng, những môi trường đích nào được hỗ trợ và vì sao hash được thêm hoặc bỏ. Giữ bản khóa cùng lịch sử mã nguồn giúp liên hệ một kết quả CI với đúng đầu vào của nó.

Có thể tạo snapshot phiên bản bằng `pip freeze`, nhưng snapshot từ môi trường làm việc lẫn nhiều dự án không phải một bản thiết kế tốt. Nó có thể chứa gói không thuộc ứng dụng, không thể hiện rõ ý định và tự nó không cung cấp hash tệp. Nếu dùng snapshot, phải biết nó được lấy từ môi trường nào và đã được rà soát ra sao. pip mô tả `freeze` là báo cáo những gì đã cài, không phải phép giải phụ thuộc hay quá trình tính bản khóa. [pip: freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/)

### 2.3. Không bỏ sót nhóm hoặc điều kiện môi trường

Một job kiểm thử cần runtime cộng công cụ kiểm thử. Một job kiểm tra kiểu có thể cần tập khác. Có thể dùng các tệp khóa riêng, hoặc một tập CI tổng hợp; quan trọng là tên job phải ánh xạ rõ sang bộ đầu vào thực sự được dùng.

Nếu có `-r` để tham chiếu requirements khác hoặc `-c` để áp dụng constraints, các tệp được tham chiếu cũng là đầu vào cần quản lý. Constraints chỉ giới hạn phiên bản khi gói được yêu cầu; việc ghi tên gói trong constraints không tự làm gói đó được cài. Vì vậy constraints không thay thế một danh sách cài đặt đầy đủ. [pip: Constraints Files](https://pip.pypa.io/en/stable/user_guide/#constraints-files)

Với nhiều phiên bản Python hoặc nhiều OS, phải xem cả environment marker, extras được chọn và wheel có sẵn cho từng đích. Đổi tên một bản khóa thành “universal” không chứng minh nó dùng được mọi nơi. Có thể chọn bản khóa riêng theo đích hoặc một bản khóa chứa các nhánh điều kiện được kiểm soát; cần ghi rõ phạm vi được bảo đảm.

## 3. Khóa phiên bản và xác minh tệp là hai việc khác nhau

Hai wheel có thể cùng tên dự án và phiên bản nhưng dành cho những nền tảng khác nhau. `==` trả lời “phiên bản nào”; hash trả lời “tệp nào”.

Trong chế độ `--require-hashes`, pip yêu cầu các requirement được cố định và có hash, kể cả phụ thuộc gián tiếp. Nên bật cờ rõ ràng trong hợp đồng cài đặt thay vì phụ thuộc vào việc ai đó tình cờ giữ lại một dòng hash. Có thể cho phép nhiều hash khi thật sự hỗ trợ nhiều tệp phân phối. Hash xác nhận sự trùng khớp với đầu vào đã duyệt, không tự chứng nhận chất lượng của mã. [pip: Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/)

Đoạn minh họa cú pháp sau **cố ý dùng placeholder, không phải bản khóa hợp lệ và không được chạy**:

```text
# Toàn bộ tên gói là giả định; các giá trị <...> không phải SHA-256 thật.
study-web==2.4.0 \
    --hash=sha256:<SHA256_CUA_WHEEL_WEB_DA_DUYET>
study-core==1.8.0 \
    --hash=sha256:<SHA256_CUA_WHEEL_CORE_DA_DUYET>
study-db==4.2.0 \
    --hash=sha256:<SHA256_CUA_WHEEL_DB_DA_DUYET>
```

Đầu vào thực phải chứa hash đầy đủ của chính các tệp được phép sử dụng, không phải hash của chuỗi tên gói. Không lấy hash của một tệp chưa xác minh rồi tự thêm vào bản khóa chỉ để loại bỏ lỗi. Chênh lệch hash là lý do dừng và kiểm tra nguồn gốc, không phải yêu cầu nới điều kiện chấp nhận.

### Hợp đồng cài đặt chỉ để đọc

Lệnh dưới đây minh họa cách ghép các ràng buộc; **không thực thi trong bài**, không có thư mục wheel thật được cung cấp:

```text
python -m pip install --require-hashes --only-binary=:all: --no-index --find-links=./approved-wheels -r requirements-ci.lock
```

Ý nghĩa theo tài liệu pip:

- `-r` đọc danh sách requirement đã chuẩn bị.
- `--only-binary=:all:` không dùng source distribution; thiếu wheel phù hợp thì thất bại.
- `--no-index` không dò package index; `--find-links` ở đây trỏ vào thư mục cục bộ.

`--no-index` không phải tường lửa: requirement dạng URL hoặc vị trí từ xa khác vẫn phải được loại trừ trong hợp đồng offline. Ví dụ giả định chỉ cho phép tên gói, phiên bản, hash và wheel cục bộ đã duyệt. [pip: install options](https://pip.pypa.io/en/stable/cli/pip_install/)

Trong hợp đồng wheel-only cục bộ này, thư mục `approved-wheels` phải đầy đủ ở mọi nhánh. Không dùng cache HTTP của pip thay cho một kho wheel offline. Việc khôi phục cache có thể không đem lại lợi ích ở cấu hình này; phải phân biệt cơ hội tăng tốc của từng chế độ cài đặt, không gán lợi ích chỉ từ chữ “hit”.

Chọn wheel-only là một chính sách minh họa, không phải yêu cầu phổ quát cho mọi dự án. Nếu ứng dụng bắt buộc build từ nguồn, cần quản lý riêng đầu vào build. pip có thể tạo môi trường build cô lập và lấy phụ thuộc build từ `build-system.requires` hoặc backend; khóa runtime không tự khóa toàn bộ quá trình này. Không giải quyết bằng cách tùy tiện tắt cơ chế cô lập. [pip: Build System Interface](https://pip.pypa.io/en/stable/reference/build-system/)

## 4. Chọn đúng thứ cần cache

### 4.1. Cache của pip không phải môi trường đã cài

pip có cache phản hồi HTTP và cache wheel được build cục bộ. Cache HTTP giảm truy cập lặp nhưng không bảo đảm không dùng mạng. Từ pip 23.3, cache HTTP mới dùng tên thư mục `http-v2`; cấu trúc nội bộ vẫn là chi tiết triển khai có thể đổi. Không thiết kế bài toán dựa vào việc tự đọc hoặc sửa các tệp nội bộ của cache. [pip: Caching](https://pip.pypa.io/en/stable/topics/caching/)

Cần phân biệt:

| Đối tượng | Vai trò | Quyết định trong thiết kế của bài |
|---|---|---|
| Cache tải/build của pip | Tăng tốc việc chuẩn bị phụ thuộc | Có thể khôi phục như nguồn ứng viên |
| `.venv` | Môi trường đã được cài ở vị trí cụ thể | Tạo lại, không dùng làm cache mặc định |
| Wheelhouse đã duyệt | Bộ wheel xác định, có manifest và vòng đời | Đầu vào offline được quản lý |
| Artifact ứng dụng | Sản phẩm đóng gói cần bàn giao/phát hành | Lưu theo quy trình artifact, không dựa vào cache |
| Báo cáo kiểm thử | Bằng chứng của một lần kiểm tra cụ thể | Gắn với lần kiểm tra, không tái dùng để bỏ qua kiểm thử |

Môi trường ảo được tài liệu Python coi là đối tượng có thể tái tạo, không được coi là thứ có thể di chuyển hoặc sao chép tự do. Đường dẫn interpreter và script trong môi trường là một lý do không nên mặc định nén `.venv` rồi dùng ở mọi job. [Python: venv](https://docs.python.org/3/library/venv.html)

### 4.2. Wheelhouse không phải một cache “may ra còn”

Một bộ đầu vào offline có thể được mô tả bằng manifest: tên tệp, phiên bản, nền tảng, hash, hồ sơ công cụ và bản khóa đi kèm. Nếu nó là đầu vào bắt buộc của lần phát hành, phải có chính sách lưu giữ và khả năng truy xuất phù hợp; không trông cậy cache chưa bị thu hồi. Wheelhouse có gói biên dịch thường phụ thuộc OS và kiến trúc. [pip: Installation Bundles](https://pip.pypa.io/en/stable/topics/repeatable-installs/#using-a-wheelhouse-aka-installation-bundles)

Trong mô hình này, cache chỉ là lớp tăng tốc bổ sung. Xóa cache hợp lệ không được làm mất bản khóa hoặc bộ artifact đã được lưu làm đầu vào chính thức.

### 4.3. Không nhầm hash nguồn và hash wheel build lại

Từ pip 23.1, cache wheel build cục bộ được dùng cả trong hash-checking mode; pip đối chiếu với hash của source distribution gốc khi dùng loại cache này. Vì vậy không thể suy rằng “hash nguồn hợp lệ” đồng nghĩa wheel được tái build luôn giống từng byte. Chính sách wheel-only với wheel đã duyệt giúp bài toán đầu vào hẹp hơn. [pip: Interaction with caching](https://pip.pypa.io/en/stable/topics/secure-installs/#interaction-with-caching)

## 5. Thiết kế khóa cache có chủ đích

Một khóa tốt mô tả **điều kiện tái sử dụng**, không mô tả duy nhất một lần chạy. Công thức đề xuất dưới đây là lựa chọn thiết kế của bài, không phải cú pháp của một nền tảng CI:

```text
K = namespace
    | pham_vi_tin_cay
    | he_dieu_hanh_va_ho_so_image
    | kien_truc
    | trien_khai_python_va_phien_ban
    | phien_ban_pip_va_chinh_sach_build
    | nhom_phu_thuoc
    | H(bo_dau_vao)
```

| Thành phần | Vì sao có mặt? |
|---|---|
| Namespace, ví dụ `pip-cache-v3` | Cho phép thay đổi chính sách cache có kiểm soát |
| Phạm vi tin cậy | Không trộn đầu vào từ các miền có quyền khác nhau |
| OS/image, kiến trúc | Tránh coi các môi trường nhị phân khác nhau là một |
| CPython/PyPy, phiên bản Python | Phân biệt interpreter và khả năng tương thích |
| pip, chính sách build/wheel | Ghi nhận công cụ và cách chuẩn bị tệp |
| Nhóm `runtime`, `ci`, `typecheck` | Tránh bỏ sót đầu vào theo mục đích job |
| Digest bộ đầu vào | Đổi khi nội dung liên quan thay đổi |

Với cache wheel đã build, cần xét thêm ABI, thư viện hệ thống và tùy chọn build nếu chúng làm thay đổi kết quả. Ví dụ trong bài chọn phân vùng chặt theo đầy đủ phiên bản Python để dễ kiểm tra. Đó là chính sách bảo thủ, không khẳng định mọi bản vá Python đều đòi cache pip riêng.

### 5.1. Hash những tệp nào?

Danh sách đầu vào phải xuất phát từ hợp đồng cài đặt của job:

- Bản khóa mà job tiêu thụ và các tệp requirements/constraints được tham chiếu.
- Cấu hình nhóm/extras/marker nếu nó ảnh hưởng tập được chọn.
- Hồ sơ công cụ và chính sách build liên quan.
- Metadata dự án nếu nó còn tham gia việc quyết định phụ thuộc trong job.

Để tính digest nhiều tệp, quy ước cả danh sách đường dẫn và nội dung, theo thứ tự ổn định. Nếu tệp bắt buộc không tồn tại, xem đó là lỗi cấu hình đầu vào; không tạo khóa bằng một giá trị rỗng rồi tiếp tục. Trong monorepo, xác định đúng thư mục ứng dụng, tránh vô tình chỉ hash requirements của dự án bên cạnh.

Không thêm thời điểm chạy hoặc mã lần chạy vào mọi khóa: chúng làm mất cơ hội tái dùng. Cũng không hash toàn bộ mã nguồn nếu cache chỉ chứa tệp phụ thuộc và mã nguồn không ảnh hưởng chúng. Ngược lại, nếu cache chứa wheel của chính ứng dụng, mã nguồn trở thành đầu vào; đó là một loại cache khác cần thiết kế riêng.

### 5.2. Tên khóa không cấp quyền

Chuỗi `trusted` trong tên khóa chỉ là nhãn. Quyền đọc/ghi, phạm vi nhánh và loại job phải do cơ chế thực tế của nền tảng thực thi. Không dựa vào việc người tạo tự khai một nhãn để quyết định mức tin cậy.

Trong bài, chọn chính sách đơn giản: chỉ xét các bản ghi cache trong cùng phạm vi được phép; không dùng fallback băng qua ranh giới tin cậy. Cache không chứa token, cấu hình tài khoản, URL có thông tin đăng nhập, dữ liệu cơ sở dữ liệu hoặc nội dung riêng không cần cho việc chuẩn bị phụ thuộc.

## 6. Exact hit, fallback và miss đều phải giữ nguyên hợp đồng

### Ba nhánh xử lý

```text
Đọc bản khóa và hồ sơ đích
          |
          v
Xác định khóa và phạm vi được phép
          |
          +-- Khớp chính xác --> Có ứng viên cache --------+
          |                                               |
          +-- Khớp fallback -> Có một số ứng viên ---------+
          |                                               |
          +-- Không có ------> Không có ứng viên ---------+
                                                          |
                                                          v
                             Áp dụng cùng hợp đồng cài đặt
                                                          |
                                                          v
                            Thu thập bằng chứng kết quả riêng
```

Sơ đồ sau diễn đạt cùng bất biến ở mức thiết kế; đây không phải chỉ dẫn kích hoạt workflow:

```mermaid
flowchart TD
    A["Đọc bản khóa và hồ sơ đích"] --> B["Xác định khóa trong phạm vi được phép"]
    B --> C{"Trạng thái cache trong hồ sơ?"}
    C -->|Exact hit| D["Ứng viên khớp khóa"]
    C -->|Fallback hợp lệ| E["Ứng viên cùng phân vùng"]
    C -->|Miss| F["Không có ứng viên cache"]
    D --> G["Đối chiếu cùng hợp đồng và bộ wheel đã duyệt"]
    E --> G
    F --> G
    G --> H{"Đầu vào phù hợp và đầy đủ?"}
    H -->|Không| I["Dừng: ghi nhận thiếu hoặc lệch đầu vào"]
    H -->|Có| J["Phân biệt bằng chứng cài đặt và kiểm tra ứng dụng"]
    J --> K["Chỉ kết luận theo bằng chứng đã ghi nhận"]
```

**Exact hit:** không đồng nghĩa `site-packages` đã đầy đủ. Trong thiết kế cache pip, vẫn phải chuẩn bị môi trường và áp dụng bản khóa, hash cùng chính sách nền tảng.

**Fallback:** có thể hữu ích khi hai bản khóa chia sẻ nhiều tệp. Chỉ nên coi đây là nguồn ứng viên, không là danh sách phải cài. Ví dụ giữ cố định mọi thành phần khóa trừ digest cuối cùng, trong cùng phạm vi được phép. Nếu chưa chứng minh được việc xác minh đầu vào sau khôi phục, chọn không có fallback sẽ dễ kiểm tra hơn.

**Miss:** là trường hợp vận hành bình thường. Với hợp đồng offline, dùng bộ wheel cục bộ đã duyệt; nếu bộ đó thiếu tệp phù hợp, kết luận là thiếu đầu vào và dừng. Không tự chuyển sang nguồn ngoài hoặc bỏ điều kiện hash để che cache miss.

### Liên hệ với GitHub Actions, chỉ ở mức đọc tài liệu

GitHub phân biệt khớp chính xác `key` với tìm kiếm khớp một phần và `restore-keys`. Cache đã tồn tại không được sửa nội dung tại chỗ; thay đổi cần khóa mới. Do vậy không diễn giải “đã khôi phục được vài tệp” thành “khớp chính xác bản khóa hiện tại”. Hành vi truy cập còn chịu phạm vi và quyền của nền tảng. [GitHub: Dependency caching reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching)

Với `actions/setup-python`, cache cho pip là thư mục cache toàn cục của pip, không phải bước cài toàn bộ môi trường. `cache-dependency-path` cho phép chỉ rõ tệp tham gia khóa khi cấu trúc dự án cần điều đó. Không bật đồng thời hai cơ chế ghi cache cho cùng thư mục và cùng mục đích nếu chưa có lý do và cách phối hợp rõ ràng. [actions/setup-python: Caching packages dependencies](https://github.com/actions/setup-python#caching-packages-dependencies)

Bài không cung cấp workflow thực thi hoặc yêu cầu tạo runner. Khi áp dụng ở dự án được phép, phải đối chiếu tài liệu với đúng phiên bản action/công cụ đang được duyệt; không suy khóa tự động của một phiên bản từ một ví dụ cũ.

## 7. Sản phẩm mẫu: Hồ sơ tĩnh để tự phân tích

Phần này là một ca học tập độc lập, không phải log CI thật. Tất cả dữ liệu đã nằm trong bài; chỉ đọc và lập bảng quyết định trên giấy hoặc tài liệu riêng. Không sửa cache, không tạo gói, không chạy cài đặt hay kiểm thử.

### 7.1. Hồ sơ môi trường và hợp đồng

```text
Ung dung: study-notes
Pham vi duoc phep: team-study
Loai cache: pip-download-cache; khong chua .venv
Moi truong E1: Linux / image-I1 / x86_64 / CPython 3.12.6
Cong cu T1: pip 24.3.1 / wheel-only / offline
Nhom phu thuoc: ci
Nguon du phong: bo wheel cuc bo B2 da duyet
Chinh sach: luon ap dung ban khoa va hash; khong bo buoc cai khi hit
```

Các phiên bản số ở đây chỉ là ảnh chụp lịch sử trong dữ kiện, không phải khuyến nghị chọn phiên bản triển khai hiện tại. Khi vận hành thật cần chính sách cập nhật các phiên bản được hỗ trợ và rà soát bảo mật.

Hai bản khóa giả định đều dành cho E1 và nhóm `ci`:

| Gói giả định | Bản khóa L1 | Bản khóa L2 | Vai trò |
|---|---|---|---|
| `study-web` | 2.4.0 | 2.4.0 | Runtime trực tiếp |
| `study-core` | 1.8.0 | 1.8.1 | Runtime gián tiếp |
| `study-db` | 4.2.0 | 4.2.0 | Runtime trực tiếp |
| `study-check` | 1.0.0 | 1.0.0 | Công cụ CI |

Mỗi mục trong bộ đầu vào giả định có một wheel E1 và hash đã được duyệt. `H1`, `H2` dưới đây là **nhãn đại diện** cho hai digest đầy đủ khác nhau, không phải giá trị SHA-256 có thể đưa vào bản khóa. Bộ B2 được giả định có đủ bốn wheel của L2 và là nguồn cho thư mục wheel cục bộ trong mọi nhánh của ca này, không chỉ khi miss. Không giả định B2 có wheel cho một nền tảng khác E1.

Khóa cần tìm hiện tại:

```text
pip-cache-v3|team-study|linux-I1|x86_64|cpython-3.12.6|pip-24.3.1-wheel-only|ci|H2
```

Danh sách cache giả định đã được cấp trong hồ sơ:

| Bản ghi | Môi trường/phạm vi | Digest | Chỉ mô tả, không phải kết quả cài |
|---|---|---|---|
| C1 | E1, T1, `team-study`, nhóm `ci` | H1 | Chứa ứng viên từ L1 |
| C2 | E1, T1, `team-study`, nhóm `ci` | H2 | Chứa ứng viên từ L2 |
| C3 | Linux I1, **arm64**, T1, cùng phạm vi, nhóm `ci` | H2 | Khác kiến trúc |
| C4 | E1, T1, cùng phạm vi, nhóm **runtime** | HR | Không bao gồm nhóm công cụ CI |

### 7.2. Câu hỏi

1. Khi C2 có sẵn, có thể bỏ bước áp dụng bản khóa và kết luận kiểm thử đã thành công không?
2. Nếu chỉ còn C1 và chính sách cho fallback cùng phân vùng, tập phiên bản đích là L1 hay L2? Gói nào thay đổi?
3. Nếu chỉ còn C3, có coi đây là exact hit vì digest cùng H2 không?
4. Nếu không còn cache nào nhưng B2 vẫn đầy đủ, thông tin nào thay đổi và thông tin nào phải giữ nguyên?
5. Một người chỉ đưa khóa `pip|linux|H2`. Hồ sơ này thiếu những chiều phân biệt nào theo chính sách của bài?
6. Bản ghi nói `cache=miss; wheelhouse=B2; dependency_install=not_recorded; checks=not_recorded`. Có đủ bằng chứng để cho phép phát hành không?

### 7.3. Tự đối chiếu

<details>
<summary>Đáp án phân tích sáu câu hỏi của sản phẩm mẫu</summary>

1. **Không.** C2 chỉ cung cấp ứng viên. Cài đặt và kiểm thử là hai bước có bằng chứng riêng; bản ghi cache không chứng minh cả hai.
2. Đích vẫn là **L2**, `study-core` phải là **1.8.1**. C1 không thay thế B2. Với T1 wheel-only offline, không có dữ kiện chứng minh khôi phục cache HTTP giúp giảm công việc; điều chắc chắn là bản khóa cũ không được quyết định kết quả.
3. **Không.** Khác kiến trúc nên khác phân vùng theo thiết kế. H2 một mình không mô tả đầy đủ môi trường. B2 cũng chưa chứng minh khả năng phục vụ arm64.
4. Trạng thái khôi phục thay đổi; chi phí có thể đổi nhưng chưa có số đo để kết luận. Đích vẫn là L2/E1/T1 cùng hash đã duyệt. Dữ kiện B2 đầy đủ chỉ chứng minh có đầu vào theo giả định; không phải bằng chứng đã cài hoặc đã kiểm thử.
5. Thiếu namespace/chính sách phiên bản, phạm vi, image cụ thể, kiến trúc, triển khai và phiên bản Python, pip/chính sách wheel, nhóm phụ thuộc. Có thể mã hóa một số chiều trong digest nếu quy ước rõ; khóa ngắn này chưa cho thấy điều đó.
6. **Không.** Nó chỉ cho biết cache miss và tên nguồn dự phòng. Cần bằng chứng áp dụng đúng đầu vào cùng kết quả các kiểm tra bắt buộc. Không được điền giả định “đã thành công” vào khoảng trống.

</details>

### 7.4. Ví dụ bản ghi mong muốn, vẫn là mô phỏng

```text
record_kind: simulated-evidence
input_lock: L2
input_digest: H2
platform_profile: E1
installer_profile: T1
cache_restore: exact / fallback / miss
cache_scope: team-study
install_contract: hashed-wheel-only-local
accepted_dependency_set: recorded-separately
dependency_consistency: recorded-separately
application_checks: recorded-separately
```

Ba trường cuối cần bằng chứng thật trong môi trường được phép trước khi ra quyết định thật. Bản ghi mô phỏng này không phải chứng chỉ thành công và không được chuyển thành kết quả kiểm thử.

### 7.5. Sản phẩm đầu ra: phiếu quyết định hoàn chỉnh

Từ hồ sơ `study-notes` ở trên, sản phẩm bàn giao là **phiếu rà soát thiết kế**, không phải mã thực thi hay chứng nhận phát hành. Phiếu đi từ L2/E1/T1, xét từng tập cache được cho, rồi ghi rõ phần có thể kết luận và phần chưa có bằng chứng. Các dòng dưới là những tình huống độc lập, không cộng dồn các nguồn cache giữa các dòng.

| Tình huống đầu vào | Kết quả tra cứu theo chính sách | Đầu vào đích phải giữ | Kết luận cuối trên hồ sơ tĩnh |
|---|---|---|---|
| Có C2, B2 đầy đủ | Exact hit trong phân vùng E1/T1/ci | L2, H2, bốn wheel E1 đã duyệt từ B2 | Có ứng viên phù hợp; chưa có kết quả cài đặt và kiểm tra nên chưa đủ bằng chứng phát hành |
| Chỉ có C1, B2 đầy đủ, cho phép fallback cùng phân vùng | Fallback, không phải exact hit | L2/H2; `study-core` 1.8.1 thay vì 1.8.0 | C1 không thay bản khóa; chưa chứng minh lợi ích của cache với T1 offline và chưa đủ bằng chứng phát hành |
| Chỉ có C3, B2 đầy đủ | Không có cache phù hợp cho đích E1 vì C3 khác kiến trúc | Vẫn L2/E1/T1 và B2 cho x86_64 | Xử lý như miss ở đích E1; không đổi đích sang arm64 chỉ vì có bản ghi cache |
| Không có cache, B2 đầy đủ | Miss bình thường | Vẫn L2/H2/E1/T1 với bốn wheel trong B2 | Đầu vào theo giả định vẫn sẵn có; trạng thái cache không chứng minh cài đặt hay kiểm tra thành công |
| Không có cache; hồ sơ B2 thiếu wheel E1 của `study-core` 1.8.1 | Miss kèm thiếu đầu vào bắt buộc | Không thay L2 hoặc hash để lấp khoảng trống | Dừng ở bước đối chiếu đầu vào, ghi rõ wheel bị thiếu; không lấy nguồn ngoài |

**Ba điểm phân tích thiết kế:**

1. **Tách bản khóa khỏi cache:** L2/H2 cố định ở mọi dòng nên một cache cũ không biến thành danh sách phiên bản phải cài. Đây là lý do phiếu luôn có cột đầu vào đích, không chỉ có cột hit/miss.
2. **Giữ B2 độc lập với cache:** hợp đồng wheel-only offline cần bộ wheel đầy đủ ngay cả khi C2 có sẵn. Thiết kế này chấp nhận việc cache có thể không đem lại lợi ích, đổi lại không phụ thuộc vào sự tồn tại ngẫu nhiên của cache.
3. **Tách khả năng chuẩn bị đầu vào khỏi bằng chứng kết quả:** phiếu không ghi “đạt kiểm thử” ở bất kỳ dòng nào, vì hồ sơ chỉ mô tả đầu vào. Một quyết định phát hành thật cần bằng chứng cài đặt và các kiểm tra bắt buộc gắn với đúng lần kiểm tra đó.

**Nhánh biên:** Dòng cuối cố ý thay giả định B2 đầy đủ bằng tình huống thiếu một wheel, nhưng không thay các dòng còn lại. Ngoại lệ này dừng tại thiếu đầu vào; không nới hash, đổi kiến trúc hoặc đổi chính sách offline để biến nó thành thành công.

## Lỗi thường gặp và cách sửa

### Đọc triệu chứng mà không chữa bằng cách nới ràng buộc

| Triệu chứng trong hồ sơ | Nguyên nhân hoặc cách hiểu sai và hệ quả | Điều nên kiểm tra ở mức bằng chứng | Quyết định đúng hướng |
|---|---|---|---|
| Cache hit nhưng thiếu một gói CI | Chỉ khóa runtime hoặc dùng hit thay cho xác minh nhóm CI, khiến môi trường thiếu công cụ cần thiết | Nhóm cài, bản khóa, digest các tệp tham chiếu | Hoàn thiện đầu vào của job, không coi hit là đủ |
| Miss sau một thay đổi phụ thuộc | Coi mọi miss là lỗi rồi cố giữ digest cũ, làm khóa không còn phản ánh đầu vào mới | Digest mới so với bản khóa trước | Đây có thể là miss đúng thiết kế; giữ digest đúng với bản khóa mới, không quay về khóa cũ chỉ để có hit |
| Mọi commit đều miss dù phụ thuộc không đổi | Đưa mã commit hoặc thời gian vào khóa cache phụ thuộc, khiến không thể tái dùng dù đầu vào không đổi | Khóa có chứa mã commit, thời gian, mã lần chạy không | Bỏ chiều không liên quan trong bản thiết kế |
| Thiếu wheel cho nền tảng | Bộ wheel chỉ bao phủ đích khác hoặc không đầy đủ, nên hợp đồng wheel-only offline không thể được đáp ứng | Manifest bộ wheel và hồ sơ đích | Ghi rõ thiếu đầu vào; không tự chuyển sang build nguồn |
| Hash không khớp | Tệp đang xét không trùng byte với tệp đã duyệt; tự thay hash sẽ làm mất tiêu chí chấp nhận ban đầu | Danh tính tệp, bản khóa, nguồn gốc đã duyệt | Dừng và đối chiếu; không tự thay hash |
| Hit nhưng hành vi môi trường khác | Chỉ so tên phiên bản gói mà bỏ hồ sơ nền tảng hoặc build, dẫn đến kết luận tái lập quá mức | Python, image, thư viện hệ thống, tùy chọn build | Không quy mọi khác biệt cho tên phiên bản gói; bổ sung các chiều ảnh hưởng vào hồ sơ và phân vùng tương ứng |
| Cache khôi phục chậm hơn chuẩn bị lại | Tối ưu tỷ lệ hit mà không tính chi phí truyền/lưu khiến tổng thời gian tăng | Dung lượng, thời gian khôi phục/lưu, tệp không liên quan | Đánh giá lại lợi ích, giữ nguyên các kiểm tra tính đúng |
| Một lần kiểm tra chỉ chạy được khi cache còn | Dùng cache làm nơi duy nhất giữ đầu vào bắt buộc, khiến việc hết hạn cache làm mất khả năng tái tạo | Bộ đầu vào chính thức và chính sách lưu giữ | Loại sự phụ thuộc vào sự tồn tại ngẫu nhiên của cache; xác định nơi lưu bộ wheel đã duyệt với vòng đời riêng |

Không cần giữ mọi cache mãi mãi. Nên giới hạn phạm vi và dung lượng theo lợi ích đo được. Nếu phải thay chính sách, tăng namespace có ghi nhận thay vì trông chờ khóa cũ đổi nội dung. Việc mất hoặc hết hạn cache không được làm mất khả năng xác định đầu vào của một bản phát hành.

Để đánh giá hiệu quả trong một dự án thật được phép, có thể so sánh hồ sơ thời gian chuẩn bị phụ thuộc, thời gian khôi phục/lưu và dung lượng giữa các trạng thái cache. Trong bài chỉ phân tích dữ liệu đã cho, không tạo lượt chạy mới. Đừng tối ưu chỉ số hit bằng cách khôi phục quá rộng rồi làm mơ hồ tính đúng.

## Bài thực hành

Tất cả bài dưới đây dùng dữ liệu giả định do nhóm học tập sở hữu. Chỉ tạo câu trả lời dạng văn bản hoặc bảng từ dữ kiện đã cho; không tạo workflow, chạy lệnh, cài đặt, kiểm thử hay thao tác cache thật. Các nhãn digest là ký hiệu trong bài, không phải hash để đưa vào tệp cài đặt.

### Bài 1. Ghép khóa ổn định từ hồ sơ

**Đầu vào:** Namespace `pip-cache-v3`, phạm vi `team-study`, image `linux-I2`, kiến trúc `x86_64`, interpreter `cpython-3.12.6`, hồ sơ công cụ `pip-24.3.1-wheel-only`, nhóm `runtime`, digest đầu vào `HA`. Quy ước nối các trường theo đúng thứ tự công thức mục 5 bằng dấu `|`. Hai bản sửa A và B chỉ khác nội dung trang trợ giúp của CLI; toàn bộ phụ thuộc, hồ sơ và digest vẫn như trên, cache không chứa wheel của ứng dụng.

**Đầu ra:** Viết khóa đầy đủ, kết luận A và B có dùng cùng khóa không, giải thích một câu. Không thêm mã commit hoặc thời gian vào khóa.

### Bài 2. Xử lý biên khác kiến trúc

**Đầu vào:** Đích Q là `linux-I2/arm64/CPython 3.12.6`, nhóm `ci`, digest `HQ`, chính sách wheel-only offline. Chỉ có một bản ghi cache R cùng phạm vi, nhóm, công cụ và digest nhưng dành cho `x86_64`. Bộ wheel BQ đã duyệt chỉ có wheel `x86_64`; một gói biên dịch bắt buộc không có wheel arm64 trong bộ này. Không có bộ đầu vào nào khác được cấp.

**Đầu ra:** Lập bảng ba hàng: R có đủ điều kiện cho Q không, BQ có đủ cho Q không, và kết luận ở bước đối chiếu đầu vào. Nêu rõ phần thiếu thay vì đề xuất nguồn bên ngoài.

### Bài 3. Thiết kế phạm vi digest và quy tắc thiếu tệp

**Đầu vào:** Hồ sơ ứng dụng khai báo `requirements-ci.lock` tham chiếu `-r runtime-pins.txt` và `-c ci-constraints.txt`. Tệp `target-profile.txt` quy định interpreter, extras và marker đã chọn. `help.md` chỉ là văn bản hướng dẫn, không tham gia quyết định phụ thuộc; cache chỉ lưu tệp phụ thuộc tải/build. Bản thiết kế hiện tại chỉ tính digest `requirements-ci.lock`. Trong bản hồ sơ mới, `ci-constraints.txt` được đánh dấu “không có trong bộ đầu vào được bàn giao”.

**Đầu ra:** Liệt kê tập tệp phải tham gia digest, quy tắc thứ tự ổn định và xử lý khi thiếu tệp bắt buộc. Chỉ thiết kế trên giấy, không tính hash hay sửa bất kỳ tệp cấu hình nào.

### Bài 4. Tổng hợp hiệu quả và giới hạn bằng chứng

**Đầu vào:** Hai hồ sơ thời gian mô phỏng dùng cùng bản khóa LP, đích EP và bộ wheel BP đầy đủ. Hồ sơ Có cache ghi khôi phục 7 giây, chuẩn bị phụ thuộc 12 giây, lưu cache 3 giây; hồ sơ Không cache ghi chuẩn bị phụ thuộc 16 giây, không có chi phí khôi phục/lưu. Các thời gian chỉ đo giai đoạn chuẩn bị phụ thuộc, không gồm kiểm tra ứng dụng. Cả hai hồ sơ chỉ ghi `input_match=recorded`, `dependency_install=not_recorded`, `application_checks=not_recorded`.

**Đầu ra:** Tính tổng chi phí giai đoạn này cho hai hồ sơ và chênh lệch. Viết phiếu kết luận ngắn gồm quyết định về lợi ích cache, những bất biến cần giữ, và những bằng chứng còn thiếu trước một quyết định phát hành thật. Không diễn giải số đo mô phỏng thành kết quả vận hành.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. Khóa là `pip-cache-v3|team-study|linux-I2|x86_64|cpython-3.12.6|pip-24.3.1-wheel-only|runtime|HA`. A và B dùng cùng khóa vì trang trợ giúp không ảnh hưởng đầu vào phụ thuộc và cache không chứa sản phẩm của ứng dụng; thêm mã commit ở đây chỉ làm mất khả năng tái dùng.
2. R **không đủ điều kiện**, vì kiến trúc khác dù digest HQ trùng. BQ **không đủ**, vì thiếu wheel arm64 của gói biên dịch bắt buộc. Kết luận là **dừng do thiếu đầu vào phù hợp đích Q**; đổi đích sang x86_64 hoặc đổi hợp đồng để tận dụng R không đáp ứng yêu cầu ban đầu.
3. Tập đầu vào gồm `requirements-ci.lock`, `runtime-pins.txt`, `ci-constraints.txt` và `target-profile.txt`; không gồm `help.md` theo dữ kiện. Quy ước sắp xếp đường dẫn chuẩn hóa theo thứ tự từ điển rồi đưa cả đường dẫn và nội dung vào digest, với ranh giới từng trường/tệp xác định rõ. Thiếu `ci-constraints.txt` phải ghi lỗi bộ đầu vào và dừng; dùng chuỗi rỗng sẽ che việc mất một ràng buộc vốn có thể thay đổi tập phiên bản.
4. Có cache tốn **7 + 12 + 3 = 22 giây**; không cache tốn **16 giây**. Với hai hồ sơ này, có cache chậm hơn **6 giây** ở giai đoạn chuẩn bị phụ thuộc, nên chưa có cơ sở tuyên bố tăng tốc hoặc ưu tiên cache chỉ vì có hit. Phiếu nên đề xuất rà lại phạm vi/lợi ích cache, vẫn giữ LP/EP/BP, hash và chính sách cài đặt không đổi. `input_match=recorded` không chứng minh cài đặt thành công; thiếu bằng chứng cài đặt và kiểm tra ứng dụng nên chưa đủ căn cứ phát hành. Kết luận thời gian chỉ áp dụng cho dữ liệu mô phỏng này, không đại diện mọi lần chạy.

</details>

## Câu hỏi tự kiểm tra

1. Cố định phiên bản bằng `==`, ghi hash tệp và ghi hồ sơ nền tảng giải quyết ba vấn đề khác nhau như thế nào?
2. Vì sao kết quả `pip freeze` từ môi trường dùng chung không tự trở thành bản khóa đáng tin cậy của một ứng dụng?
3. Một gói chỉ xuất hiện trong constraints có tự được đưa vào tập cài đặt không? Vì sao?
4. Vì sao không thể coi cache HTTP của pip là bộ wheelhouse bảo đảm hoạt động offline?
5. Hash của source distribution gốc hợp lệ có chứng minh mọi wheel build lại từ nguồn đó giống từng byte không?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. `==` chọn phiên bản; hash giới hạn những byte của tệp được chấp nhận; hồ sơ nền tảng xác định khả năng phù hợp với interpreter, OS và kiến trúc. Một phiên bản có thể có nhiều tệp cho các đích khác nhau nên không thể thay ba lớp bằng một lớp duy nhất.
2. `pip freeze` báo những gì đang cài, có thể gồm gói của dự án khác và không tự ghi nhận đầy đủ ý định, nguồn gốc hay hash của tệp. Cần rà soát bộ đầu vào theo ứng dụng và đích cụ thể thay vì đồng nhất snapshot với quy trình khóa.
3. Không. Constraints giới hạn phiên bản khi gói được yêu cầu, chứ không tự tạo yêu cầu cài; bỏ sót danh sách yêu cầu có thể khiến gói cần thiết không hiện diện dù có tên trong constraints.
4. Cache HTTP phục vụ tối ưu truy cập và có thể không chứa đủ tệp phù hợp; sự tồn tại và cấu trúc của nó không phải cam kết lưu giữ bộ cài. Wheelhouse offline phải được quản lý về manifest, độ đầy đủ, nền tảng và vòng đời độc lập.
5. Không. Hash nguồn xác định đầu vào nguồn được duyệt, còn wheel có thể chịu ảnh hưởng công cụ, thư viện hệ thống và tùy chọn build. Vì vậy không suy tính đồng nhất byte của đầu ra chỉ từ việc hash nguồn hợp lệ.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi loại job ánh xạ tới bản khóa cụ thể, bao gồm phụ thuộc gián tiếp và nhóm công cụ mà job cần.
- [ ] Danh sách đầu vào digest bao phủ tệp `-r`, `-c` cùng cấu hình ảnh hưởng lựa chọn phụ thuộc; có quy tắc thứ tự và lỗi thiếu tệp.
- [ ] Hồ sơ ghi rõ interpreter, phiên bản, OS/image, kiến trúc, công cụ và chính sách wheel/build liên quan.
- [ ] Bộ wheel đã duyệt có manifest và đủ tệp phù hợp đích; hash của tệp được đối chiếu riêng với phiên bản gói.
- [ ] Thiết kế khóa có namespace, phạm vi được phép, nhóm và digest; không thêm thời gian hoặc mã lần chạy không liên quan.
- [ ] Exact hit, fallback hợp lệ và miss đều giữ nguyên bản khóa, hash, hồ sơ đích và hợp đồng cài đặt.
- [ ] Thiếu wheel hoặc lệch hash có kết luận dừng rõ ràng; không tự đổi nguồn, nới hash hoặc đổi đích để che lỗi.
- [ ] Nội dung cache không lẫn thông tin đăng nhập, dữ liệu riêng, `.venv`, artifact phát hành hay báo cáo dùng để bỏ qua kiểm tra mới.
- [ ] Phiếu kết luận tách trạng thái cache, bằng chứng cài đặt, tính nhất quán phụ thuộc và kiểm tra ứng dụng; không suy thành công từ hit.
- [ ] Nơi lưu bộ wheel đầu vào và chính sách lưu giữ được xác định độc lập với việc cache hết hạn.
- [ ] Nhận định hiệu quả tính cả khôi phục, chuẩn bị và lưu cache từ số liệu được cấp, không chỉ tính tỷ lệ hit.
- [ ] Mọi bảng đáp án và số đo học tập được ghi là mô phỏng; không dùng chúng làm bằng chứng phát hành thật.

## Kết luận

Bản khóa và hồ sơ môi trường xác định điều cần tái tạo. Hash giới hạn tệp được chấp nhận. Cache chỉ giảm công việc chuẩn bị, không thay thế bản khóa, bộ artifact được lưu giữ hay bằng chứng kiểm thử.

Một thiết kế tốt vẫn mô tả được kết quả đúng khi cache hoàn toàn rỗng. Nếu chưa trả lời được “miss thì lấy đầu vào đã duyệt ở đâu, thiếu thì dừng thế nào?”, chưa nên coi chiến lược cache là hoàn chỉnh.

## Tài liệu tham khảo

- [pip: Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/) — Tra cứu các mức cố định phiên bản, hash và bộ cài wheelhouse phục vụ tái lập.
- [pip: Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/) — Tra cứu hash-checking mode và giới hạn của bằng chứng hash, gồm tương tác với cache wheel build từ nguồn.
- [pip: Caching](https://pip.pypa.io/en/stable/topics/caching/) — Phân biệt cache HTTP với wheel cache và xem giới hạn phụ thuộc vào chi tiết triển khai.
- [Python: venv](https://docs.python.org/3/library/venv.html) — Tra cứu đặc tính của môi trường ảo và lý do cần tái tạo thay vì mặc định sao chép qua các máy.
- [GitHub: Dependency caching reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching) — Tra cứu cơ chế khớp khóa, khớp một phần và phạm vi truy cập cache trên GitHub Actions.
- [actions/setup-python: Caching packages dependencies](https://github.com/actions/setup-python#caching-packages-dependencies) — Tra cứu phạm vi cache của action và cách chỉ định các tệp phụ thuộc tham gia khóa; bài chỉ dùng để đối chiếu tài liệu, không yêu cầu thực thi.
