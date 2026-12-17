# Kiểm soát nguồn package, hash và dữ liệu nhạy cảm trong cấu hình công cụ

> **Trọng tâm bài học:** Kiểm soát đồng thời nguồn package, tập artifact có hash đã được duyệt và cách cấp thông tin xác thực khi cài ứng dụng Python. **Nguyên tắc cốt lõi:** Ghim phiên bản không thay thế kiểm soát nguồn; hash chỉ đối chiếu byte với giá trị kỳ vọng đáng tin, còn credential phải được cấp riêng với quyền tối thiểu.

## Mục tiêu học tập

- Phân biệt vai trò của phiên bản, nguồn phân phối, hash artifact và credential trong một lệnh cài đặt.
- Phát hiện cấu hình nguồn chồng lấn, dependency confusion và các đường tải ngoài chính sách.
- Thiết kế luồng phê duyệt artifact, tạo lock có hash và cài wheel offline cho đúng môi trường đích.
- Kiểm tra phạm vi quyền, vòng đời và nguy cơ rò rỉ của token dùng trong CI hoặc build container.
- Xử lý lỗi hash, TLS, xác thực và thiếu wheel mà không vô hiệu hóa hàng rào bảo vệ.

Một ứng dụng Python không chỉ phụ thuộc vào các dòng `import`. Khi cài đặt môi trường cho công cụ dòng lệnh, dịch vụ web hay worker chạy tác vụ nền, hệ thống còn phải quyết định tải mã từ đâu, chấp nhận tệp nào và dùng danh tính nào để tải. Ba quyết định này ảnh hưởng trực tiếp đến chuỗi cung ứng phần mềm.

Bài học tập trung vào ba lớp kiểm soát trong quản lý phụ thuộc:

- **Nguồn package:** ứng dụng được phép lấy bản phân phối từ kho, máy chủ hoặc thư mục nào.
- **Tính toàn vẹn:** tệp tải về có đúng là tệp đã được phê duyệt hay không.
- **Thông tin xác thực:** token, mật khẩu và dữ liệu nội bộ được cấp cho công cụ bằng cách nào mà không đi vào mã nguồn, log hoặc ảnh triển khai.

Các ví dụ dùng `python -m pip` để gắn lệnh cài đặt với đúng trình thông dịch. Nguyên tắc cũng áp dụng khi dự án dùng công cụ quản lý môi trường hoặc lock khác, nhưng không được mặc định rằng tùy chọn và thứ tự ưu tiên cấu hình của các công cụ đó giống pip.

## 1. Phân biệt đúng những thứ đang được bảo vệ

Một tên như `idna` là tên distribution mà trình cài đặt giải quyết trên kho. Nó không nhất thiết trùng tên module trong câu lệnh `import`. Một phiên bản distribution có thể có nhiều tệp: wheel cho các nền tảng khác nhau, wheel thuần Python, hoặc bản nguồn `sdist`.

| Thành phần | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Yêu cầu phụ thuộc | `idna==3.10` | Cần distribution và phiên bản nào? |
| Nguồn tìm kiếm | Một Simple Repository API qua HTTPS | Công cụ được phép tìm tệp ở đâu? |
| Artifact | `idna-3.10-py3-none-any.whl` | Tệp cụ thể nào sẽ được cài? |
| Hash artifact | SHA-256 của toàn bộ tệp wheel | Nội dung tệp có khớp với nội dung đã duyệt? |
| Thông tin xác thực | Token chỉ có quyền đọc kho nội bộ | Ai được phép tải và quyền đó tồn tại bao lâu? |

Ghim phiên bản, khóa phụ thuộc, kiểm tra hash và bảo vệ token giải quyết các vấn đề khác nhau. Chúng bổ sung cho nhau chứ không thay thế nhau.

Ví dụ, `package-a==2.4.1` không đảm bảo nguồn là kho nội bộ. Một hash khớp không đảm bảo tác giả đáng tin hoặc phần mềm không có lỗ hổng. Một kết nối HTTPS hợp lệ không chứng minh package được chọn là package mà nhóm phát triển định dùng.

## 2. Xác định ranh giới tin cậy của nguồn package

### 2.1. Các nguồn thường gặp

Pip có thể tìm và cài tệp qua nhiều đường:

- Kho index, thường được cấu hình bằng `--index-url` và có đường dẫn API kết thúc bằng `/simple/`.
- Kho bổ sung qua `--extra-index-url`.
- Trang hoặc thư mục chứa liên kết artifact qua `--find-links`.
- Tệp wheel cục bộ hoặc URL artifact trực tiếp.
- Mã nguồn, URL VCS và bản cài editable trong các luồng phát triển.

Không phải mọi nguồn đều phù hợp với mọi giai đoạn. Editable hữu ích khi sửa một thư viện tại máy phát triển, nhưng không nên trở thành phụ thuộc trôi nổi của bản phát hành. Một Git branch có thể thay đổi; tag cũng không đương nhiên là bất biến. Ngay cả khi ghim commit, việc dựng wheel còn phụ thuộc công cụ build và các đầu vào khác.

Với bản phát hành CLI, web WSGI/ASGI hoặc worker, một chính sách đơn giản và dễ kiểm tra là: **cài từ những wheel đã duyệt, theo lock có hash, trên đúng môi trường mục tiêu**. Nếu cần build từ nguồn, tách công đoạn đó thành bước có kiểm soát trước khi cài vào môi trường chạy.

### 2.2. `--extra-index-url` không phải cơ chế ưu tiên kho nội bộ

Cấu hình sau trông hợp lý nhưng tiềm ẩn rủi ro:

```bash
python -m pip install \
  --index-url https://pypi.org/simple/ \
  --extra-index-url https://packages.example.invalid/simple/ \
  billing-core
```

`packages.example.invalid` là địa chỉ minh họa, không phải kho hoạt động. `billing-core` trong ví dụ là tên giả định.

Không được đọc câu lệnh này là “tìm trong kho chính, nếu thiếu thì mới thử kho phụ”. Pip xem các vị trí tìm kiếm để chọn ứng viên phù hợp; `extra-index-url` không gắn một tên package với một nguồn riêng. Nếu một tên nội bộ cũng xuất hiện ở nguồn công khai, ứng viên ngoài ý muốn có thể được chọn. Đây là một dạng **dependency confusion**.

Cần phân biệt nó với **typosquatting**: người dùng gõ nhầm tên và cài một package có tên gần giống. Kiểm soát nguồn giúp giảm bề mặt rủi ro, nhưng vẫn cần rà soát tên và nguồn của package mới.

Các lựa chọn kiểm soát tốt hơn:

