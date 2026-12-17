# Cài đặt phụ thuộc từ dữ liệu khóa và tận dụng cache build

> **Trọng tâm bài học:** phân tích tính nhất quán của bản khóa, bộ wheel đã duyệt và ranh giới cache khi chuẩn bị một CLI Python offline. **Nguyên tắc cốt lõi:** hồ sơ phụ thuộc quyết định kết quả cần có; cache chỉ giảm công việc lặp lại và không thay thế bằng chứng về đầu vào đã duyệt.

## Mục tiêu học tập

- Phân biệt khai báo phụ thuộc, bản khóa, wheelhouse, môi trường cài đặt và cache bằng vai trò của từng thành phần.
- Kiểm chứng trên hồ sơ tĩnh rằng khai báo, bản khóa, bundle và môi trường đích cùng thuộc một lần duyệt.
- Thiết kế thứ tự sao chép để một thay đổi chỉ ở mã nguồn không làm đổi đầu vào bước phụ thuộc.
- Giải thích trạng thái `HIT` hoặc `MISS` được gán mà không suy diễn thành một lần kiểm tra hash hay cài đặt đã chạy.
- Lập phiếu kết luận có điều kiện, gồm trường hợp thiếu wheel hoặc khai báo chưa đồng bộ, mà không cần thực thi công cụ.

Một thay đổi nhỏ ở phần hiển thị của CLI không nên buộc nhóm phát triển chuẩn bị lại toàn bộ phụ thuộc. Ngược lại, một thay đổi phụ thuộc đã được duyệt phải đi vào môi trường ứng dụng, dù lần chuẩn bị trước có cache. Hai mục tiêu này bổ trợ nhau: dữ liệu khóa mô tả **cần dùng gì**, còn cache giúp tránh lặp lại **công việc không đổi**.

Trong chương Container hóa của module phát triển ứng dụng Python, bài này tập trung vào ranh giới giữa hai việc đó. Sau bài học, người học có thể đọc đầu vào phụ thuộc, thiết kế thứ tự sao chép hợp lý, và giải thích một kết quả cache mà không suy diễn quá mức.

**Phạm vi thực hành:** chỉ phân tích hồ sơ tĩnh của một CLI lành tính do nhóm sở hữu. Tất cả tên gói, phiên bản gói của fixture, nhãn artifact, thời gian và kết quả bên dưới là dữ liệu học tập tổng hợp. Không có wheel, image, digest hay kết quả kiểm tra hash thực tế được cung cấp. Không chạy cài đặt, build image, truy cập registry, tải gói hoặc chạy ứng dụng trong bài này.

## 1. Dữ liệu khóa không phải là thư mục cache

### Những đầu vào có vai trò khác nhau

| Thành phần | Câu hỏi cần trả lời trong dự án |
|---|---|
| Khai báo phụ thuộc trực tiếp | Ứng dụng chấp nhận thư viện nào, với khoảng phiên bản nào? |
| Kết quả khóa đã duyệt | Với môi trường đích, chọn phiên bản cụ thể nào, gồm cả phụ thuộc gián tiếp? |
| Bộ artifact cục bộ | Những tệp phân phối cần thiết đã được chuẩn bị đầy đủ chưa? |
| Môi trường cài đặt | Interpreter thực sự sẽ nhìn thấy những gói nào? |
| Cache | Có kết quả công việc hoặc dữ liệu trung gian nào có thể tái sử dụng? |

Không dùng câu “máy này đã có cache” để thay cho câu trả lời về phụ thuộc. Trong thiết kế của bài, nguồn quyết định là hồ sơ phụ thuộc được duyệt; cache không được trở thành một yêu cầu ngầm để ứng dụng tồn tại.