1. Cho trình cài đặt dùng một kho tổ chức đã kiểm soát. Kho này có thể chứa package nội bộ và proxy các package công khai được phép.
2. Cấu hình chính kho đó để tên nội bộ không rơi về nguồn công khai. Một URL duy nhất không tự giải quyết dependency confusion nếu chính sách upstream của máy chủ vẫn sai.
3. Nếu dùng công cụ có chức năng ràng buộc package với index, khai báo ràng buộc đó rõ ràng và kiểm tra hành vi bằng tài liệu đúng phiên bản công cụ.
4. Khi phát hành, tải bộ artifact đã khóa vào một wheelhouse có kiểm soát rồi cài không dùng index.

Tên nội bộ có tiền tố riêng giúp tổ chức dễ quản lý, nhưng không phải hàng rào bảo mật. Khả năng ai đó công bố một tên tương tự hoặc trùng tên ở nguồn khác vẫn phải được xét đến.

### 2.3. TLS và xác thực máy chủ

Giữ kiểm tra chứng chỉ TLS. Khi kho nội bộ dùng CA của tổ chức, cấu hình chuỗi CA được phê duyệt cho công cụ hoặc môi trường, thay vì né lỗi bằng `--trusted-host`.

`--trusted-host` không có nghĩa “chỉ tin package của máy chủ này”. Nó nới kiểm tra an toàn kết nối đối với host được chỉ định, kể cả những tình huống không có HTTPS hợp lệ. Không đưa tùy chọn đó vào cấu hình chung chỉ để xử lý nhanh một lỗi chứng chỉ.

Khi gặp lỗi TLS, kiểm tra tên máy chủ, thời gian hệ thống, proxy doanh nghiệp và chuỗi CA. Không chuyển sang HTTP, không tắt kiểm tra TLS và không dán token vào một URL thử nghiệm để vượt qua lỗi.

## 3. Kiểm tra cấu hình có hiệu lực, không chỉ tệp trong repository

Với pip, tùy chọn dòng lệnh thường ghi đè biến môi trường, còn biến môi trường ghi đè giá trị tương ứng trong tệp cấu hình. Bản thân tệp cấu hình có thể tồn tại ở nhiều phạm vi: hệ thống, người dùng và môi trường ảo. Ngoài ra, requirements có thể chứa các tùy chọn điều khiển nguồn.

Vì vậy, việc repository có một `pip.conf` đúng chưa chứng minh tiến trình cài đặt dùng đúng nguồn.

### Những vị trí cần rà soát

| Vị trí | Điểm cần kiểm tra |
|---|---|
| Lệnh CI và script cài đặt | Có `--extra-index-url`, `--trusted-host`, URL trực tiếp hoặc cài thêm ngoài lock không? |
| Biến môi trường `PIP_*` | Có cấu hình kế thừa từ runner, container hoặc tài khoản người dùng không? |
| Các tệp cấu hình pip | Có index, proxy, chứng chỉ hoặc thông tin xác thực ở phạm vi khác không? |
| `requirements*.txt` và tệp được `-r` tham chiếu | Có tùy chọn nguồn, editable hoặc URL không được duyệt không? |
| Constraints | Có đang bị hiểu nhầm là danh sách cài đặt hoặc lock đầy đủ không? |
| `pyproject.toml`, lock của công cụ khác | Có cấu hình nguồn hoặc URL mang bí mật không? Công cụ nào thực sự đọc chúng? |
| `.netrc`, keyring, secret store | Danh tính nào được sử dụng, quyền và thời hạn ra sao? |
| `.pypirc` và cấu hình phát hành | Có nhầm token tải package với token upload không? |

`PIP_CONFIG_FILE` có thể chỉ định một tệp cấu hình được nạp sau các tệp thông thường, nhưng không phải cơ chế cô lập hoàn toàn: biến môi trường khác và tùy chọn dòng lệnh vẫn cần được kiểm soát. `--isolated` của pip bỏ qua biến môi trường và cấu hình người dùng, nhưng không nên xem nó là bảo đảm rằng mọi cấu hình toàn hệ thống hoặc môi trường ảo đã biến mất. Không ghép các cơ chế này một cách máy móc rồi cho rằng cấu hình đã sạch.

Một tệp cấu hình cài đặt **không chứa bí mật** có thể có dạng:

```ini
[global]
index-url = https://packages.example.invalid/simple/
require-virtualenv = true

[install]
require-hashes = true
only-binary = :all:
```

Thay URL minh họa bằng kho tổ chức đã duyệt trước khi sử dụng. Tệp này thể hiện chủ đích, không tự tạo ra sự tin cậy. Runner vẫn cần được khởi tạo từ môi trường đã biết, kiểm soát các biến `PIP_*`, cấu hình ngoài repository và toàn bộ chuỗi lệnh cài đặt.

Các lệnh như `python -m pip config debug` hoặc `python -m pip config list` có ích để chẩn đoán, nhưng đầu ra có thể chứa URL và dữ liệu nhạy cảm. Chỉ dùng trong ngữ cảnh được kiểm soát và làm sạch nội dung trước khi chia sẻ. Không chạy chúng như một bước in log công khai mặc định của CI.

## 4. Hash kiểm tra điều gì?

Hash SHA-256 được tính từ byte của tệp artifact. Chỉ cần nội dung thay đổi, giá trị dự kiến sẽ không còn khớp. Trong quy trình phát hành, giá trị kỳ vọng nằm trong lock hoặc manifest đã được rà soát; giá trị thực tế được tính từ artifact chuẩn bị cài.

```mermaid
flowchart LR
    A["Artifact đã phê duyệt"] --> B["Tính SHA-256 kỳ vọng"]
    B --> C["Lock được review và bảo vệ"]
    D["Artifact tải cho lần cài"] --> E["Tính SHA-256 thực tế"]
    C --> F{"Hai hash khớp?"}
    E --> F
    F -->|Có| G["Tiếp tục kiểm tra và cài đặt"]
    F -->|Không| H["Dừng và điều tra nguồn tệp"]
```


Hash hữu ích để phát hiện:

- Tệp bị hỏng khi lưu trữ hoặc truyền tải.
- Một artifact bị thay thế dưới cùng tên và phiên bản.
- Trình cài đặt lấy một tệp khác với tập tệp đã phê duyệt.

Hash không tự xác nhận:

- Tác giả hoặc tổ chức phát hành là ai.
- Package an toàn, không có mã độc hoặc lỗ hổng.
- Mọi đầu vào build đã được khóa.
- Một artifact được tải lần đầu từ nguồn không đáng tin trở nên đáng tin chỉ vì vừa được tính hash.

Điểm mấu chốt là **nguồn gốc của giá trị hash kỳ vọng**. Nếu kẻ tấn công sửa được cả artifact và lock chứa hash, phép so sánh vẫn có thể thành công. Bảo vệ nhánh phát hành, yêu cầu review thay đổi lock và kiểm soát kho artifact là một phần của giải pháp.

## 5. Dùng chế độ kiểm tra hash của pip

Một requirements dùng hash có cấu trúc như sau:

```text
# Minh họa cấu trúc, CHƯA phải tệp cài đặt hợp lệ.
idna==3.10 \
    --hash=sha256:<SHA256_CUA_WHEEL_DA_PHE_DUYET>
```

Phần trong dấu ngoặc nhọn là chỗ giữ chỗ, không phải hash thật. Phải thay bằng kết quả của đúng artifact đã duyệt. Không tự điền một chuỗi ngẫu nhiên để ví dụ trông hoàn chỉnh.

Lệnh cài sử dụng lock thực tế đã có đủ hash:

```bash
python -m pip install --require-hashes -r requirements.lock
```

Trong chế độ hash:

- Các phụ thuộc được cài phải được khai báo và khóa đủ chặt. Với yêu cầu theo tên và phiên bản, dùng `==` đến phiên bản cụ thể, không dùng `>=`, `~=` hoặc wildcard.
- Các phụ thuộc bắc cầu cũng cần dòng riêng cùng hash tương ứng. Chỉ hash package được khai báo trực tiếp là chưa đủ.
- Mỗi artifact được phép sử dụng phải có hash phù hợp. Nhiều hash trên một dòng cho phép nhiều tệp thay thế, không có nghĩa tất cả tệp đó sẽ cùng được cài.
- Một phụ thuộc mới phát sinh mà chưa được khai báo và cấp hash sẽ khiến luồng cài cần được cập nhật, thay vì âm thầm chấp nhận.

Pip có thể kích hoạt chế độ hash khi thấy hash trong requirements. Tuy vậy, nên ghi `--require-hashes` rõ ràng trong lệnh CI để chủ đích không biến mất nếu một lần sửa tệp vô tình bỏ hết hash.

### 5.1. Lấy hash của artifact

Ví dụ sau giả định wheel đã được đưa vào vùng artifact phê duyệt:

```bash
python -m pip hash approved-artifacts/idna-3.10-py3-none-any.whl
```

Đầu ra có dòng gồm tiền tố `--hash=sha256:` và giá trị băm 64 ký tự thập lục phân để dùng trong requirements. Đây là phép tính hash, không phải thủ tục phê duyệt nguồn. Việc phê duyệt phải xét nguồn tải, tên distribution, phiên bản, nội dung thay đổi và chính sách của tổ chức.

Không dùng hash của tệp `.tar.gz` cho tệp `.whl`. Wheel được build từ cùng mã nguồn cũng có thể có hash khác nhau do khác đầu vào hoặc quy trình build. Mỗi tệp cần được nhận diện và phê duyệt riêng.

### 5.2. Nhiều nền tảng, nhiều artifact

Một ứng dụng có thư viện native có thể cần wheel khác nhau theo phiên bản Python, hệ điều hành, kiến trúc CPU và ABI. Lock chỉ chứa hash của wheel cho một đích sẽ không tự hoạt động ở đích khác.

Có hai hướng thường dùng:

- Duy trì lock riêng cho từng đích triển khai quan trọng.
- Dùng định dạng lock hoặc requirements có marker và đủ hash cho tập artifact được hỗ trợ, với kiểm thử trên từng đích.

Cả hai đều cần kiểm tra thực tế trong ma trận môi trường. Không tải wheel ở laptop rồi mặc định nó phù hợp với container dịch vụ hoặc máy chạy worker.

### 5.3. `freeze` và constraints không thay thế lock có hash

`pip freeze` hữu ích để ghi lại các distribution đang cài trong một môi trường. Nó không tự tạo một chính sách nguồn, không tự bổ sung hash và không chứng minh môi trường xuất phát đã sạch.

Constraints chủ yếu giới hạn lựa chọn phiên bản cho những yêu cầu được cài. Một dòng chỉ xuất hiện trong constraints không đồng nghĩa package đó sẽ được cài. Vì vậy, không coi một constraints file là toàn bộ danh sách phụ thuộc phát hành.

Có thể dùng công cụ giải phụ thuộc để sinh lock có hash. Cần ghi nhận công cụ, phiên bản và môi trường sinh lock, rồi review phần thay đổi. Không chỉnh số phiên bản bằng tay mà giữ hash của phiên bản cũ.

## 6. Tách bước giải phụ thuộc khỏi bước triển khai

Cài đặt sản xuất không nên là lúc tùy ý tìm phiên bản mới nhất hoặc thử các kho thay thế. Một luồng rõ ràng hơn gồm các bước sau:

```mermaid
flowchart TD
    A["Khai báo phụ thuộc trực tiếp"] --> B["Giải phụ thuộc trong môi trường kiểm soát"]
    B --> C["Review nguồn và artifact; tạo lock có hash"]
    C --> D["Tải wheel đúng đích và xác minh hash"]
    D --> E["Cài offline vào môi trường sạch và kiểm thử"]
    E --> F["Phát hành cùng lock, manifest và dấu vết build"]
```


Các lệnh dưới đây là phần **tiêu thụ lock đã hoàn chỉnh**, không phải cách tự động sinh lock. Giả định:

- `requirements.lock` đã có toàn bộ phụ thuộc runtime, phiên bản chính xác và hash hợp lệ.
- Nguồn package đã được kiểm soát và thông tin xác thực được cấp riêng.
- Lock không chứa VCS, editable, URL nguồn hoặc tùy chọn nguồn ngoài chính sách.
- Môi trường tải tương ứng với môi trường đích, và `wheelhouse` là thư mục riêng của lần phát hành này, không phải nơi dùng chung có thể bị người khác sửa.

### Bước A: chuẩn bị môi trường và tải bộ wheel

```bash
python -m venv .venv
. .venv/bin/activate

python -m pip download \
  --only-binary=:all: \
  --require-hashes \
  --dest wheelhouse \
  -r requirements.lock
```

`--only-binary=:all:` yêu cầu dùng phân phối nhị phân thay vì để một lựa chọn từ index rơi về build nguồn. Nếu thiếu wheel phù hợp, dừng để xử lý rõ ràng; không bỏ tùy chọn trong CI chỉ để lần chạy qua được.