Một requirements file là đầu vào của pip và không bắt buộc phải mang tên `requirements.txt`. Do đó, dự án có thể đặt tên `requirements.lock` cho một tệp cùng định dạng. Đuôi `.lock` không tự làm cho một danh sách khoảng phiên bản trở thành kết quả khóa đầy đủ. [Định dạng requirements của pip](https://pip.pypa.io/en/stable/reference/requirements-file-format/).

`pylock.toml` là một định dạng khóa được chuẩn hóa riêng cho môi trường Python có thể tái lập. Nó không phải tên gọi khác của mọi requirements file. Khi đổi công cụ, phải kiểm tra định dạng mà phiên bản công cụ thực sự đọc được; không đổi đuôi tệp để giả định tương thích. [Đặc tả pylock.toml của PyPA](https://packaging.python.org/en/latest/specifications/pylock-toml/).

### Khóa đến mức nào?

Ghim phiên bản giúp tránh thay đổi ngoài dự kiến khi phiên bản mới xuất hiện. Ghim cả cây phụ thuộc chặt hơn việc chỉ ghi tên thư viện trực tiếp. Tuy nhiên, cùng tên và phiên bản chưa mô tả hết tệp phân phối hay nền tảng. Một wheelhouse là bộ tệp được chuẩn bị cho việc cài đặt không cần máy chủ chỉ mục; khả năng dùng lại nó vẫn phụ thuộc môi trường đích. [Cài đặt có thể lặp lại với pip](https://pip.pypa.io/en/stable/topics/repeatable-installs/).

Vì vậy, với dự án này, một bản phát hành được mô tả bằng bộ hồ sơ:

```text
mã nguồn ứng dụng
+ kết quả khóa phụ thuộc đã duyệt
+ bộ wheel được duyệt tương ứng
+ mô tả interpreter, hệ điều hành, kiến trúc và công cụ
+ chính sách cài đặt
```

Đây là quy ước thiết kế cho tình huống học tập, không phải công thức bảo đảm image có byte giống hệt nhau. Khóa phụ thuộc Python cũng không khóa tự động thư viện hệ điều hành hay mọi chi tiết của base image.

## 2. Fixture: CLI tổng hợp số lượng hàng từ CSV

### Mục đích và dữ liệu

Nhóm giả định sở hữu CLI `stock-summary`. Nó đọc CSV cục bộ và in tổng số lượng theo mã hàng. Không có mạng, tài khoản, cơ sở dữ liệu hay dịch vụ bên ngoài trong chức năng này.

Đầu vào tổng hợp:

```csv
sku,quantity
A01,2
B02,4
A01,3
```

Kết quả nghiệp vụ mong đợi, suy ra bằng phép cộng chứ không phải output đã chạy:

```text
A01: 5
B02: 4
TOTAL: 9
```

Một thay đổi định dạng từ `A01: 5` sang `A01 | 5` là thay đổi mã nguồn, không tự nó tạo nhu cầu đổi thư viện.

Cây tài liệu giả định của fixture:

```text
stock-summary/
├── requirements.in
├── requirements.lock
├── wheelhouse/
│   ├── demo_table-0.4.0-py3-none-any.whl   [chỉ là tên minh họa]
│   └── demo_width-0.2.0-py3-none-any.whl   [chỉ là tên minh họa]
├── src/
│   └── stock_summary.py
├── samples/
│   └── quantities.csv
└── .dockerignore
```

Cây này **không phải các tệp đính kèm để sử dụng**. Các gói `demo-table` và `demo-width` là gói hư cấu của fixture, không phải khuyến nghị tìm hay cài gói trên một chỉ mục công cộng.

### Hồ sơ môi trường và cây phụ thuộc

| Thuộc tính | Giả định của tình huống |
|---|---|
| Interpreter | CPython 3.12, môi trường Linux |
| Kiến trúc | `linux/amd64` |
| Nền hệ thống | Nhãn `BASE-A`, đã được nhóm lựa chọn và có sẵn |
| Công cụ cài đặt | Nhãn `PIP-A`, phiên bản chính xác được giữ cố định trong hồ sơ dự án |
| Phụ thuộc trực tiếp | `demo-table` |
| Phụ thuộc của `demo-table==0.4.0` | `demo-width==0.2.0` theo metadata giả định |
| Bộ tệp tương ứng | Nhãn `BUNDLE-A`, chỉ gồm các wheel đã duyệt cho fixture |

`BASE-A`, `PIP-A` và `BUNDLE-A` là nhãn tham chiếu trong đề, không phải digest hay số phiên bản có thể tra cứu. Bài không khẳng định đã xác minh một môi trường thật.

Một khai báo đầu vào có thể biểu diễn ý định của tác giả như sau:

```text
# requirements.in — dữ liệu giả định
# Chỉ nêu phụ thuộc trực tiếp và khoảng phiên bản chấp nhận.
demo-table>=0.4,<0.5
```

Còn bản **sơ đồ** của kết quả khóa là:

```text
# requirements.lock — SƠ ĐỒ, KHÔNG DÙNG ĐỂ CÀI
# Các chỗ giữ chỗ bên dưới KHÔNG phải chuỗi SHA-256 hợp lệ.
demo-table==0.4.0 \
    --hash=sha256:HASH_THAT_CUA_WHEEL_DEMO_TABLE

demo-width==0.2.0 \
    --hash=sha256:HASH_THAT_CUA_WHEEL_DEMO_WIDTH
```

Điểm cần đọc là sự xuất hiện của cả gói trực tiếp và gián tiếp, mỗi gói có phiên bản cụ thể và vị trí cho hash của artifact đã duyệt. Không điền một dãy ký tự tùy ý rồi coi là bằng chứng xác minh. Sơ đồ cố ý không chứa giá trị hash thực và không phải đầu vào cài đặt hợp lệ.

Trong hash-checking mode của pip, mọi requirement và phụ thuộc đều cần hash và phải được ghim theo quy định của công cụ. Một gói có thể có nhiều hash cho các artifact được chấp nhận. Hash đối chiếu tệp với dữ liệu đã duyệt; nó không tự chứng nhận tính đúng đắn nghiệp vụ của thư viện. [Hash-checking mode của pip](https://pip.pypa.io/en/stable/topics/secure-installs/).

## 3. Tách bước chọn phụ thuộc khỏi bước tiêu thụ phụ thuộc

### Quy trình dự án đề xuất

Trong tình huống này, nhóm dùng hai luồng khác nhau:

**Luồng thay đổi phụ thuộc:**

1. Tác giả nêu lý do cần thay đổi thư viện và sửa khai báo trực tiếp.
2. Công cụ khóa được cấu hình cho môi trường đích tạo lại kết quả khóa từ nguồn gói được nhóm cho phép.
3. Người duyệt xem toàn bộ thay đổi của cây phụ thuộc, không chỉ một dòng thư viện trực tiếp.
4. Nhóm chuẩn bị bộ wheel tương ứng và hồ sơ nhận diện môi trường.
5. Chỉ sau khi duyệt, bộ đầu vào mới trở thành phiên bản được phép dùng.

**Luồng tiêu thụ để phát hành:**

1. Nhận bản mã nguồn và bộ đầu vào đã duyệt.
2. Kiểm tra chúng cùng một phiên bản hồ sơ.
3. Cài theo kết quả khóa, không tự ý chọn lại phiên bản “mới nhất”.
4. Ghi nhận môi trường và kết quả của quy trình phát hành theo chính sách dự án.

Đây là luồng thiết kế, không phải các thao tác đang được thực hiện trong bài. Việc chuẩn bị artifact thực tế nằm ngoài bài thực hành tĩnh này.

Với hệ công cụ pip, `pip-compile` của pip-tools có thể tạo requirements đã ghim từ `requirements.in` hoặc `pyproject.toml`; tùy chọn `--generate-hashes` bổ sung hash. Kết quả phụ thuộc môi trường chạy công cụ, nên dự án cần giữ lại đầu vào và hồ sơ môi trường cùng với đầu ra. [Tài liệu chính thức pip-tools](https://pip-tools.pypa.io/en/stable/).

### Những quyết định phải có trước khi tiêu thụ bản khóa

Đối với `stock-summary`, phiếu duyệt nội bộ có thể ghi:

```text
Ho-so: RELEASE-A
Ma-nguon: SRC-A
Khai-bao: DECL-A
Khoa: LOCK-A
Bo-wheel: BUNDLE-A
Moi-truong: BASE-A / CPython-3.12 / linux-amd64 / PIP-A
Nguon: bo-tai-nguyen-cuc-bo-do-nhom-so-huu
Trang-thai: du-dieu-kien-phan-tich-tinh
```

Đây chỉ là phiếu giả lập. `LOCK-A` không chứng minh đã tính checksum, và `du-dieu-kien-phan-tich-tinh` không có nghĩa đã cài thành công.

Nếu `requirements.in` đã đổi nhưng `requirements.lock` vẫn thuộc phiếu cũ, hồ sơ chưa đồng bộ. pip đọc requirements file được đưa vào, không tự chứng minh rằng nó còn khớp ý định của một tệp `.in` khác. Nhóm phải giải quyết chênh lệch này trong quy trình khóa và duyệt, không dùng cache để che đi công việc còn thiếu.

## 4. Chính sách cài đặt offline: đọc được gì từ cấu hình?

Bảng sau giải thích các thành phần của một **thiết kế cài đặt**, không yêu cầu chạy chúng:

| Thành phần chính sách | Ý nghĩa khi đọc cấu hình |
|---|---|
| `-r requirements.lock` | Chỉ rõ requirements file được tiêu thụ |
| `--no-index` | Không tra máy chủ chỉ mục gói |
| `--find-links=/opt/wheelhouse` | Tìm tệp phân phối trong thư mục cục bộ đã chỉ định |
| `--only-binary=:all:` | Chỉ chấp nhận wheel, không lấy source distribution để biên dịch |
| `--require-hashes` | Yêu cầu kiểm tra hash theo dữ liệu trong requirements |

Các tùy chọn này có các trách nhiệm riêng. `--no-index` không biến một URL trực tiếp trong requirements thành tệp cục bộ. Trong thiết kế của fixture, danh sách chỉ có gói ghim phiên bản, đường dẫn tìm wheel là cục bộ, và không có URL từ xa. [Tham chiếu pip install](https://pip.pypa.io/en/stable/cli/pip_install/).

Tên wheel có các tag về Python, ABI và nền tảng. Vì vậy “đúng số phiên bản” chưa đủ để kết luận “dùng được cho interpreter này”. Nhãn `py3-none-any` của các wheel hư cấu trong đề chỉ giúp đơn giản hóa phần tương thích; nó không xác nhận một artifact thật đã được kiểm tra. [Đặc tả platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/).

Khi thiếu wheel đã duyệt cho một gói, kết luận đúng của hồ sơ là **chưa đủ đầu vào offline**. Không biến việc thiếu đầu vào thành một lý do để âm thầm thay đổi chính sách phát hành. Với fixture này, cả hai wheel là thành phần bắt buộc của `BUNDLE-A`, kể cả khi một máy khác từng có bản cài đặt trước đó.

## 5. Đặt ranh giới cache theo đầu vào thực sự của bước cài

### Sơ đồ thứ tự, không phải Dockerfile để chạy

Build context là tập tệp mà quá trình build có thể truy cập; `.dockerignore` loại các đường dẫn khỏi context. Với CLI này, nhóm chỉ cần đưa các đầu vào thuộc phạm vi phát hành vào context. Không nên mang môi trường `.venv` từ máy phát triển vào để thay cho hồ sơ phụ thuộc. [Build context của Docker](https://docs.docker.com/build/concepts/context/).

Dưới đây là **giả mã có cú pháp gợi nhớ Dockerfile**, cố ý không hoàn chỉnh và không thực thi được. Nó không chọn image, không kéo frontend, không thực hiện cài đặt và không định nghĩa lệnh chạy ứng dụng:

```text
BASE-A                                        # nền đã duyệt, chỉ là nhãn
WORKDIR /app
COPY requirements.lock -> /app/requirements.lock
COPY wheelhouse/ -> /opt/wheelhouse/
INSTALL_FROM_APPROVED_LOCAL_LOCK               # ký hiệu bước, không phải lệnh
COPY src/ -> /app/src/
```

Bước `INSTALL_FROM_APPROVED_LOCAL_LOCK` được hiểu theo chính sách ở mục 4. Nó nhận bản khóa và bộ wheel, tạo môi trường phụ thuộc. Phần mã nguồn CLI xuất hiện **sau** ranh giới này. Giả định của fixture là bước đó không đọc mã nguồn để quyết định phụ thuộc và không đóng gói chính ứng dụng.

Nguyên tắc tối ưu thông thường là đặt công việc ít thay đổi trước, công việc thường thay đổi sau. Tách sao chép tệp phụ thuộc khỏi sao chép toàn bộ mã nguồn giúp một sửa đổi nguồn không kéo theo việc chuẩn bị lại phụ thuộc. [Tối ưu cache trong Docker Build](https://docs.docker.com/build/cache/optimize/).

Không áp dụng thứ tự trên một cách máy móc cho mọi dự án. Nếu dự án thật cần metadata của chính package để xác định phụ thuộc, metadata ấy phải là đầu vào trước ranh giới cài đặt. Không được đặt một tệp thật sự cần đọc ở phía sau chỉ để mong tăng tỷ lệ cache hit.

### Hai lớp tái sử dụng cần phân biệt

| Loại | Điều được tái sử dụng | Cách đọc tình huống |
|---|---|---|
| Cache kết quả bước build | Kết quả của một bước với đầu vào phù hợp | Không cần thực hiện lại công việc của bước đó |
| Cache của package manager qua cache mount | Dữ liệu trung gian của công cụ | Bước có thể vẫn thực hiện, nhưng bớt công việc lặp lại |
| Wheelhouse của fixture | Đầu vào phân phối đã duyệt | Đây là nguồn artifact bắt buộc, không phải cache tùy có |

Pip có cơ chế cache mặc định cho một số phản hồi HTTP và wheel được tạo cục bộ; cache không bảo đảm ngăn truy cập mạng. Cấu trúc bên trong cache là chi tiết triển khai, có thể đổi theo phiên bản. Vì thế không lập luận rằng “có thư mục cache” đồng nghĩa “đã đủ tài nguyên để cài offline”. [Cơ chế cache của pip](https://pip.pypa.io/en/stable/topics/caching/).

Trong BuildKit, cache mount tồn tại tách khỏi cache kết quả instruction và có thể bị thu hồi. Một ví dụ thuộc tính để đọc trên giấy là `type=cache,target=/root/.cache/pip,id=stock-summary-cp312-amd64-pipA`. Đây chỉ là nhãn phân vùng theo quy ước dự án, không phải chứng nhận tương thích. Bản thiết kế không được phụ thuộc vào việc mount còn dữ liệu. Tùy chọn `RUN --network=none` cô lập mạng của riêng bước `RUN`, không phải lời hứa rằng mọi giai đoạn của một build đều offline. [Tham chiếu Dockerfile về mount và network](https://docs.docker.com/reference/dockerfile/).

Với bundle toàn wheel cục bộ của bài, lợi ích bổ sung của cache package manager có thể nhỏ. Không nhất thiết thêm một cache mount nếu chỉ tăng độ phức tạp mà không tiết kiệm công việc đáng kể. Lợi ích chính đang phân tích là tái sử dụng kết quả bước phụ thuộc khi chỉ mã nguồn đổi.

### Khi nào cache kết quả không còn phù hợp?

Docker xét instruction và các đầu vào liên quan khi tra cache. `COPY` xét dữ liệu tệp liên quan; chỉ đổi `mtime` không đủ để làm mất hiệu lực cache. Với một chuỗi bước phụ thuộc nhau, thay đổi đầu vào ở bước sớm ảnh hưởng các bước sau. Cache hit không phải cơ chế tự tìm bản thư viện mới trên mạng. [Quy tắc invalidation của Docker Build](https://docs.docker.com/build/cache/invalidation/).

Trong mô hình tuyến tính của bài, có thể suy luận bằng quan hệ phụ thuộc:

```text
BASE-A
  └─ bản khóa + bộ wheel
       └─ kết quả chuẩn bị phụ thuộc
            └─ bản sao mã nguồn CLI
```

Đổi `SRC-A` thành `SRC-B` chỉ tác động nhánh cuối. Đổi `LOCK-A/BUNDLE-A` thành `LOCK-B/BUNDLE-B` tác động từ ranh giới phụ thuộc. Nếu đổi nền sang `BASE-B`, cần xem lại toàn bộ đường đi phía dưới. Đây là dự đoán thiết kế, không phải kết quả build quan sát được.

Sơ đồ sau là luồng **đọc hồ sơ trên giấy**, không phải quy trình đang chạy trên builder:

```mermaid
flowchart TD
    A["Nhận khai báo, bản khóa và phiếu duyệt"] --> B{"Các phiên bản hồ sơ khớp nhau?"}
    B -->|Không| X["Ghi hồ sơ chưa đủ điều kiện"]
    B -->|Có| C["Đối chiếu danh mục wheel với môi trường đích"]
    C --> D{"Danh mục đầu vào offline đầy đủ?"}
    D -->|Không| X
    D -->|Có| E["Xác định đầu vào của bước phụ thuộc"]
    E --> F{"Có kết quả cache phù hợp trong giả định?"}
    F -->|Có| G["Dự đoán tái sử dụng kết quả phụ thuộc"]
    F -->|Không| H["Dự đoán cần chuẩn bị lại phụ thuộc"]
    G --> I["Ghi kết luận có điều kiện và phạm vi bằng chứng"]
    H --> I
```

Nhánh danh mục đầy đủ chỉ nói rằng giấy tờ của fixture đã đủ; nó không thay thế việc xác minh artifact trong một quy trình phát hành thật. Nhánh cache chỉ được xét sau khi nhận diện đúng bộ đầu vào, không dùng một trạng thái `HIT` cũ để thông qua hồ sơ đang lệch.

## 6. Đọc bằng chứng tổng hợp mà không biến nó thành khẳng định thật

### Bộ hồ sơ giả lập

Giả định cùng một builder và cùng cấu hình; không có tác vụ song song thay đổi đầu vào. Ở mỗi dòng dưới đây, mọi nhãn không được nêu là đổi đều giữ nguyên. `HIT` và `MISS` là trạng thái **đề bài gán** cho việc suy luận, không phải log Docker nguyên văn.

| Hồ sơ | Mã nguồn | Khóa / bundle | Cache bước phụ thuộc | Trạng thái bước phụ thuộc được gán |
|---|---|---|---|---|
| A | `SRC-A` | `LOCK-A / BUNDLE-A` | Chưa có kết quả cũ | `MISS` |
| B | `SRC-B` | `LOCK-A / BUNDLE-A` | Có kết quả phù hợp từ A | `HIT` |
| C | `SRC-B` | `LOCK-B / BUNDLE-B` | Chỉ có kết quả theo bộ A | `MISS` |
| D | `SRC-B` | `LOCK-B / BUNDLE-B` | Có kết quả phù hợp từ C | `HIT` |

Giải thích tình huống:

- **A:** không có kết quả trước đó, nên không có cơ sở tái sử dụng kết quả bước phụ thuộc.
- **B:** thay đổi chỉ nằm ở phần hiển thị nguồn phía sau ranh giới cài. Tái sử dụng kết quả phụ thuộc là phù hợp với thiết kế.
- **C:** nhóm đã duyệt nâng gói hư cấu `demo-table` lên `0.4.1`, cùng kết quả khóa và bundle mới. Không tái sử dụng nguyên kết quả phụ thuộc của bộ A.
- **D:** dùng lại đúng bộ B và nguồn B, nên đề cho kết quả bước phụ thuộc đã có sẵn.

Trong hồ sơ C, không suy rằng mọi phần của mọi công cụ đều phải trống cache. Một bước không tái sử dụng kết quả cũ vẫn có thể đọc đầu vào wheel cục bộ hoặc dùng dữ liệu trung gian phù hợp. Ngược lại, B có trạng thái `HIT` không có nghĩa pip vừa chạy lại rồi kiểm tra toàn bộ artifact một lần nữa.

### Thời gian tổng hợp để so sánh thiết kế

Cho quy ước đo giả định sau, không bao gồm khởi động builder, nạp nền hay xuất image:

| Công việc được thực hiện | Chi phí gán trong đề |
|---|---:|
| Chuẩn bị phụ thuộc khi `MISS` | 12 giây |
| Tra và nhận kết quả phụ thuộc khi `HIT` | 1 giây |
| Đưa bản nguồn vào kết quả cuối | 2 giây |

Với giả định đó:

- Hồ sơ A có chi phí `12 + 2 = 14` giây.
- Hồ sơ B có chi phí `1 + 2 = 3` giây.
- B ít hơn A `11` giây, tương đương khoảng `78,6%` trên phần công việc được mô hình hóa.

Đây là phép tính trên dữ liệu tổng hợp, **không phải benchmark** của pip, Docker hay một máy thật. Không quảng bá con số này thành mức tăng tốc bảo đảm cho dự án khác. Khi đánh giá thực tế, nhóm cần tách chi phí dữ liệu đầu vào, chuẩn bị phụ thuộc, mã nguồn và đầu ra, rồi so sánh các lần đo cùng điều kiện.

## 7. Sản phẩm mẫu: phiếu đánh giá đầu-cuối cho thay đổi CLI

**Bối cảnh và đầu vào:** người duyệt nhận tình huống B ở mục 6. Bản nguồn `SRC-B` chỉ đổi dấu phân cách hiển thị từ `:` sang `|`; khai báo `DECL-A`, khóa `LOCK-A`, bundle `BUNDLE-A`, nền `BASE-A` và công cụ `PIP-A` không đổi. Theo đề, builder còn kết quả bước phụ thuộc phù hợp từ A; dữ liệu CSV vẫn gồm ba dòng `A01,2`, `B02,4`, `A01,3`. Người duyệt chỉ có tài liệu tổng hợp, không có artifact để xác minh byte hay môi trường đang chạy.

**Luồng xử lý trên giấy:** đối chiếu các nhãn với phiếu duyệt, kiểm tra danh mục bundle có cả gói trực tiếp lẫn gián tiếp, xác định bước phụ thuộc không đọc nguồn, rồi dùng giả định cache được cung cấp để ghi kết luận. Sau đó tính tổng CSV bằng tay và ghi chi phí mô hình. Không tạo wheel, không chạy pip, Docker hay CLI để hoàn tất phiếu.

**Sản phẩm đầu ra hoàn chỉnh:** nội dung tệp đánh giá minh họa `review-b.txt` dưới đây là kết quả cần bàn giao của bài phân tích, không phải log phát hành thật:

```text
PHIEU DANH GIA TINH: REVIEW-B
Pham vi: CLI stock-summary, tinh huong B
Nen phu thuoc da duyet trong de: RELEASE-A
Nguon xem xet: SRC-B
Khai bao / khoa / bundle: DECL-A / LOCK-A / BUNDLE-A
Moi truong gia dinh: BASE-A / CPython-3.12 / linux-amd64 / PIP-A
Danh muc bundle trong de:
  demo-table==0.4.0: co ten wheel tuong ung
  demo-width==0.2.0: co ten wheel tuong ung
Tinh nhat quan ho so: khong co thay doi phu thuoc theo du kien
Ranh gioi: nguon duoc sao chep sau buoc phu thuoc
Cache buoc phu thuoc: HIT theo gia dinh duoc giao
Phan du kien can cap nhat: ban sao nguon SRC-B
Chi phi mo hinh: 1 + 2 = 3 giay
Ket qua nghiep vu mong doi, chua chay:
  A01 | 5
  B02 | 4
  TOTAL | 9
Bang chung da dung: phieu gia lap, danh muc ten wheel, so do thu tu
Bang chung khong co: byte wheel, hash thuc, log cai dat, ket qua CLI
Ket luan: thiet ke nhat quan trong mo hinh; chua chung nhan phat hanh that
```

Ba điều kiện nghiệm thu của phiếu:

| Cho trước | Khi xem xét | Kết luận phải ghi |
|---|---|---|
| Chỉ nguồn đổi sau ranh giới phụ thuộc; có kết quả A phù hợp | Dự đoán bước phụ thuộc của B | `HIT` có điều kiện, không khẳng định pip vừa chạy |
| Ba dòng CSV đã cho và dấu phân cách mới | Tính kết quả nghiệp vụ | `A01 \| 5`, `B02 \| 4`, `TOTAL \| 9`, ghi rõ chưa thực thi |
| Chỉ có tên wheel và sơ đồ hash | Đánh giá mức độ bằng chứng | Chưa xác minh artifact hay chứng nhận một lần phát hành thật |

**Phân tích thiết kế:**

1. **Tách nguồn khỏi đầu vào phụ thuộc:** thay đổi cách in không đổi bộ gói cần dùng, nên đặt nguồn sau ranh giới giúp giữ lại kết quả công việc độc lập với nó.
2. **Ghi cả gói gián tiếp:** danh mục có `demo-width` để không nhầm một khai báo trực tiếp với bộ đầu vào offline đầy đủ. Tên wheel ở đây chỉ là dữ liệu của đề, chưa chứng minh tệp tồn tại.
3. **Tách kết luận logic khỏi kết quả thực thi:** phiếu ghi rõ dự đoán và phần bằng chứng còn thiếu, vì một nhãn `HIT` tổng hợp không chứng minh hash đã được kiểm tra hay chương trình đã in đúng.
4. **Ghi phạm vi chi phí:** phép tính 3 giây chỉ dùng ba khoản chi phí ở mục 6; không cộng thêm chi phí không có dữ kiện và không biến nó thành cam kết hiệu năng.

**Nhánh ngoại lệ:** nếu danh mục B được giao thiếu wheel của `demo-width==0.2.0`, phiếu phải đổi kết luận thành “chưa đủ đầu vào offline theo hồ sơ”. Một `HIT` cũ không chứng minh có thể chuẩn bị lại môi trường khi mất cache. Người duyệt ghi thiếu thành phần nào và yêu cầu hoàn thiện bộ đầu vào qua luồng duyệt của nhóm; không coi bản thiết kế đã sẵn sàng chỉ vì lần trước từng có kết quả phù hợp.

## Bài thực hành

Không tạo hay thay đổi artifact, không cài gói và không chạy CLI. Dùng hồ sơ và giả mã đã cho để trả lời.

### Đề bài

**Tình huống 1: sửa câu chữ của CLI.** Nhóm giữ nguyên `LOCK-A`, `BUNDLE-A`, `BASE-A`, `PIP-A`, nhưng đổi một thông báo trong `src/stock_summary.py`. Kết quả bước phụ thuộc từ A vẫn còn. Hãy dự đoán phần nào cần làm lại và nêu điều kiện của dự đoán.

**Tình huống 2: thay đổi phụ thuộc có duyệt.** Phiếu mới chuyển sang `LOCK-B`, `BUNDLE-B`, trong đó `demo-table==0.4.1`; gói gián tiếp vẫn là `demo-width==0.2.0`. Có được coi toàn bộ bước phụ thuộc giống bộ A chỉ vì một gói gián tiếp không đổi không?

**Tình huống 3: builder mới.** Nhóm chuyển nguyên bộ hồ sơ A sang một builder mới, không có cache kết quả hay cache package manager, nhưng có đủ đầu vào cục bộ theo giả định của đề. Hãy phân biệt ảnh hưởng tới tính đầy đủ đầu vào và ảnh hưởng tới thời gian.

**Tình huống 4: mất đồng bộ khai báo.** Phiếu nguồn mới ghi `demo-table>=0.5,<0.6` trong `.in`, nhưng bản khóa và bundle vẫn là A. Một bản ghi cũ nói rằng bước phụ thuộc từng có cache hit. Hồ sơ phát hành hiện tại đã đủ chưa?

**Tình huống 5: thu hẹp context.** Trong thiết kế hiện tại chỉ `src/`, `requirements.lock` và `wheelhouse/` là đầu vào của các bước đang phân tích. Nhóm sửa một tệp ghi chú nằm ngoài các đường dẫn đó. Hãy nêu vì sao không thể chỉ nhìn câu “một tệp trong repository đổi” để kết luận cache bước phụ thuộc chắc chắn mất hiệu lực.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành phân tích tĩnh</summary>

1. Phần nguồn cần cập nhật, phần phụ thuộc có thể dùng kết quả đã có. Điều kiện: bước phụ thuộc không đọc tệp nguồn vừa đổi, và các đầu vào, nền cùng cấu hình liên quan thực sự không đổi.
2. Không. Bộ khóa và bộ wheel đầu vào đã đổi; phải đánh giá bước phụ thuộc theo bộ B. Gói gián tiếp giữ nguyên có thể làm giảm lượng công việc, nhưng không làm cho toàn bộ trạng thái cài đặt của A tự trở thành trạng thái của B.
3. Không có cache là thiếu tối ưu, không phải thiếu wheel trong giả định này. Dự đoán công việc chuẩn bị phải thực hiện lại. Không thể lấy thời gian của builder cũ làm thời gian chắc chắn cho builder mới.
4. Chưa. Ý định khai báo và bộ đầu vào tiêu thụ không khớp. Cache hit của một lần trước không giải quyết sự lệch này; nhóm phải hoàn tất bước khóa và duyệt tương ứng trước khi thông qua hồ sơ.
5. Phải xác định bước nào đọc tệp nào. Trong sơ đồ cụ thể, ghi chú không nằm trong tập đầu vào đã nêu. Nếu thay bằng thiết kế sao chép cả repository trước bước phụ thuộc, phạm vi ảnh hưởng sẽ khác. Đây là lý do cần đọc thứ tự và phạm vi sao chép, không chỉ đọc danh sách commit.

Các lời giải là suy luận từ mô hình đã định nghĩa. Chúng không báo cáo trạng thái của một builder, repository hay artifact thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi tên một requirements file thành `requirements.lock` chưa đủ để khẳng định đã khóa đầy đủ?
2. Ghim phiên bản và kiểm tra hash trả lời hai câu hỏi khác nhau nào về một phụ thuộc?
3. Cache kết quả bước build khác cache package manager ở điểm nào khi nói “bước cài có chạy lại không”?
4. Vì sao `--no-index` không đủ để kết luận mọi tham chiếu trong requirements đều là tài nguyên cục bộ?
5. Theo quy tắc đã nêu, nếu chỉ `mtime` của một tệp được `COPY` thay đổi thì có đủ cơ sở kết luận cache mất hiệu lực không?
6. Nếu cache mount bị thu hồi, vì sao một thiết kế offline đúng không được mất khả năng chuẩn bị phụ thuộc chỉ vì việc đó?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tên tệp không xác định mức độ khóa. Phải đọc nội dung có ghim đủ cây phụ thuộc không, môi trường đích là gì và công cụ tiêu thụ định dạng nào; một danh sách khoảng phiên bản vẫn chưa phải bộ lựa chọn cố định.
2. Ghim phiên bản chỉ rõ phiên bản được chọn, còn hash đối chiếu byte artifact với dữ liệu đã duyệt. Cùng tên và phiên bản có thể có nhiều tệp phân phối, nên hai kiểm tra không thay thế nhau và cũng không tự chứng nhận chất lượng nghiệp vụ.
3. Cache kết quả bước build có thể cho phép tái sử dụng cả kết quả mà không thực hiện lại bước đó. Cache package manager là dữ liệu trung gian; bước vẫn có thể phải thực hiện, nên có cache này không đồng nghĩa có cache kết quả bước build.
4. Tùy chọn đó ngăn tra chỉ mục gói, nhưng không tự đổi URL trực tiếp thành tệp cục bộ. Cần đọc cả requirements và nguồn tìm tệp để biết chính sách offline có nhất quán không.
5. Không. Chỉ đổi `mtime` không đủ theo quy tắc cache `COPY` đã trình bày; cần xét dữ liệu tệp và những đầu vào liên quan khác, thay vì dùng thời gian sửa tệp làm bằng chứng duy nhất.
6. Cache mount là phần tối ưu có thể mất, còn wheelhouse đã duyệt là đầu vào bắt buộc của thiết kế này. Khi đủ wheel tương thích và các đầu vào khác, mất cache chỉ làm tăng công việc dự kiến, không được trở thành một phụ thuộc ngầm của tính đầy đủ offline.

</details>

## Lỗi thường gặp và cách sửa

Những kết luận dễ nhầm dưới đây cần được sửa bằng việc đọc đúng đầu vào và phạm vi bằng chứng, không bằng một lần chạy thử ngoài phạm vi bài.

| Cách nói thiếu căn cứ / biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách phát biểu chính xác hơn cho tình huống này | Cách sửa cụ thể trên hồ sơ |
|---|---|---|---|
| “Có `.lock` là đã khóa đầy đủ.” | Nhầm tên tệp với nội dung; có thể bỏ sót gói gián tiếp hoặc vẫn để khoảng phiên bản. | Cần xem nội dung, cây phụ thuộc, môi trường đích và cách công cụ tiêu thụ tệp. | Đối chiếu `demo-table` và `demo-width` với cây phụ thuộc, kiểm tra phiên bản cụ thể và ghi sơ đồ hash chưa phải bản khóa dùng được. |
| “Đúng phiên bản nghĩa là đúng wheel.” | Bỏ qua artifact và nền tảng; tệp cùng phiên bản chưa chắc dùng được ở môi trường đích. | Cần đúng artifact đã duyệt và điều kiện tương thích đích. | Đối chiếu danh mục bundle với interpreter, ABI, kiến trúc của hồ sơ; không kết luận đã xác minh byte từ tên wheel minh họa. |
| “Cache có dữ liệu là đủ offline.” | Đồng nhất dữ liệu trung gian tùy có với nguồn phân phối bắt buộc, dẫn đến thiết kế không chuẩn bị lại được khi mất cache. | Bộ artifact cục bộ phải đầy đủ theo hồ sơ, độc lập với cache tùy có. | Rà danh mục cả hai wheel của `BUNDLE-A`; đánh dấu chưa đủ đầu vào nếu thiếu một thành phần thay vì dựa vào cache cũ. |
| “Cache hit chứng minh hash vừa được kiểm tra.” | Tái sử dụng kết quả bị hiểu nhầm thành thực thi lại, khiến báo cáo nêu quá mức bằng chứng. | Cache hit của bước chỉ mô tả việc tái sử dụng kết quả, không chứng minh một lần cài mới. | Ghi `HIT theo giả định` và tách mục bằng chứng hash chưa có; không ghi “pip vừa kiểm tra thành công”. |
| “Sửa nguồn luôn làm lại phụ thuộc.” | Không xác định ranh giới đọc tệp nên dự đoán sai phần công việc bị ảnh hưởng. | Điều đó phụ thuộc thứ tự và tập đầu vào của bước phụ thuộc. | Đánh dấu `COPY src/` sau bước phụ thuộc trong giả mã, rồi nêu điều kiện bước trước không đọc nguồn. |
| “Cứ bỏ cache là sẽ chọn được bản mới đúng ý.” | Nhầm cache với cơ chế chọn phiên bản; bản khóa cũ vẫn thể hiện lựa chọn cũ. | Cần thay đổi bộ phụ thuộc qua luồng khóa và duyệt; cache không quyết định ý định phiên bản. | Với đề chuyển sang `demo-table==0.4.1`, yêu cầu hồ sơ `LOCK-B/BUNDLE-B` được duyệt và đồng bộ, không đổi chính sách để né bản khóa. |
| “Bảng thời gian này là số đo thật.” | Bỏ mất nhãn dữ liệu tổng hợp, tạo kỳ vọng tăng tốc không có chứng cứ. | Đây là số tổng hợp để luyện tính toán, không phải bằng chứng hiệu năng thực tế. | Giữ chú thích giả định, trình bày `14` và `3` giây trong đúng phạm vi mô hình; không gọi chúng là benchmark. |

Khi rà một thiết kế chuẩn bị ứng dụng Python, hãy hỏi theo thứ tự: **bộ phụ thuộc nào được duyệt, artifact nào có sẵn, bước nào đọc đầu vào nào, và cache đang bỏ qua loại công việc nào?** Đối với `stock-summary`, câu trả lời tốt không phải “cache càng nhiều càng tốt”, mà là “kết quả đúng không phụ thuộc cache; cache chỉ rút ngắn việc lặp lại không cần thiết”.

## Checklist trước khi xuất bản

Checklist này nghiệm thu **bài phân tích tĩnh**, không xác nhận đã cài đặt hay phát hành image:

- [ ] Phiếu nêu đủ mã nguồn, khai báo, bản khóa, bundle, interpreter, nền và kiến trúc đang xét.
- [ ] Khai báo trực tiếp và kết quả khóa được đối chiếu cùng lần duyệt; chênh lệch được ghi là hồ sơ chưa đủ.
- [ ] Danh mục bundle bao gồm cả phụ thuộc trực tiếp và gián tiếp trong mô hình.
- [ ] Sơ đồ hash và tên wheel hư cấu được đánh dấu minh họa, không trình bày như artifact đã xác minh.
- [ ] Phân tích chính sách offline phân biệt `--no-index`, đường dẫn cục bộ, wheel và yêu cầu hash.
- [ ] Ranh giới bước phụ thuộc chỉ rõ tệp nào được đọc trước khi đưa mã nguồn vào.
- [ ] Kết luận `HIT` hoặc `MISS` gắn với đúng đầu vào và giả định cache được giao.
- [ ] Phiếu phân biệt cache kết quả bước build, cache package manager và wheelhouse bắt buộc.
- [ ] Nhánh thiếu wheel hoặc không đồng bộ bản khóa được kết luận chưa đủ đầu vào, không dùng cache cũ để che lấp.
- [ ] Kết quả CSV và thời gian đều ghi là giá trị mong đợi hoặc tổng hợp, kèm phép tính và phạm vi.
- [ ] Báo cáo không khẳng định đã chạy CLI, cài gói, build, kéo image hay kiểm tra hash thực tế.

## Tài liệu tham khảo

- [pip: Requirements File Format](https://pip.pypa.io/en/stable/reference/requirements-file-format/): tra cú pháp requirements và phân biệt nội dung tệp với cách đặt tên `.lock`.
- [pip: Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/): tra cách ghim phụ thuộc và vai trò bộ phân phối cục bộ trong cài đặt có thể lặp lại.
- [pip: Secure Installs](https://pip.pypa.io/en/stable/topics/secure-installs/): tra hash-checking mode và yêu cầu hash cho các phụ thuộc được tiêu thụ.
- [PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): tra ý nghĩa tag Python, ABI và nền tảng khi đánh giá wheel cho môi trường đích.
- [Docker: Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): tra cách đặt thứ tự bước, giới hạn context và phân biệt lợi ích của cache mount.
- [Docker: Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): tra điều kiện tra cache của instruction và vai trò dữ liệu tệp trong `COPY`.