Nếu tổ chức phải build một package từ nguồn, thực hiện ở builder được kiểm soát, quản lý cả build dependencies, rồi đưa wheel kết quả qua phê duyệt và cập nhật lock. Lock runtime không tự khóa các gói build, compiler, thư viện hệ điều hành hoặc ảnh nền container.

### Bước B: cài vào môi trường chạy sạch, không dùng index

Trong một môi trường mới cho kiểm thử hoặc triển khai:

```bash
python -m pip install \
  --no-index \
  --find-links=wheelhouse \
  --only-binary=:all: \
  --require-hashes \
  -r requirements.lock

python -m pip check
```

`--no-index` bỏ việc tìm kiếm qua package index; `--find-links` chỉ đến kho wheel cục bộ. Nhưng `--no-index` **không phải tường lửa mạng**: một URL trực tiếp trong requirements hoặc bước khác của pipeline vẫn có thể truy cập mạng. Muốn bước này thực sự offline, cần cả chính sách nội dung lock và hạn chế mạng ở runner/container.

`pip check` kiểm tra tính tương thích của các yêu cầu phiên bản đã cài. Nó không kiểm tra mã độc và không thay thế kiểm thử ứng dụng. Sau bước này vẫn cần chạy bộ test, thử khởi động CLI hoặc máy chủ WSGI/ASGI, và kiểm tra các tích hợp cơ sở dữ liệu, API, tác vụ nền phù hợp với bản phát hành.

Không cài thêm bằng một lệnh không khóa sau đó, chẳng hạn cài riêng máy chủ ASGI hoặc driver cơ sở dữ liệu. Các gói runtime ấy cũng phải có mặt trong tập phụ thuộc được quản lý. Nếu chính ứng dụng được phát hành dưới dạng wheel, cần quản lý artifact của ứng dụng và đường cài của nó nhất quán với pipeline, không để bước cài ứng dụng kéo thêm phụ thuộc ngoài tập đã duyệt.

## 7. Không đặt bí mật trong cấu hình được lưu cùng mã nguồn

### 7.1. Những nơi bí mật hay bị lộ

Các mẫu sau không phù hợp với repository hoặc log dùng chung:

```text
# Mẫu sai, chỉ dùng để nhận diện rủi ro:
https://<username>:<token>@packages.example.invalid/simple/
```

Token có thể đi theo URL vào:

- Tệp cấu hình hoặc requirements được commit.
- Lịch sử shell và câu lệnh hiển thị trong công cụ theo dõi tiến trình.
- Log CI, bản ghi lỗi, báo cáo chẩn đoán và ảnh chụp màn hình.
- Lock hoặc metadata chứa direct URL, tùy công cụ và cách khai báo.
- Tầng build container, build arguments hoặc cache được chia sẻ.

Ngoài token, cấu hình còn có thể làm lộ tên package nội bộ, địa chỉ dịch vụ, tên tài khoản, đường dẫn tổ chức hoặc mã nguồn thương mại trong wheel. Không coi artifact cache là dữ liệu công khai chỉ vì nó không chứa mật khẩu.

### 7.2. Các cách cấp thông tin xác thực

Ưu tiên cơ chế mà dịch vụ kho và công cụ cùng hỗ trợ:

| Cơ chế | Điểm cần kiểm soát |
|---|---|
| Keyring hoặc credential helper được hỗ trợ | Danh tính người dùng, nguồn plugin, cách hoạt động trong chế độ không tương tác |
| Secret store của CI | Giới hạn job được đọc, nhánh được phép chạy, thời hạn và khả năng ghi log |
| Credential ngắn hạn do danh tính workload cấp | Phạm vi quyền, đối tượng được phép xin token và điều kiện phát hành |
| Tệp xác thực tạm như `.netrc` nếu được hỗ trợ | Quyền đọc tệp, thư mục home, host khớp chính xác và vòng đời tệp |

Biến môi trường có thể là kênh cấp secret cho một tiến trình, nhưng không phải kho bí mật tuyệt đối. Nó vẫn có thể bị lộ qua debug, tiến trình con hoặc công cụ thu thập thông tin. Tương tự, cơ chế che token trong log của CI là lớp phòng vệ bổ sung, không thay cho việc không in token.

Nếu buộc phải dùng tệp xác thực tạm, tạo ngoài repository với quyền tối thiểu, chẳng hạn đặt `umask 077` trước khi tạo và kiểm tra quyền tệp chỉ cho chủ sở hữu đọc/ghi. Nội dung và tên trường xác thực phải theo đúng dịch vụ kho đang dùng; không mặc định mọi máy chủ đều dùng cùng username dành cho token.

Không đưa giá trị thật vào lệnh ví dụ, không truyền token qua build argument của container. Với hệ thống build hỗ trợ secret mount, dùng mount tạm cho bước cần xác thực; đồng thời kiểm tra log, đầu ra và cache để tránh công cụ sao chép bí mật ra ngoài mount. Xóa token ở một bước build sau không bảo đảm token đã biến mất khỏi lịch sử ảnh.

### 7.3. Phân quyền theo công việc

Một job chỉ tải phụ thuộc không cần quyền phát hành hoặc xóa package. Nên tách:

- Token đọc cho cài đặt và tải artifact.
- Token publish chỉ cấp cho bước phát hành được bảo vệ.
- Credential quản trị kho, không cung cấp cho job build thông thường.

Giới hạn theo repository hoặc namespace khi dịch vụ hỗ trợ. Ưu tiên thời hạn ngắn và khả năng thu hồi. Không cấp token nội bộ cho pipeline của mã chưa được tin cậy, chẳng hạn job chạy thay đổi từ fork, chỉ vì job đó cần chạy test. Tách bài kiểm tra không cần bí mật khỏi bước tích hợp có quyền truy cập kho riêng.

## 8. Bảo vệ những tệp nào trong repository?

Không phải cứ “cấu hình công cụ” là phải giấu hết. Nên lưu các quyết định không nhạy cảm để người khác có thể tái tạo môi trường:

- Danh sách phụ thuộc, lock có hash và chính sách nguồn không chứa credential.
- Mẫu cấu hình với placeholder rõ ràng, không phải token đã rút gọn.
- Hướng dẫn lấy quyền truy cập từ kênh đã được tổ chức chấp thuận.
- Quy trình cập nhật lock và giải thích thay đổi nguồn package.

Ngược lại, giữ ngoài repository:

- Token, mật khẩu, private key và tệp xác thực thực tế.
- File `.env` có giá trị bí mật.
- Log chẩn đoán hoặc tệp export môi trường chưa được làm sạch.

Có thể cấu hình `.gitignore` cho những tệp local nhạy cảm cụ thể, nhưng ignore không loại bỏ một tệp đã được theo dõi trước đó. Trước khi commit, xem diff và dùng bộ quét secret phù hợp. Trước khi chia sẻ báo cáo lỗi, kiểm tra cả URL, header, query string và tệp đính kèm.

Đừng cấm commit mọi lock chỉ vì lo bí mật. Hãy sửa cách cấp credential và loại bí mật khỏi nội dung lock. Lock cần được review cùng thay đổi mã vì việc đổi nguồn, thêm URL hoặc thay tập hash có thể quan trọng không kém việc tăng phiên bản.

## 9. Xử lý lỗi mà không vô hiệu hóa hàng rào bảo vệ

### Lỗi hash không khớp

Không cập nhật hash theo tệp vừa tải chỉ để pipeline chạy lại. Trước hết:

1. Giữ thông tin về tên distribution, phiên bản, tên artifact, môi trường đích và nguồn tải, nhưng loại bỏ credential khỏi bằng chứng.
2. So sánh với artifact đã phê duyệt và lock trên nhánh phát hành.
3. Kiểm tra có chọn nhầm wheel, dùng lock sai nền tảng, artifact bị hỏng hoặc bị thay thế hay không.
4. Chỉ thay hash qua quy trình cập nhật phụ thuộc sau khi xác định và phê duyệt tệp đúng.

Cache có thể cần xử lý nếu tệp hỏng, nhưng xóa cache rồi bỏ kiểm tra hash không phải cách sửa. Cũng không tắt `--require-hashes` cho toàn bộ dự án vì một package chưa có hash.

### Lỗi không có wheel phù hợp

Kiểm tra phiên bản Python, nền tảng, ABI và nguồn đã cấu hình. Chọn phiên bản được hỗ trợ có wheel phù hợp hoặc thực hiện một quy trình build nguồn được kiểm soát. Nếu thay đổi mục tiêu triển khai, cập nhật lock và kiểm thử mục tiêu đó; không dùng một wheel không tương thích.

### Lỗi xác thực

Kiểm tra token còn hạn, quyền đọc, host, đường dẫn API và cơ chế cấp credential. Đừng thử bằng token quản trị hoặc in toàn bộ biến môi trường ra log. Một lỗi “không tìm thấy package” đôi khi cần kiểm tra thêm quyền truy cập của kho, nhưng không được mặc định mọi lỗi tìm kiếm đều do xác thực.

### Phát hiện token đã lộ

Thứ tự ưu tiên là thu hồi hoặc vô hiệu hóa credential đã lộ, cấp credential thay thế với quyền hẹp hơn, rồi xác định phạm vi truy cập và sử dụng bất thường. Đồng thời xử lý những nơi lưu bản sao như log, artifact, cache, ảnh build và lịch sử repository theo quy trình của tổ chức.

Xóa một dòng trong commit mới không thu hồi token và không xóa các bản sao cũ. Không dùng lại token cũ sau khi đã sửa `.gitignore`.

## 10. Sản phẩm mẫu: phát hành CLI chuyển tên miền sang ASCII

### Bối cảnh và đầu vào đã phê duyệt

Nhóm phát hành một CLI nhỏ trên Linux, CPython 3.12. CLI dùng distribution `idna==3.10` để chuyển tên miền Unicode sang dạng ASCII dùng trong DNS. Phiên bản này không có phụ thuộc runtime bắc cầu; dự án chỉ có một phụ thuộc cần khóa. Đầu vào cụ thể là wheel thuần Python `approved-artifacts/idna-3.10-py3-none-any.whl`, được nhóm phụ trách nguồn cung duyệt và chuyển vào vùng artifact chỉ đọc. Ví dụ **không tải wheel đầu tiên từ một nguồn bất kỳ rồi tự coi là đã duyệt**.

Môi trường đầu vào còn phải đáp ứng: pip của môi trường ảo đã có sẵn, cấu hình `PIP_*` và cấu hình pip ngoài dự án đã được rà soát theo mục 3, thư mục làm việc mới chưa có `requirements.lock`, `.venv` hoặc `wheelhouse`. Bước chuẩn bị artifact có thể cần credential đọc kho; toàn bộ bước cài và chạy dưới đây không cần token hay index.

Sản phẩm đầu ra gồm `requirements.lock` có hash thật được tính từ wheel đã duyệt, bộ wheel cục bộ, môi trường ảo được cài không dùng index và CLI xử lý cả đầu vào hợp lệ lẫn lỗi.

### Tệp tạo lock từ artifact đã duyệt: `make_lock.py`

```python
from hashlib import sha256
from pathlib import Path

wheel = Path("approved-artifacts/idna-3.10-py3-none-any.whl")
if not wheel.is_file():
    raise SystemExit("Thiếu wheel đã phê duyệt; không tạo lock.")

digest = sha256(wheel.read_bytes()).hexdigest()
line = f"idna==3.10 --hash=sha256:{digest}\n"
with Path("requirements.lock").open("x", encoding="utf-8") as lock:
    lock.write(line)
print("Đã tạo requirements.lock; cần review trước khi cài.")
```

Đây là tiện ích cho **một artifact đã được duyệt**, không phải trình giải phụ thuộc tổng quát. Khi ứng dụng có thêm phụ thuộc bắc cầu, phải giải đủ closure và phê duyệt từng artifact trước khi tạo lock đầy đủ. Chế độ mở tệp `x` từ chối ghi đè lock cũ, tránh biến lỗi hash thành thao tác tự chấp nhận tệp mới.

### Tệp ứng dụng hoàn chỉnh: `domain_ascii.py`

```python
import argparse
import sys

import idna


def main() -> int:
    parser = argparse.ArgumentParser(description="Đổi tên miền Unicode sang ASCII")
    parser.add_argument("domain", help="Tên miền cần chuyển, không kèm giao thức")
    args = parser.parse_args()
    try:
        result = idna.encode(args.domain, uts46=True).decode("ascii")
    except idna.IDNAError:
        print("Tên miền không hợp lệ.", file=sys.stderr)
        return 2
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Quy trình đầu-cuối và điều kiện nghiệm thu

Lưu hai tệp trên trong thư mục làm việc có thư mục `approved-artifacts`, rồi chạy trên đúng môi trường đích:

```bash
python3.12 -m venv .venv
.venv/bin/python make_lock.py
```

Dừng tại đây để review tên distribution, phiên bản, nguồn gốc artifact và dòng hash vừa sinh. Lưu lock đã duyệt vào nhánh phát hành được bảo vệ. Chỉ sau khi review đạt mới tiếp tục:

```bash
mkdir wheelhouse
cp approved-artifacts/idna-3.10-py3-none-any.whl wheelhouse/

.venv/bin/python -m pip install \
  --no-index \
  --find-links=wheelhouse \
  --only-binary=:all: \
  --require-hashes \
  -r requirements.lock

.venv/bin/python -m pip check
.venv/bin/python domain_ascii.py bücher.de
```

Kết quả lệnh CLI là `xn--bcher-kva.de` với mã thoát `0`; `pip check` phải thành công. Bộ phát hành bàn giao kèm mã CLI, lock, wheelhouse được bảo vệ, môi trường đích và kết quả kiểm thử. Khi triển khai lại, dùng **lock đã duyệt**, không chạy lại tiện ích tạo lock để thay hash từ một bản tải mới.

Kiểm thử nhánh ngoại lệ riêng:

```bash
.venv/bin/python domain_ascii.py 'bad domain'
```

Lệnh phải ghi `Tên miền không hợp lệ.` vào stderr và thoát mã `2`, không in traceback. Trong kiểm thử tự động, đánh giá mã thoát dự kiến thay vì coi lần chạy cố ý nhập sai là một bản phát hành hỏng.

### Phân tích quyết định thiết kế và trường hợp biên

1. **Một wheel đã duyệt, một dòng khóa đủ:** `idna` ở phiên bản đã chọn không có phụ thuộc runtime bắc cầu nên lock một dòng là đủ cho ví dụ này. Không suy rộng đặc điểm đó sang thư viện web, driver cơ sở dữ liệu hoặc máy chủ ASGI.
2. **Tách phê duyệt khỏi đối chiếu:** bước tạo hash chỉ ghi nhận byte của artifact đã được phê duyệt. Bước pip cài sau đó kiểm tra lại hash từ lock; người sửa artifact không được tự ý sửa cả lock để qua kiểm tra.
3. **Không cần credential ở môi trường chạy:** wheelhouse và `--no-index` loại nhu cầu truy cập kho trong luồng mẫu. Runner vẫn cần hạn chế mạng để bảo đảm offline thật, và không được thêm URL trực tiếp vào lock.
4. **Xử lý lỗi có chủ đích:** CLI dùng thư viện IDNA thay vì tự thay ký tự Unicode, đồng thời chuyển lỗi xác thực tên miền thành mã thoát ổn định để script gọi có thể xử lý.

Nếu wheel bị sửa sau khi khóa, cài đặt phải thất bại do hash không khớp; giữ bằng chứng đã làm sạch và đối chiếu artifact gốc, không sinh lại lock cho qua. Nếu thiếu wheel, dừng và phục hồi đúng artifact đã duyệt; không mở lại index để tìm tạm. Nếu lock đã tồn tại, `make_lock.py` từ chối ghi đè; cập nhật phụ thuộc phải là một thay đổi mới có review, không phải sửa tự động trong job triển khai. Hash và quyền chỉ đọc vẫn không thay thế kiểm soát người có quyền thay vùng artifact hoặc nhánh phát hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thêm `--extra-index-url` rồi gọi đó là “kho dự phòng nội bộ” | Pip không ràng buộc tên package với kho; tên nội bộ có thể được chọn từ nguồn công khai | Dùng kho tổ chức kiểm soát cả upstream và tên nội bộ, hoặc ràng buộc nguồn bằng công cụ có hỗ trợ; review nguồn của từng package mới |
| Có `pip.conf` trong repository nên bỏ qua cấu hình runner | Biến `PIP_*`, cấu hình hệ thống hoặc tùy chọn trong requirements có thể đổi nguồn thực tế | Rà lệnh CI, biến môi trường và cấu hình nhiều phạm vi; chỉ xem đầu ra chẩn đoán trong nơi kiểm soát và làm sạch trước khi chia sẻ |
| Chỉ ghim phụ thuộc trực tiếp và hash một package | Phụ thuộc bắc cầu chưa được khai báo có hash làm hash-checking thất bại hoặc bị bỏ kiểm tra nếu tắt chế độ | Tạo lock bao phủ closure runtime, phiên bản chính xác và hash cho từng artifact được phép; giữ `--require-hashes` ở lệnh CI |
| Tự tính hash của tệp mới sau mọi lỗi mismatch | Biến artifact chưa rõ nguồn thành giá trị kỳ vọng, che mất khả năng artifact bị thay thế | Dừng job, đối chiếu lock và artifact đã duyệt; chỉ đổi hash trong thay đổi phụ thuộc có xác minh và review |
| Thêm `--trusted-host` để sửa lỗi chứng chỉ | Nới kiểm tra kết nối thay vì sửa chuỗi tin cậy, tăng nguy cơ nhận nội dung từ đầu nối không an toàn | Kiểm tra host, giờ hệ thống, proxy và CA tổ chức; cấu hình CA được duyệt và giữ kiểm tra TLS |
| Xóa token khỏi tệp nhưng tiếp tục dùng token đã commit | Lịch sử Git, log hoặc tầng ảnh có thể vẫn giữ bản sao; credential còn hiệu lực | Thu hồi token, cấp token mới quyền hẹp, rà dấu vết truy cập và xử lý bản sao; tách token đọc khỏi publish |
| Bật `--no-index` nhưng để URL trực tiếp trong lock | `--no-index` chặn tìm index, không chặn mọi đường mạng | Chặn URL ngoài chính sách khi review lock, chỉ cài từ wheelhouse đã duyệt và hạn chế mạng của runner |

## Bài thực hành

Bốn bài sau độc lập với nhau. Các tên nội bộ trong bài là giả định, không yêu cầu tìm hoặc cài package thật mang các tên đó.

### Bài 1. Phân loại dữ liệu cấu hình

**Đầu vào:** một thay đổi repository có bốn bản ghi: (a) `idna==3.10`; (b) `index-url = https://packages.example.invalid/simple/`; (c) hash SHA-256 của wheel đã được phê duyệt; (d) một tệp `.netrc` chứa token đọc kho còn hiệu lực. Giả định tổ chức cho phép lưu tên package và địa chỉ kho trong repository riêng tư, nhưng không cho phép lưu credential.

**Đầu ra:** lập bảng bốn dòng, mỗi dòng nêu bản ghi kiểm soát điều gì, có được commit không và cần điều kiện gì. Nêu thêm hành động đầu tiên nếu bản ghi (d) đã được đẩy lên repository.

### Bài 2. Thiết kế nguồn khi có tên nội bộ

**Đầu vào:** CI cài yêu cầu chưa ghim `billing-core`, dùng PyPI làm index chính và kho nội bộ làm `extra-index-url`. Kho nội bộ có `billing-core` phiên bản `2.4.1` được duyệt; nguồn công khai có ứng viên phiên bản cao hơn chưa được duyệt. Nhóm chỉ muốn dùng bản nội bộ, và kho tổ chức có chức năng proxy nguồn công khai.

**Đầu ra:** giải thích vì sao cấu hình hiện tại không bảo đảm mục tiêu; viết chính sách nguồn thay thế gồm một URL index phía client, quy tắc cho tên nội bộ ở phía kho và ba điều kiện duyệt trước triển khai. Không dùng tiền tố tên hoặc thứ tự URL làm biện pháp bảo vệ duy nhất.

### Bài 3. Xử lý sai artifact mà không nới chính sách

**Đầu vào:** dịch vụ đích là Linux ARM64, CPython 3.12. Lock cho package native giả định `native-codec==1.2.0` chỉ phê duyệt hash của wheel CPython 3.11 trên Windows x86-64. Job giữ `--only-binary=:all:` và `--require-hashes`, nhưng chỉ có wheel Windows trong wheelhouse. Một thành viên đề nghị đổi hash theo tệp vừa tải hoặc bỏ `--only-binary` để build tại lúc triển khai.

**Đầu ra:** nêu nguyên nhân không cài được, quyết định cho job hiện tại và một quy trình sửa gồm ít nhất ba bước. Chỉ rõ khi nào được cập nhật lock và vì sao không được dùng hash wheel Windows cho artifact khác.

### Bài 4. Rà soát tổng hợp API và worker

Một nhóm triển khai API và worker từ cùng một repository. Job CI có những đặc điểm sau:

- Tải package công khai từ PyPI và thêm kho nội bộ qua `--extra-index-url`.
- Có package nội bộ giả định tên `billing-core`.
- `requirements.txt` ghim các phụ thuộc trực tiếp bằng `==`, nhưng không liệt kê đầy đủ phụ thuộc bắc cầu và không có hash.
- Token đọc và publish được gộp chung, lưu trong một URL cấu hình đã commit.
- Khi gặp lỗi chứng chỉ, nhóm thêm `trusted-host` để bỏ qua lỗi.
- Bước triển khai chạy một lệnh cài máy chủ ASGI ngoài requirements.

**Đầu ra:** một bản rà soát trả lời đủ bốn yêu cầu sau:

1. Chỉ ra những rủi ro mà việc ghim `==` chưa giải quyết.
2. Đề xuất luồng cài đặt có thể kiểm tra được nguồn và artifact cho cả API lẫn worker.
3. Nêu việc phải làm ngay với token, và việc cần sửa lâu dài trong CI.
4. Giải thích vì sao thêm hash cho riêng `billing-core` vẫn chưa đủ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đối chiếu có thể là:

| Bản ghi | Vai trò | Quyết định |
|---|---|---|
| (a) `idna==3.10` | Chọn distribution và phiên bản | Có thể commit; vẫn cần duyệt nguồn và đủ lock có hash vì pin không xác định byte artifact |
| (b) URL index không có credential | Khai báo nguồn tìm package | Có thể commit theo giả định phân loại dữ liệu của đề; phải dùng URL kho thật đã duyệt khi chạy và rà cấu hình ghi đè |
| (c) SHA-256 đã duyệt | Giá trị kỳ vọng để đối chiếu artifact | Có thể commit cùng lock được bảo vệ; ghi đúng tệp, phiên bản và môi trường hỗ trợ vì hash của tệp khác không thay thế được |
| (d) `.netrc` có token | Cấp danh tính và quyền truy cập | Không commit; cấp qua secret store hoặc tệp tạm quyền hẹp ngoài repository |

Nếu token đã bị đẩy lên repository, hành động đầu tiên là thu hồi hoặc vô hiệu hóa token, rồi thay credential và xử lý các bản sao theo quy trình sự cố. Chỉ xóa dòng hoặc thêm `.gitignore` không làm token cũ hết hiệu lực.

**Bài 2.** `extra-index-url` thêm vùng tìm kiếm chứ không tạo quan hệ “tên nội bộ chỉ ở kho nội bộ”; ứng viên ngoài ý muốn vẫn có thể tham gia lựa chọn. Client chỉ dùng index HTTPS của tổ chức. Phía kho phải giữ namespace/tên nội bộ ở vùng riêng, cấm fallback hoặc proxy công khai cho các tên đó; chỉ proxy các package công khai thuộc chính sách cho phép. Ba điều kiện duyệt: (1) danh tính distribution, nguồn và phiên bản đã được xác nhận; (2) lock bao phủ toàn bộ runtime với hash artifact đúng đích; (3) cài trong môi trường sạch từ wheelhouse đã xác minh và kiểm thử ứng dụng thành công. Một URL duy nhất phía client không đủ nếu quy tắc upstream của máy chủ vẫn cho lấy nhầm tên nội bộ.

**Bài 3.** Wheel có tag Python, hệ điều hành và kiến trúc không khớp đích, nên pip phải từ chối; hash hợp lệ của nó cũng không làm wheel tương thích. Giữ job thất bại. Quy trình sửa: (1) xác nhận bộ tag môi trường đích; (2) tìm wheel đúng đích từ nguồn được duyệt hoặc build riêng trong builder kiểm soát cả build dependencies; (3) phê duyệt artifact kết quả, cập nhật hash/lock cho đích Linux ARM64 trong thay đổi được review; (4) tạo wheelhouse mới và kiểm thử cài sạch. Mỗi hash gắn với byte một artifact cụ thể, do đó không chuyển hash Windows sang wheel Linux. Không build nguồn tự phát ở deploy vì lock runtime không quản lý đầy đủ đầu vào build.

**Bài 4.** Bản rà soát cần có đủ bốn phần:

1. Nguồn bổ sung không tạo ràng buộc tên nội bộ với kho nội bộ; pin trực tiếp chưa khóa đủ đồ thị phụ thuộc hoặc các artifact, chưa xử lý credential lộ và TLS bị nới kiểm tra. Cần chính sách nguồn rõ ràng ở trình cài và máy chủ kho.
2. Lock cần chứa closure runtime phù hợp, bao gồm máy chủ ASGI và các gói riêng cho worker nếu được dùng. Giải phụ thuộc và duyệt artifact ở bước riêng; tải wheel có hash cho từng đích, rồi cài vào môi trường sạch không dùng index. Hạn chế mạng và kiểm thử cả đường khởi động API lẫn worker, thay vì cài bổ sung ngoài lock sau đó.
3. Token đã commit cần bị thu hồi, không chỉ di chuyển sang biến môi trường. Tách quyền đọc khỏi publish, cấp credential ngắn hạn khi có thể, giới hạn job/nhánh được truy cập secret và rà log, ảnh build, cache. Sửa chuỗi tin cậy TLS thay vì duy trì `trusted-host` như giải pháp mặc định.
4. Hash cho một package không bảo vệ các package khác hoặc build dependencies. Tập hash hợp lệ vẫn cần được quản lý trong lock được bảo vệ; mọi artifact runtime cần thuộc tập đã duyệt và mọi công đoạn build cần kiểm soát đầu vào riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `package-a==2.4.1` chưa bảo đảm ứng dụng cài đúng artifact được duyệt?
2. Một wheel tải từ nguồn chưa xác minh có hash mới tính khớp với chính nó. Có thể kết luận wheel đáng tin không? Vì sao?
3. `--no-index --find-links=wheelhouse` có phải là hàng rào chặn mạng hoàn chỉnh không?
4. `--extra-index-url` có nghĩa là “chỉ thử kho phụ khi kho chính không tìm thấy” không? Hệ quả đối với tên nội bộ là gì?
5. Lock runtime có hash đầy đủ có tự khóa được compiler, build dependencies và ảnh nền container khi build từ `sdist` không?
6. Vì sao di chuyển token đã commit sang biến môi trường không phải là xử lý xong sự cố?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa đủ.** Cùng một phiên bản có thể có nhiều wheel và sdist, và yêu cầu phiên bản chưa chỉ định chính sách nguồn. Cần xác định nguồn được phép và tập hash của artifact đúng môi trường đích.
2. **Không.** Hash mới chỉ chứng minh byte đang đối chiếu không đổi so với giá trị vừa tính. Nó không xác nhận nguồn gốc, tác giả hay tính an toàn; giá trị kỳ vọng phải xuất phát từ artifact đã được phê duyệt.
3. **Không.** Nó ngăn pip tìm qua index nhưng URL trực tiếp hoặc bước khác của pipeline vẫn có thể truy cập mạng. Cần review lock và hạn chế mạng ở runner/container để bảo đảm offline.
4. **Không.** Pip xem các vị trí tìm kiếm để chọn ứng viên phù hợp, không gắn tên nội bộ với kho phụ. Cần kiểm soát nguồn và quy tắc upstream để tránh lấy nhầm ứng viên công khai.
5. **Không.** Hash runtime đối chiếu artifact runtime, không tự đóng băng đầu vào build. Cần builder, công cụ, build dependencies, thư viện hệ điều hành và ảnh nền được quản lý riêng, rồi phê duyệt wheel kết quả.
6. **Vì credential cũ vẫn có thể dùng được.** Bản sao ở lịch sử Git, log hoặc tầng ảnh không mất đi khi sửa tệp mới. Phải thu hồi token, đánh giá truy cập và xử lý bản sao, sau đó mới thay bằng cơ chế cấp an toàn hơn.

</details>

## Checklist trước khi xuất bản

Trước khi coi pipeline đủ điều kiện phát hành, nhóm kiểm chứng từng tiêu chí sau:

- [ ] Ghi rõ nguồn lấy package và kiểm tra tên nội bộ không thể bị giải quyết sang nguồn công khai ngoài ý muốn.
- [ ] Rà các biến `PIP_*`, tệp cấu hình nhiều phạm vi, lệnh CI và requirements lồng nhau để phát hiện nguồn bị ghi đè.
- [ ] Lock bao phủ phụ thuộc bắc cầu, máy chủ và driver runtime; không có lệnh cài bổ sung ngoài lock sau bước xác minh.
- [ ] Xác nhận từng artifact tương thích phiên bản Python, nền tảng, CPU và ABI của đích triển khai.
- [ ] Mỗi artifact được chấp nhận có hash từ nguồn phê duyệt; thay đổi lock có người review và nhánh phát hành được bảo vệ.
- [ ] Bước cài dùng wheelhouse riêng đã xác minh, giữ `--require-hashes` và không tự rơi về build nguồn; nếu phải build thì có pipeline riêng kiểm soát đầu vào.
- [ ] Lock không chứa URL ngoài chính sách; runner áp dụng hạn chế mạng khi yêu cầu cài offline thật sự.
- [ ] Credential được cấp cho đúng job, đúng quyền và đúng thời hạn; job của mã chưa tin cậy không nhận secret nội bộ.
- [ ] Kiểm tra TLS còn bật, CA đúng, không có `trusted-host` dùng làm cách né lỗi chứng chỉ mặc định.
- [ ] Log, ảnh build, wheelhouse và cache được bảo vệ theo dữ liệu chứa trong đó; diff và bản chia sẻ chẩn đoán không có token.
- [ ] Tái tạo được môi trường sạch, chạy `pip check`, kiểm thử ứng dụng và cả các nhánh lỗi như hash sai hoặc thiếu wheel; khi thất bại không tự cập nhật hash.
- [ ] Quy trình sự cố nêu cách thu hồi token, tìm bản phát hành bị ảnh hưởng, xử lý bản sao và dựng lại môi trường từ lock đã duyệt.

## Ghi nhớ

Kiểm soát nguồn trả lời **“được tìm ở đâu”**. Hash trả lời **“có đúng tệp đã cho phép không”**. Quản lý bí mật trả lời **“ai được truy cập bằng quyền gì”**. Một quy trình quản lý phụ thuộc đáng tin cậy phải nối cả ba câu trả lời với lock, môi trường đích và kiểm thử của ứng dụng Python thực tế.

## Tài liệu tham khảo

- [pip — Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): Tra cứu hash-checking mode, yêu cầu khóa phiên bản và hash cho phụ thuộc, cùng lưu ý về bản phân phối nhị phân.
- [pip — Configuration](https://pip.pypa.io/en/stable/topics/configuration/): Tra cứu phạm vi tệp cấu hình, biến môi trường, `PIP_CONFIG_FILE` và thứ tự ưu tiên cấu hình.
- [pip — Authentication](https://pip.pypa.io/en/stable/topics/authentication/): Tra cứu các cơ chế xác thực mà pip hỗ trợ, gồm `.netrc` và keyring, cùng các điều kiện sử dụng.
- [pip — pip install](https://pip.pypa.io/en/stable/cli/pip_install/): Tra cứu các tùy chọn nguồn, `--no-index`, `--find-links`, `--extra-index-url` và cảnh báo dependency confusion.
- [pip — HTTPS certificates](https://pip.pypa.io/en/stable/topics/https-certificates/): Tra cứu kiểm tra chứng chỉ HTTPS và cách cung cấp CA tin cậy, thay cho việc bỏ kiểm tra TLS.
