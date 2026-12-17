# Cập nhật, kiểm tra tính tương thích và đánh giá rủi ro của phụ thuộc

> **Trọng tâm bài học:** Biến đề xuất cập nhật phụ thuộc thành một quyết định phát hành có bằng chứng về tương thích, bảo mật và khả năng phục hồi. **Nguyên tắc cốt lõi:** Chỉ thay tập gói trong phạm vi giải thích được; cài đặt thành công không thay thế kiểm thử hành vi trên môi trường cam kết hỗ trợ.

## Mục tiêu học tập

- Phân biệt khai báo phụ thuộc, bản giải đã chốt, môi trường thực tế và artifact phát hành.
- Lập ma trận tương thích bao phủ Python, nền tảng, thành phần chạy và dữ liệu liên quan.
- Thực hiện cập nhật có chọn lọc, đọc diff cả phụ thuộc trực tiếp lẫn bắc cầu và kiểm chứng cài sạch.
- Thiết kế test cho đường thành công, timeout và lỗi HTTP mà không nhầm mock với kiểm thử mạng thật.
- Đánh giá riêng rủi ro nâng cấp, rủi ro trì hoãn và điều kiện dừng hoặc phục hồi khi triển khai.

Một ứng dụng Python không chỉ phụ thuộc vào mã do nhóm phát triển viết. Thư viện HTTP, framework web, trình điều khiển cơ sở dữ liệu, thư viện xác thực, công cụ kiểm thử và các gói phụ thuộc bắc cầu đều tham gia vào hành vi cuối cùng của ứng dụng. Cập nhật một gói vì thế là thay đổi một phần hệ thống, không đơn thuần là sửa số phiên bản.

Mục tiêu của bài này là xây dựng quy trình trả lời được ba câu hỏi trước mỗi lần phát hành:

1. **Vì sao cần cập nhật lúc này?** Có bản vá bảo mật, lỗi đang gặp, yêu cầu hỗ trợ Python mới hay lợi ích vận hành cụ thể nào?
2. **Bằng chứng nào cho thấy tập phụ thuộc mới phù hợp?** Không chỉ cài được, mà còn chạy đúng trên các môi trường được hỗ trợ.
3. **Nếu thay đổi gây lỗi, làm thế nào giới hạn ảnh hưởng và phục hồi?** Cần biết có thể quay lại mã, môi trường và dữ liệu nào.

Các phiên bản, ngưỡng và tình huống minh họa trong bài dùng để học cách ra quyết định, không phải danh sách phiên bản mới nhất hoặc khuyến nghị an toàn tại thời điểm đọc.

## 1. Hiểu đúng đối tượng đang được cập nhật

### Phụ thuộc trực tiếp và phụ thuộc bắc cầu

Giả sử dịch vụ lập hóa đơn khai báo một framework web và một thư viện gọi API. Những gói này lại cần các thư viện khác:

```text
Ứng dụng lập hóa đơn
├── framework web                 ← phụ thuộc trực tiếp
│   ├── lớp giao tiếp ASGI        ← phụ thuộc bắc cầu
│   └── thư viện kiểm tra dữ liệu ← phụ thuộc bắc cầu
└── thư viện HTTP                 ← phụ thuộc trực tiếp
    ├── transport HTTP            ← phụ thuộc bắc cầu
    └── thư viện xử lý chứng chỉ  ← phụ thuộc bắc cầu
```

Một bản cập nhật được mô tả là “chỉ nâng thư viện HTTP” vẫn có thể đổi nhiều gói trong đồ thị. Ngược lại, bản vá cần thiết có thể nằm ở phụ thuộc bắc cầu mà ứng dụng không khai báo trực tiếp.

Tên **distribution** dùng khi cài gói cũng không luôn trùng tên module được `import`. Khi xem cảnh báo hoặc báo cáo kiểm kê, phải đối chiếu đúng tên distribution, nguồn cung cấp và phiên bản đã cài, không chỉ tìm tên xuất hiện trong câu lệnh `import`.

### Bốn lớp thông tin cần phân biệt

| Lớp | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Khai báo phụ thuộc | Ứng dụng cho phép những phiên bản nào? | `project.dependencies` trong `pyproject.toml`, một file requirements đầu vào |
| Bản giải phụ thuộc đã chốt | Lần xây dựng này chọn chính xác những gói nào? | Lockfile hoặc file requirements được sinh với phiên bản và hash |
| Môi trường thực tế | Tiến trình đang dùng gì? | Interpreter, gói đã cài, hệ điều hành, kiến trúc, thư viện hệ thống |
| Artifact phát hành | Thứ gì thật sự được đưa vào vận hành? | Wheel của ứng dụng, container image theo digest, bộ cài CLI |

Sửa lớp khai báo không tự làm artifact đang chạy thay đổi. Có lockfile cũng không chứng minh máy production đã được cài từ lockfile đó. Quy trình cập nhật cần nối được cả bốn lớp.

`pip freeze` hữu ích để chụp nhanh môi trường đang cài, nhưng không tự biến môi trường đó thành một lockfile dùng được trên mọi hệ điều hành hoặc phiên bản Python. Nó có thể ghi cả những gói cài thử không thuộc ứng dụng và không giải thích đâu là phụ thuộc trực tiếp.

## 2. Xác định mục đích và đơn vị cập nhật

Không bắt đầu bằng “nâng tất cả lên mới nhất”. Hãy xác định một thay đổi đủ nhỏ để có thể giải thích, kiểm thử và quay lui.

### Những lý do cập nhật thường gặp

- Vá lỗ hổng có liên quan đến cách ứng dụng sử dụng thư viện.
- Sửa lỗi đã tái hiện được, chẳng hạn timeout, phân tích dữ liệu hoặc quản lý kết nối.
- Hỗ trợ phiên bản Python, hệ điều hành hoặc nền tảng triển khai mới.
- Thoát khỏi nhánh đã ngừng bảo trì hoặc không còn nằm trong chính sách hỗ trợ của dự án.
- Nhận tính năng mà ứng dụng thực sự cần.
- Giảm nợ phụ thuộc bằng những lần cập nhật nhỏ, đều đặn.

Một đề xuất tốt nêu được: **gói nào, từ đâu đến đâu, vì sao, phạm vi bị ảnh hưởng, bằng chứng cần có và cách phục hồi**.

### Chọn phạm vi phù hợp

| Tình huống | Đơn vị cập nhật hợp lý |
|---|---|
| Một thư viện độc lập có bản vá lỗi nhỏ | Gói đó và phần bắc cầu bắt buộc phải đổi |
| Framework và thư viện hỗ trợ có ràng buộc chặt | Một cụm tương thích, cập nhật trong cùng thay đổi |
| Nhiều gói lỗi thời không liên quan | Tách thành các thay đổi nhỏ theo chức năng |
| Chuyển phiên bản Python lớn | Một dự án di chuyển có ma trận môi trường rõ ràng |
| Lỗi bảo mật cần xử lý gấp | Tập thay đổi nhỏ nhất khắc phục được rủi ro, không gom thêm nâng cấp tùy ý |

Với ứng dụng web, các cụm cần chú ý gồm framework, thư viện kiểm tra dữ liệu, lớp ASGI/WSGI, máy chủ ứng dụng và công cụ kiểm thử HTTP. Với cơ sở dữ liệu, cần xem ORM, trình điều khiển và công cụ migration. Với tác vụ nền, cần xem thư viện hàng đợi, broker, cơ chế tuần tự hóa và định dạng thông điệp.

“Xem cùng cụm” không có nghĩa là luôn nâng mọi thành phần trong cụm. Nó có nghĩa là kiểm tra ràng buộc và hành vi của chúng cùng nhau.

## 3. Đọc số phiên bản nhưng không suy đoán quá mức

Một quy ước quen thuộc là phiên bản dạng `MAJOR.MINOR.PATCH`, trong đó thay đổi major có thể phá vỡ tương thích, minor thường bổ sung tính năng, patch thường sửa lỗi. Tuy nhiên, không phải mọi dự án Python đều áp dụng Semantic Versioning hoặc áp dụng giống nhau.

Những điều không nên mặc định:

- Bản patch chắc chắn không đổi hành vi.
- Bản minor luôn tương thích ngược.
- Bản có số lớn nhất luôn là lựa chọn tốt nhất cho production.
- Bản phát hành trước, như bản alpha hoặc release candidate, có cùng mức ổn định với bản phát hành chính thức.
- Một phiên bản còn tải được thì vẫn được bảo trì.

Python sử dụng quy tắc phiên bản và chỉ định phiên bản theo hệ sinh thái đóng gói của mình. Đừng so sánh phiên bản như chuỗi văn bản thông thường hoặc tự viết quy tắc sắp xếp bằng cách tách dấu chấm.

### Diễn giải ràng buộc một cách có chủ đích

```text
httpx==0.27.2          Chọn đúng phiên bản này.
httpx>=0.27,<0.29      Cho phép từ 0.27, nhưng không đến 0.29.
httpx~=0.27.2         Cho phép nhánh tương thích từ 0.27.2 đến trước 0.28.
```

Các ví dụ trên chỉ minh họa cú pháp. Một khoảng cho phép không chứng minh tất cả phiên bản trong khoảng đều đã được nhóm kiểm thử.

Đặc biệt, `~=1.4` và `~=1.4.0` không có cùng cận trên: biểu thức thứ nhất cho phép nhánh `1.*` từ `1.4`, còn biểu thức thứ hai giới hạn trong nhánh `1.4.*`. Nếu chính sách của ứng dụng cần một cận trên rõ ràng, viết và rà soát cận đó một cách tường minh.

Khi nâng cấp bị chặn bởi một ràng buộc hiện có, trước tiên phải hiểu lý do ràng buộc được đặt ra. Không xóa cận trên chỉ để resolver ngừng báo lỗi. Cũng không giữ một phiên bản mãi mãi mà không có người chịu trách nhiệm và điều kiện gỡ bỏ giới hạn.

## 4. Thu thập bằng chứng trước khi sửa file

Với mỗi gói dự định đổi, hãy đọc thông tin từ nguồn phát hành chính thức của dự án:

- Changelog hoặc release notes giữa phiên bản cũ và phiên bản đích.
- Hướng dẫn migration, mục breaking changes và deprecation.
- Các phiên bản Python được hỗ trợ, yêu cầu hệ thống và khả năng cung cấp wheel.
- Ràng buộc với những gói liên quan.
- Thông báo bảo mật chính thức, phạm vi phiên bản bị ảnh hưởng và bản sửa.
- Thay đổi về quyền sở hữu, nguồn phát hành, giấy phép hoặc cách xây dựng nếu có.

Đọc **toàn bộ khoảng chuyển tiếp**, không chỉ ghi chú của phiên bản đích. Khi đi từ một nhánh cũ qua nhiều nhánh, một API có thể đã được cảnh báo bỏ ở bước giữa và bị xóa ở bước cuối.

Một ghi chép ngắn có thể như sau:

```text
Lý do: sửa lỗi xử lý timeout đang ảnh hưởng tác vụ đồng bộ.
Phạm vi: thư viện HTTP và transport bắc cầu do resolver lựa chọn.
Điểm cần xem: mặc định timeout, redirect, proxy, xác thực TLS.
Điểm chạm trong ứng dụng: billing_client và worker đồng bộ hóa đơn.
Bằng chứng phải có: test contract, test timeout, chạy thử worker, canary.
Quay lui: dùng lại image đã phát hành trước đó; không sửa schema dữ liệu.
```

Không chỉ đọc tóm tắt do bot tạo. Bot có thể gợi ý điểm cần xem, nhưng quyết định phải dựa trên bằng chứng có thể kiểm tra lại.

## 5. Lập ma trận tương thích

“Tương thích” có nhiều lớp. Resolver chủ yếu kiểm tra các ràng buộc đã được nhà phát hành khai báo; nó không biết mọi quy tắc nghiệp vụ và điều kiện vận hành của ứng dụng.

### Những chiều cần kiểm tra

| Chiều tương thích | Câu hỏi thực tế |
|---|---|
| Interpreter | Gói có hỗ trợ phiên bản Python mà ứng dụng cam kết không? |
| Nền tảng | Có wheel phù hợp cho hệ điều hành, kiến trúc và môi trường chạy không? |
| Phụ thuộc liên quan | Framework, plugin, driver và thư viện hỗ trợ có giải được cùng nhau không? |
| API Python | Có thay tên hàm, tham số, kiểu trả về hoặc ngoại lệ không? |
| Hành vi | Timeout, encoding, validation, làm tròn, timezone hoặc thứ tự xử lý có đổi không? |
| Giao thức bên ngoài | Có tương thích với máy chủ API, cơ sở dữ liệu, broker đang dùng không? |
| Dữ liệu bền vững | Dữ liệu lưu, cache, migration và thông điệp cũ có đọc được không? |
| Triển khai | Có thay yêu cầu cấu hình, biến môi trường, quyền truy cập hoặc tài nguyên không? |
| Phân phối | Bộ cài CLI hoặc wheel có cài và chạy được trên môi trường của người dùng không? |

### Ví dụ ma trận cho một ứng dụng

Giả sử ứng dụng cam kết hỗ trợ Python 3.11 và 3.12, chạy web service và worker trên Linux, đồng thời phân phối một CLI cho nội bộ. Đây là phạm vi giả định của ví dụ, không phải chính sách chung cho mọi ứng dụng Python.

| Nhánh kiểm tra | Môi trường | Bằng chứng tối thiểu |
|---|---|---|
| Web service | Python 3.11, Linux, kiến trúc production | Khởi động máy chủ thật, gọi endpoint, kiểm tra truy cập DB |
| Web service | Python 3.12, Linux | Bộ test ứng dụng và test tích hợp quan trọng |
| Worker | Python 3.11, broker thử nghiệm | Nhận task, retry, timeout, kết nối lại |
| CLI | Từng nền tảng được công bố hỗ trợ | Cài artifact sạch, chạy `--help` và một tác vụ thực tế |
| Các tính năng tùy chọn | Từng extra được phát hành | Cài extra riêng, import và test tính năng tương ứng |

Không cần thử mọi tổ hợp tưởng tượng. Cần bao phủ những tổ hợp ứng dụng thực sự cam kết và ưu tiên môi trường có rủi ro cao. Nếu cố ý giảm phạm vi hỗ trợ, phải coi đó là thay đổi sản phẩm cần được công bố, không phải kết quả phụ tình cờ của nâng cấp.

### Extras và environment markers

Phụ thuộc có thể chỉ áp dụng trên một phiên bản Python hoặc nền tảng nhất định; một extra có thể thêm các gói chỉ dùng khi bật tính năng. Vì vậy, một lần cài thành công ở máy phát triển chưa đủ chứng minh nhánh worker, extra cơ sở dữ liệu hoặc nền tảng phân phối khác vẫn hoạt động.

Lockfile có thể có phạm vi môi trường khác nhau tùy công cụ và cấu hình. Đọc theo cơ chế của công cụ đang dùng; không tự xem file được sinh trên một máy là bảo đảm cho mọi môi trường.

## 6. Chuẩn bị đường cơ sở và vùng thay đổi cô lập

Trước khi sửa phụ thuộc:

1. Chọn commit xuất phát đã biết trạng thái.
2. Chạy bộ test hiện tại trong môi trường sạch để biết lỗi nào đã có sẵn.
3. Ghi nhận phiên bản Python, nền tảng, cấu hình và tập phụ thuộc đang dùng.
4. Lưu tham chiếu artifact đang vận hành tốt để có đường quay lui.
5. Tạo nhánh thay đổi riêng, không sửa trực tiếp môi trường production.
6. Xác nhận các test tích hợp dùng dữ liệu và tài khoản thử nghiệm, không tạo giao dịch thật.

Các lệnh kiểm kê cơ bản, chạy trong đúng môi trường của ứng dụng:

```bash
python --version
python -m pip list --format=json
python -m pip list --outdated
python -m pip check
```

`pip list --outdated` là tín hiệu có phiên bản mới hơn theo cách công cụ và nguồn chỉ mục đang cấu hình nhìn thấy, không phải danh sách bắt buộc phải nâng ngay. Đừng chuyển nguyên kết quả đó thành một lần nâng toàn bộ.

`pip check` kiểm tra sự phù hợp của các yêu cầu phụ thuộc được khai báo trong những distribution đã cài. Lệnh thành công không chứng minh ứng dụng tương thích về API, hành vi, dữ liệu, bảo mật hoặc hiệu năng.

Môi trường sạch quan trọng vì một môi trường đã dùng lâu có thể còn gói không được khai báo. Những gói ấy vô tình làm test qua trên máy phát triển nhưng thiếu trong bản phát hành mới.

## 7. Thực hiện cập nhật có kiểm soát

Dự án nên dùng công cụ quản lý phụ thuộc đã chọn, thay vì để nhiều công cụ cùng ghi các nguồn sự thật mâu thuẫn. Nếu dự án dùng một trình quản lý có lockfile riêng, dùng thao tác cập nhật có chọn lọc và chế độ cài khóa của chính công cụ đó.

Phần dưới minh họa một dự án dùng **pip và pip-tools**, với cấu trúc quy ước:

```text
requirements-prod.in    Phụ thuộc trực tiếp và khoảng phiên bản cho runtime.
requirements-prod.txt   Kết quả giải đã chốt, có hash, được commit.
requirements-dev.txt    Tập công cụ phát triển và kiểm thử được quản lý riêng.
```

Đây là quy ước của ví dụ, không phải định dạng bắt buộc. Các lệnh giả định công cụ `pip-compile` đã được cài trong một môi trường công cụ riêng do dự án kiểm soát.

### Bước 1: điều chỉnh ý định, nếu cần

Ví dụ file đầu vào đã cho phép phạm vi đích:

```text
# requirements-prod.in
httpx>=0.27,<0.29
```

Nếu phạm vi hiện tại chưa cho phép bản đích, sửa ràng buộc cùng với lý do và kiểm thử tương ứng. Nếu phạm vi đã cho phép, không cần thay file đầu vào chỉ để tạo một thay đổi nhìn thấy được; cập nhật bản giải vẫn là thay đổi thực sự.

### Bước 2: giải lại có chọn lọc

```bash
pip-compile \
  --upgrade-package httpx \
  --generate-hashes \
  --output-file requirements-prod.txt \
  requirements-prod.in
```

Thao tác nhắm vào `httpx`, nhưng các gói liên quan vẫn có thể đổi nếu cần để có tập nghiệm hợp lệ. Đọc diff của toàn bộ file kết quả:

- Gói nào đổi phiên bản?
- Gói nào được thêm hoặc bị loại bỏ?
- Nguồn tải có đổi không?
- Có xuất hiện bản phát hành trước, phụ thuộc VCS, URL trực tiếp hoặc gói ngoài dự kiến không?
- Có đổi environment marker hoặc nhánh nền tảng nào không?
- Có chuyển từ wheel sang yêu cầu xây dựng từ source không?

Không sửa hash thủ công cho vừa một artifact lạ. Nếu hash không khớp, dừng điều tra nguyên nhân: nguồn tải, file, cấu hình chỉ mục và khả năng artifact đã thay đổi.

### Bước 3: cài trong môi trường ứng viên sạch

```bash
python -m venv .venv-candidate
.venv-candidate/bin/python -m pip install \
  --require-hashes \
  -r requirements-prod.txt
.venv-candidate/bin/python -m pip check
```

Ví dụ lệnh dùng shell trên Linux. Interpreter dùng để tạo môi trường phải là phiên bản nằm trong ma trận kiểm tra. Chạy lại nhánh cài đặt phù hợp trên các nền tảng còn được hỗ trợ.

Với chế độ hash, các yêu cầu áp dụng cho môi trường phải được chốt và có hash phù hợp; phụ thuộc bắc cầu cũng cần được bao phủ. Hash xác nhận file nhận được khớp với giá trị đã chấp nhận, **không chứng minh nội dung file không độc hại hoặc không có lỗ hổng**.

Nếu test cần công cụ phát triển, cài chúng theo tập phụ thuộc kiểm thử đã được dự án khóa và kiểm tra rằng bước đó không âm thầm thay các phiên bản runtime vừa đánh giá. Một cách tổ chức là giải tập kiểm thử với tập runtime làm ràng buộc, rồi so sánh tập runtime thực tế sau cài. Không dùng một lệnh cài `pytest` không giới hạn phiên bản để phá tính kiểm soát của ví dụ.

### Bước 4: không sửa trực tiếp môi trường đang chạy

Tránh quy trình “SSH vào máy chủ rồi `pip install --upgrade`”. Nó khó tái tạo, khó biết tiến trình nào dùng tập gói nào và khó khôi phục chính xác.

Thay vào đó, xây dựng artifact ứng viên, kiểm thử artifact đó rồi triển khai cùng artifact đã được kiểm chứng. Nếu có nhiều replica hoặc worker, phải biết thời gian phiên bản cũ và mới cùng hoạt động.

## 8. Kiểm thử theo từng tầng bằng chứng

Một quy trình có thể kiểm tra từ rẻ đến đắt để phát hiện lỗi sớm. Mỗi tầng trả lời một câu hỏi khác nhau.

### Tầng 1: giải phụ thuộc và cài đặt

- Tập yêu cầu có giải được trên môi trường mục tiêu không?
- Cài từ đầu có thành công không?
- Có cần compiler hoặc thư viện hệ thống mới không?
- Có kéo artifact từ nguồn được chấp nhận không?
- `pip check` có báo xung đột không?

Nếu resolver không tìm được nghiệm, đọc chuỗi ràng buộc gây xung đột. Không dùng `--no-deps` để che lỗi rồi coi đó là kết quả tương thích. Tùy trường hợp, cần chọn phiên bản khác, nâng một thành phần liên quan hoặc thay thư viện đã không còn hỗ trợ nhu cầu của ứng dụng.

### Tầng 2: import và khởi động

Thử import các điểm vào quan trọng, tải cấu hình và khởi động đúng hình thức phát hành:

- CLI: entry point được cài từ package, không chỉ chạy file source.
- Web: máy chủ WSGI hoặc ASGI với cấu hình gần production.
- Worker: tiến trình worker với broker thử nghiệm và các task được đăng ký.

Khởi động thành công chỉ là smoke test. Nhiều lỗi chỉ xuất hiện khi gọi endpoint, mở kết nối hoặc xử lý dữ liệu thực tế.

### Tầng 3: kiểm thử đơn vị và cảnh báo loại bỏ API

Bộ test cần kiểm tra phần ứng dụng phụ thuộc vào hành vi của thư viện. Rà soát cả cảnh báo deprecation, vì chúng báo trước những điểm có thể hỏng ở lần nâng tiếp theo.

Có thể dùng một job CI riêng để xử lý chặt cảnh báo thuộc mã ứng dụng hoặc các cảnh báo mới phát sinh. Không nên tắt toàn bộ cảnh báo chỉ vì một thư viện tạo nhiều thông báo; nếu cần ngoại lệ, ghi rõ thông báo, lý do và điều kiện gỡ bỏ.

Kiểm tra kiểu tĩnh, lint và kiểm thử đơn vị có giá trị bổ sung, nhưng không thay thế nhau. Kiểu dữ liệu có thể không đổi trong khi ý nghĩa xử lý đã khác.

### Tầng 4: kiểm thử tích hợp và contract

Kiểm thử với phiên bản dịch vụ ngoài tương ứng môi trường thật: cơ sở dữ liệu, broker, object storage hoặc API sandbox. Contract cần bao gồm cả đường lỗi, không chỉ yêu cầu thành công.

Ví dụ các điểm dễ bị bỏ sót:

- HTTP: timeout kết nối và đọc, redirect, proxy, TLS, retry, đóng kết nối.
- Cơ sở dữ liệu: transaction, rollback, khóa, pool và kiểu dữ liệu.
- Web framework: validation, serialization, authentication, middleware, lifespan.
- Worker: retry, xác nhận thông điệp, xử lý trùng, task cũ trong hàng đợi.
- CLI: mã thoát, stdout/stderr, encoding và tương thích định dạng đầu ra.

Sản phẩm mẫu ở mục 12 cung cấp file test client hoàn chỉnh cho ba hợp đồng: số tiền thập phân, timeout và HTTP lỗi. Kết quả đó cần đi cùng test tích hợp vì transport giả không kiểm tra mạng thật.

### Tầng 5: hiệu năng và tài nguyên

Đo trong điều kiện có thể so sánh với đường cơ sở:

- Độ trễ, đặc biệt p95/p99 khi hệ thống quan tâm đến đuôi phân phối.
- Throughput, tỷ lệ lỗi và timeout.
- CPU, bộ nhớ, số kết nối, độ dài hàng đợi.
- Thời gian khởi động và kích thước artifact nếu ảnh hưởng phát hành.

Không kết luận từ một lần chạy ngắn trên máy đang bận. Thống nhất trước tải thử, dữ liệu, số lần chạy và mức biến động chấp nhận được. Một bản sửa lỗi có thể chậm hơn chút nhưng vẫn đáng triển khai; quyết định phải xét cả lợi ích và chi phí, không chỉ một con số benchmark.

## 9. Đánh giá rủi ro: tách rủi ro thay đổi khỏi rủi ro trì hoãn

Có hai câu hỏi độc lập:

- **Nếu nâng cấp, điều gì có thể hỏng?** Đây là rủi ro do thay đổi.
- **Nếu chưa nâng, điều gì tiếp tục đe dọa ứng dụng?** Đây là rủi ro do trì hoãn.

Một bản vá bảo mật có thể rủi ro triển khai cao nhưng vẫn phải xử lý khẩn vì rủi ro giữ nguyên còn cao hơn. Ngược lại, một tính năng mới ít giá trị không nhất thiết đáng đánh đổi một cuộc di chuyển dữ liệu phức tạp ngay lập tức.

### Các yếu tố cần ghi rõ

| Yếu tố | Dấu hiệu cần tăng mức thận trọng |
|---|---|
| Phạm vi ảnh hưởng | Dùng trong xác thực, thanh toán, dữ liệu nhạy cảm hoặc đường xử lý chính |
| Mức thay đổi | API bị xóa, thay validation, đổi giao thức hoặc định dạng lưu |
| Khả năng phát hiện | Test yếu, thiếu quan sát vận hành, lỗi chỉ xuất hiện dưới tải |
| Khả năng phục hồi | Có ghi dữ liệu mới mà phiên bản cũ không đọc được |
| Nguồn cung ứng | Nguồn tải thay đổi, package lạ, thay maintainer hoặc pipeline xây dựng |
| Nhu cầu trì hoãn | Lỗ hổng có thể tác động môi trường thực tế, lỗi đang xảy ra, hết hỗ trợ |

Không cần biến mọi yếu tố thành một tổng điểm giả chính xác. Một điều kiện nghiêm trọng như “phiên bản cũ không đọc được dữ liệu mới” có thể quyết định cách triển khai dù các yếu tố khác đều thấp.

### Kiểm tra bảo mật với phạm vi đúng

Một công cụ kiểm tra advisory như `pip-audit` có thể hỗ trợ phát hiện lỗ hổng đã biết trong tập yêu cầu. Ví dụ, khi công cụ đã có trong môi trường audit được kiểm soát:

```bash
pip-audit -r requirements-prod.txt
```

Cần hiểu chế độ thực thi và nguồn dữ liệu mà công cụ sử dụng. Một số thao tác giải hoặc thu thập metadata có thể liên hệ chỉ mục gói và có thể cần xử lý metadata xây dựng. Không coi công cụ audit hay thao tác “chỉ tải metadata” là ranh giới an toàn để đưa gói không tin cậy vào hệ thống có bí mật.

Đối với mỗi phát hiện:

1. Xác nhận đúng distribution, phiên bản và artifact mà ứng dụng sử dụng.
2. Đọc điều kiện khai thác và phạm vi bị ảnh hưởng từ advisory.
3. Kiểm tra tính năng bị ảnh hưởng có được bật, đường dữ liệu có tiếp cận được và quyền thực thi liên quan không.
4. Xác định bản sửa hoặc biện pháp giảm thiểu phù hợp.
5. Ghi quyết định, chủ sở hữu và hạn xem lại nếu phải trì hoãn.

Không thấy advisory không đồng nghĩa không có lỗ hổng. Ngược lại, một phát hiện tồn tại trong gói phát triển không tự có cùng mức phơi nhiễm như gói runtime; nó vẫn có thể ảnh hưởng CI hoặc quá trình build và cần được phân loại theo bề mặt thực tế.

Không bỏ qua cảnh báo chỉ vì chức năng bị ảnh hưởng “có lẽ không dùng”. Nếu quyết định chấp nhận rủi ro tạm thời, cần bằng chứng, thời hạn và người phê duyệt theo quy trình của tổ chức.

### Rủi ro chuỗi cung ứng và pháp lý sử dụng

Ngoài CVE hoặc advisory, kiểm tra thêm:

- Tên gói có đúng không, có nhầm với gói gần giống không?
- Private index và public index được cấu hình thế nào? Có thể vô tình chọn gói cùng tên từ nguồn không mong muốn không?
- Có thay từ bản phát hành đã kiểm soát sang nhánh VCS hoặc URL chưa được rà soát không?
- Artifact có cần build từ source và thực thi backend xây dựng trong CI không?
- Thông tin nguồn gốc, chữ ký hoặc chứng thực nếu dự án cung cấp có được xác minh theo chính sách không?
- Giấy phép và nghĩa vụ phân phối có thay đổi cần bộ phận có trách nhiệm rà soát không?

Không đưa token, thông tin xác thực chỉ mục riêng hoặc URL chứa bí mật vào log, báo cáo dependency hoặc file commit. Quét gói Python cũng không thay thế kiểm tra thư viện hệ thống và base image của container.

## 10. Đặt tiêu chí chấp nhận trước khi triển khai

Nếu đợi đến lúc test ra kết quả mới chọn ngưỡng, nhóm dễ hạ tiêu chuẩn để hợp thức hóa thay đổi đã làm.

Ví dụ các cổng chấp nhận cho một dịch vụ giả định:

- Cài sạch và `pip check` thành công trên toàn bộ nhánh môi trường bắt buộc.
- Test đơn vị, tích hợp và contract liên quan đều đạt.
- Không có cảnh báo deprecation mới chưa được phân loại.
- Không có rủi ro bảo mật mới vượt chính sách của tổ chức.
- Luồng tạo và đọc hóa đơn, timeout, retry và rollback transaction hoạt động đúng.
- Dưới tải thử đã thống nhất, p95 không tăng quá 10% so với đường cơ sở.
- Khi canary có đủ lưu lượng đại diện, tỷ lệ lỗi không tăng quá 0,1 điểm phần trăm so với nhóm đối chứng.
- Có artifact cũ, cấu hình tương ứng và quy trình phục hồi đã được kiểm tra.

Các ngưỡng trên là minh họa, phải được điều chỉnh theo sản phẩm. “Tăng 0,1 điểm phần trăm” khác “tăng 0,1% tương đối”: từ 0,20% lỗi lên 0,25% là tăng 0,05 điểm phần trăm. Với canary ít request, chỉ số trung bình có thể che mất lỗi hiếm; cần cả số mẫu, thời gian quan sát và luồng nghiệp vụ đại diện.

## 11. Triển khai có kiểm soát và chuẩn bị phục hồi

Một quy trình phát hành phù hợp có thể là:

```mermaid
flowchart TD
    A["Commit ứng viên và mục tiêu cập nhật"] --> B["Giải phụ thuộc, đọc diff và cài sạch"]
    B --> C{"Ma trận kiểm thử và rà soát rủi ro đạt?"}
    C -->|Không| D["Sửa phạm vi hoặc xử lý lỗi; kiểm tra lại"]
    D --> B
    C -->|Có| E["Build và kiểm tra artifact"]
    E --> F["Staging gần môi trường thật"]
    F --> G["Canary hoặc triển khai theo đợt"]
    G --> H{"Chỉ số đạt tiêu chí đã đặt?"}
    H -->|Có| I["Mở rộng và ghi nhận kết quả"]
    H -->|Không| J["Dừng mở rộng và phục hồi theo kế hoạch"]
```

Không phải ứng dụng nào cũng có canary. Với CLI, có thể phát hành thử cho nhóm người dùng nội bộ. Với worker, có thể dùng hàng đợi riêng hoặc nhóm worker ứng viên có phạm vi nhỏ và đo được, tránh đưa cùng một task có tác dụng phụ vào hai hệ thống chỉ để so sánh.

### Rollback không chỉ là hạ phiên bản gói

Nếu ứng dụng không thay dữ liệu bền vững, việc triển khai lại artifact cũ thường đơn giản hơn. Nhưng nếu bản mới đã thay schema, ghi kiểu dữ liệu mới, đổi cache hoặc phát thông điệp mới, artifact cũ có thể không còn chạy an toàn.

Trước khi triển khai cần trả lời:

- Phiên bản cũ có đọc được dữ liệu do phiên bản mới ghi không?
- Worker cũ có xử lý được task do web mới tạo không?
- Có cần drain worker, tạm dừng producer hoặc tách version của thông điệp không?
- Migration có thể đảo ngược thực sự hay chỉ có script mang tên downgrade?
- Backup đã có và có thể phục hồi trong thời gian chấp nhận được không?
- Dữ liệu phát sinh sau backup sẽ được xử lý ra sao?

Với thay đổi schema, cách tiếp cận mở rộng rồi thu hẹp thường an toàn hơn: thêm cấu trúc tương thích trước, chuyển mã và dữ liệu theo từng bước, chỉ bỏ phần cũ sau khi không còn phiên bản nào phụ thuộc vào nó. Đây là một quy trình riêng cần kiểm thử, không phải tác dụng tự động của công cụ quản lý phụ thuộc.

Nếu quay lui sẽ khôi phục một lỗ hổng nghiêm trọng, kế hoạch phục hồi cần có biện pháp giảm thiểu hoặc bản sửa thay thế. Không xem việc trở lại artifact cũ là mặc nhiên an toàn trong mọi hoàn cảnh.

## 12. Sản phẩm mẫu: nâng thư viện HTTP cho dịch vụ hóa đơn

### Bối cảnh và dữ kiện đầu vào

Một ứng dụng giả định có các đặc điểm:

- Web API và worker dùng cùng một lớp client gọi dịch vụ hóa đơn.
- Python 3.11 và 3.12 đều nằm trong phạm vi hỗ trợ.
- Runtime được chốt bằng `requirements-prod.txt` có hash.
- Một bản phát hành thư viện HTTP sửa lỗi mà nhóm đã tái hiện trong đường xử lý timeout.
- Bản giải ứng viên đổi thư viện HTTP và hai phụ thuộc bắc cầu.
- CI hiện có test yêu cầu thành công, nhưng chưa có test timeout và phản hồi lỗi.
- Thay đổi không đòi hỏi migration cơ sở dữ liệu.
- Sau cài sạch trên Python 3.11, `pip check` thành công.

Hãy xác định những bằng chứng còn thiếu trước khi phát hành và cách giới hạn phạm vi rủi ro. Không giả định rằng bản mới có lỗ hổng hoặc hết lỗ hổng nếu đề chưa cung cấp dữ kiện đó.

### Quy trình từ đề xuất đến quyết định

Một phương án hợp lý gồm:

1. Đọc release notes của cả khoảng nâng cấp và thay đổi của hai gói bắc cầu; kiểm tra nguồn tải và lý do chúng đổi.
2. Chạy đường cơ sở để xác nhận lỗi timeout và hành vi đang có.
3. Thêm test timeout, HTTP lỗi và cách client đóng tài nguyên; dùng test contract giả lập cho ranh giới ứng dụng.
4. Kiểm thử mạng thật trong sandbox để bao phủ TLS, kết nối, timeout và retry thực tế mà mock không chứng minh được.
5. Lặp lại cài sạch và kiểm thử trên Python 3.12, không suy từ kết quả 3.11.
6. Chạy cả web API và worker vì chúng có vòng đời tiến trình khác nhau dù dùng chung client.
7. Đánh giá advisory và rủi ro nguồn cung cho tập runtime mới; không chỉ xem gói được yêu cầu cập nhật.
8. Build artifact ứng viên, kiểm tra trên staging và triển khai giới hạn với chỉ số timeout, tỷ lệ lỗi, p95 và số kết nối.
9. Giữ artifact cũ và xác nhận không có thay đổi dữ liệu khiến rollback không an toàn. Việc không có migration giúp giảm rủi ro, nhưng không tự loại bỏ mọi thay đổi cache hoặc thông điệp.

Kết luận hiện tại là **chưa đủ bằng chứng phát hành**. `pip check` thành công trên một phiên bản Python chỉ hoàn thành một phần nhỏ của ma trận tương thích.

### Sản phẩm đầu ra và cách nghiệm thu

Đầu ra kỹ thuật là file `test_billing_client.py` hoàn chỉnh bên dưới. Lưu đúng nội dung đó trong dự án thử nghiệm, chạy bằng interpreter của môi trường ứng viên đã cài runtime và bộ công cụ kiểm thử khóa phiên bản theo mục 7:

### Ví dụ test ranh giới với thư viện HTTP

Đoạn sau là một file test tự chứa dùng `pytest` và `httpx`. Transport giả lập không gọi mạng; nó kiểm tra cách mã ứng dụng sử dụng thư viện và chuyển lỗi timeout thành lỗi có nghĩa cho ứng dụng.

```python
from decimal import Decimal

import httpx
import pytest


class BillingTimeout(RuntimeError):
    pass


def fetch_invoice_total(client: httpx.Client, invoice_id: int) -> Decimal:
    try:
        response = client.get(f"/invoices/{invoice_id}")
    except httpx.TimeoutException as exc:
        raise BillingTimeout("Không lấy được hóa đơn trong thời hạn") from exc

    response.raise_for_status()
    return Decimal(response.json()["total"])


def test_invoice_total_preserves_decimal_value():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/invoices/42"
        return httpx.Response(200, json={"total": "125000.50"})

    with httpx.Client(
        base_url="https://billing.invalid",
        transport=httpx.MockTransport(handler),
        timeout=5.0,
    ) as client:
        assert fetch_invoice_total(client, 42) == Decimal("125000.50")


def test_timeout_has_application_meaning():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timeout giả lập", request=request)

    with httpx.Client(
        base_url="https://billing.invalid",
        transport=httpx.MockTransport(handler),
        timeout=5.0,
    ) as client:
        with pytest.raises(BillingTimeout):
            fetch_invoice_total(client, 42)


def test_http_error_is_not_accepted_as_an_invoice():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "temporarily unavailable"})

    with httpx.Client(
        base_url="https://billing.invalid",
        transport=httpx.MockTransport(handler),
        timeout=5.0,
    ) as client:
        with pytest.raises(httpx.HTTPStatusError):
            fetch_invoice_total(client, 42)
```

Giới hạn của ví dụ cũng phải rõ: transport giả không kiểm tra DNS, TLS thật, pool kết nối, server đối tác hay việc timeout 5 giây thực sự được thực thi trên mạng. Vì vậy, các test này cần đi cùng test tích hợp và kiểm tra vận hành khi thay đổi liên quan các phần đó.

```bash
.venv-candidate/bin/python -m pip check
.venv-candidate/bin/python -m pytest -q test_billing_client.py
```

Kết quả mong đợi của riêng file này là **3 test đạt**: giữ chính xác số tiền thập phân, chuyển timeout thành lỗi ứng dụng, không chấp nhận HTTP 503 như hóa đơn hợp lệ. Đây là kết quả kỳ vọng để tự nghiệm thu, không phải báo cáo đã chạy test hoặc chứng nhận ứng viên nào an toàn.

Sau khi bổ sung các kiểm tra còn thiếu, giả sử nhóm thu được bộ dữ kiện mô phỏng sau. Dùng nó để hoàn thành quyết định thay vì suy từ một lần `pip check`:

| Cổng kiểm chứng | Kết quả giả định cuối quy trình | Quyết định |
|---|---|---|
| Tập gói | Diff chỉ gồm HTTP client và hai gói bắc cầu đã giải thích; hash và nguồn tải được duyệt | Đúng phạm vi |
| Ma trận môi trường | Cài sạch, test client, khởi động web và worker trên Linux với Python 3.11 và 3.12 đều đạt | Đạt các nhánh bắt buộc |
| Tích hợp | Sandbox đạt kiểm tra TLS, timeout, retry và đóng kết nối | Bổ sung được khoảng trống của mock |
| Advisory và nguồn cung | Đã rà soát toàn bộ tập runtime; không có phát hiện vượt chính sách giả định của nhóm | Đủ cổng rủi ro đã đặt, không kết luận tuyệt đối không có lỗ hổng |
| Hiệu năng | Cùng tải thử, p95 từ 120 ms lên 126 ms, tức tăng 5%, dưới ngưỡng 10% | Đạt ngưỡng của ca này |
| Canary | Mỗi nhóm có 10.000 request đại diện trong cửa sổ đã thống nhất; lỗi từ 20 lên 25 request, tức 0,20% lên 0,25% | Tăng 0,05 điểm phần trăm, dưới ngưỡng 0,1 điểm phần trăm |
| Phục hồi | Artifact cũ được lưu bằng tham chiếu bất biến; staging xác nhận dữ liệu, cache và thông điệp vẫn đọc được khi quay lui | Có đường phục hồi đã kiểm tra |

Bản ghi kết luận hoàn chỉnh của ca mô phỏng: **cho phép mở rộng triển khai cùng artifact ứng viên đã kiểm chứng**. Chủ sở hữu phát hành tiếp tục theo dõi timeout, tỷ lệ lỗi, p95 và số kết nối; nếu vượt cổng đã đặt thì dừng mở rộng, xác minh tính an toàn của dữ liệu rồi dùng artifact cũ theo kế hoạch. Các số liệu này không thay thế chính sách hay yêu cầu cỡ mẫu của một dịch vụ thật.

### Phân tích lựa chọn thiết kế và ngoại lệ

1. **Client được truyền vào hàm:** Cùng một logic nghiệp vụ dùng được với transport giả trong test và client thật ở ứng dụng; không cần mạng thật để kiểm tra chuyển lỗi.
2. **Tiền dùng `Decimal` từ chuỗi:** Giá trị `125000.50` không đi qua số thực nhị phân, tránh mất ý nghĩa độ chính xác khi kiểm tra hợp đồng trả về.
3. **Chỉ chuyển lỗi timeout và giữ lỗi HTTP riêng:** Worker hoặc web có thể áp chính sách khác nhau cho lỗi thời hạn và phản hồi 503; không biến mọi lỗi thành kết quả tiền bằng không.
4. **Nghiệm thu theo nhiều cổng:** Kết quả mock, cài sạch, tích hợp và quan sát artifact bổ sung cho nhau; không cổng riêng lẻ nào chứng minh mọi loại tương thích.

**Nhánh ngoại lệ:** Nếu Python 3.11 đạt nhưng Python 3.12 không có wheel và build từ source thất bại, giữ trạng thái chặn phát hành dù các chỉ số canary thử nghiệm đẹp. Chọn ứng viên hỗ trợ đủ ma trận hoặc chuẩn bị pipeline build được kiểm soát rồi kiểm tra lại; không tự bỏ Python 3.12 khỏi cam kết. Nếu phát hiện cache hoặc thông điệp mới không đọc được bằng mã cũ, cũng không áp dụng quyết định rollback ở bảng trên cho đến khi đã xử lý tương thích dữ liệu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nâng mọi gói trong một lần | Khó khoanh vùng nguyên nhân và quay lui | Tách theo mục tiêu hoặc cụm tương thích |
| Chỉ chạy `pip check` | Không kiểm tra hành vi ứng dụng | Kết hợp test, ma trận môi trường và quan sát vận hành |
| Cài trên môi trường cũ rồi kết luận đạt | Có thể dựa vào gói sót lại hoặc trạng thái cũ | Tạo môi trường sạch từ đầu |
| Chỉ test từ source checkout | Bỏ sót lỗi đóng gói và entry point | Cài và test artifact phát hành |
| Thấy bot báo xanh là merge | Bỏ sót release notes và rủi ro không có test | Review diff và xác nhận tiêu chí chấp nhận |
| Có hash nên coi gói an toàn | Hash chỉ kiểm tra khớp nội dung đã chấp nhận | Rà soát nguồn, advisory, build và quyền truy cập |
| Ép cài bằng `--no-deps` khi resolver báo lỗi | Tạo môi trường không đáp ứng yêu cầu đã khai báo | Giải quyết ràng buộc hoặc thay phạm vi nâng |
| Hạ phiên bản bằng tay trên production | Không phục hồi được artifact, cấu hình và dữ liệu đồng bộ | Triển khai lại artifact xác định với kế hoạch phục hồi |
| Đóng băng vĩnh viễn để tránh lỗi | Dồn rủi ro và chi phí di chuyển về sau | Lịch rà soát đều, ngoại lệ có chủ sở hữu và hạn xem lại |

## 13. Duy trì quy trình sau lần nâng cấp

Sau khi phát hành thành công, lưu một bản ghi đủ ngắn để lần sau sử dụng được:

```text
Mục tiêu và lý do nâng cấp:
Commit nguồn và tham chiếu artifact:
Phụ thuộc trực tiếp/bắc cầu đã đổi:
Phiên bản Python và nền tảng đã kiểm tra:
Test và kết quả quan sát vận hành:
Rủi ro còn lại, người phụ trách, hạn xem lại:
Cách phục hồi và điều kiện kích hoạt:
Kết quả triển khai:
```

Tự động hóa có thể mở đề xuất cập nhật, tạo diff, chạy test, kiểm tra advisory và nhắc các ngoại lệ sắp hết hạn. Chính sách auto-merge, nếu có, chỉ nên áp dụng cho phạm vi đã được xác định rõ và có bằng chứng tương ứng; nhãn “patch” không tự là giấy phép bỏ qua kiểm tra.

Theo dõi các ràng buộc tạm thời, cảnh báo deprecation và nhánh sắp hết hỗ trợ như một phần công việc bảo trì. Cập nhật nhỏ thường xuyên giúp giảm khoảng cách giữa hệ thống hiện tại và hệ sinh thái, nhưng chỉ có giá trị khi đi cùng khả năng quan sát và phục hồi.

## Bài thực hành

### Bài 1. Phân loại chứng cứ cập nhật

Đầu vào: `requirements-prod.in` cho phép `httpx>=0.27,<0.29`; bản giải cũ chọn `httpx==0.27.2`; bản giải ứng viên chọn `httpx==0.28.1` và đổi hai gói bắc cầu. Production vẫn chạy artifact cũ. Chưa có kết quả kiểm thử ứng viên. Các phiên bản chỉ là dữ kiện bài tập, không khẳng định bản nào sửa lỗi cụ thể.

Yêu cầu đầu ra: bảng bốn lớp thông tin nêu lớp nào đã đổi, lớp nào chưa có bằng chứng đổi; liệt kê ba việc phải kiểm tra tiếp trước khi nói production đã dùng thư viện mới.

### Bài 2. Xử lý nhánh nền tảng bị thiếu

Đầu vào: CLI cam kết Python 3.11 và 3.12 trên Linux ARM64; ứng viên cài được bằng wheel trên 3.11. Với 3.12, resolver tìm được tập nghiệm nhưng không có wheel cho một gói mở rộng C; CI chuyển sang build từ source rồi báo thiếu compiler. Nhóm chưa có chính sách hay pipeline xây dựng gói này.

Yêu cầu đầu ra: kết luận có được phát hành cho toàn bộ phạm vi đã cam kết hay không; phân biệt lỗi giải phụ thuộc với lỗi xây dựng artifact; đề xuất hai hướng xử lý có thể kiểm chứng, không dùng `--no-deps` và không tự giảm phạm vi hỗ trợ.

### Bài 3. Quyết định vá gấp và phục hồi

Đầu vào: advisory chính thức xác nhận phiên bản driver hiện tại bị ảnh hưởng ở tính năng đang bật; bản vá ứng viên đã qua test chức năng. Driver mới ghi cache định dạng V2, driver cũ chỉ đọc V1. Có thể tắt cache mà không mất dữ liệu gốc, nhưng phương án tắt và tái tạo cache chưa được kiểm tra. Chủ hệ thống yêu cầu xử lý trong 24 giờ; không cung cấp thêm dữ kiện về khai thác thực tế.

Yêu cầu đầu ra: bản ghi quyết định ngắn tách rủi ro nâng và rủi ro trì hoãn; kế hoạch kiểm tra biên dữ liệu trước rollout, tiêu chí dừng và phương án phục hồi không mặc nhiên quay về phiên bản có lỗ hổng.

### Bài 4. Tổng hợp cổng phát hành

Đầu vào: web và worker hỗ trợ Python 3.11/3.12 trên Linux; runtime đã khóa hash. Cài sạch, test đơn vị và `pip check` đều đạt cả hai phiên bản. Test retry của worker chưa chạy; contract với broker còn thiếu. Canary giả định có 20.000 request ở mỗi nhóm: nhóm cũ lỗi 40 request, nhóm mới lỗi 70 request; p95 từ 200 ms lên 216 ms dưới cùng tải. Chính sách ca này cho phép p95 tăng tối đa 10% và tỷ lệ lỗi tăng tối đa 0,1 điểm phần trăm. Không có thay đổi schema; khả năng đọc thông điệp cũ/mới chưa kiểm tra.

Yêu cầu đầu ra: tính hai mức tăng; lập quyết định mở rộng hay dừng kèm ít nhất bốn việc còn thiếu và một điều kiện kiểm chứng phục hồi. Không suy rằng “không migration” đồng nghĩa “rollback an toàn”.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Khai báo không đổi vì khoảng cho phép đã bao phủ ứng viên; bản giải đổi ở client và hai gói bắc cầu; môi trường ứng viên chưa được chứng minh vì chưa có cài sạch; artifact production vẫn cũ theo dữ kiện. Ba việc tiếp theo: rà soát diff cùng release notes và nguồn gói; cài sạch rồi kiểm thử ma trận được hỗ trợ; xây dựng, kiểm chứng và triển khai artifact xác định. Sau triển khai còn phải đối chiếu thông tin artifact/môi trường đang chạy, vì đổi file trong kho mã không tự đổi tiến trình production.

**Bài 2.** Chưa được phát hành cho toàn bộ phạm vi cam kết. Resolver đã tìm được nghiệm nên lỗi hiện tại nằm ở bước build trên Python 3.12/ARM64, không phải bằng chứng có xung đột phiên bản. Hướng một: chọn ứng viên khác có wheel phù hợp, rồi giải lại và chạy ma trận từ đầu. Hướng hai: thiết kế pipeline build cô lập với compiler và thư viện hệ thống được kiểm soát, kiểm tra nguồn cùng artifact kết quả, rồi cài và test chính artifact đó trên môi trường sạch. Cả hai giữ nguyên cam kết hỗ trợ; không bỏ qua gói C chỉ để cài “thành công”.

**Bài 3.** Trì hoãn giữ nguyên rủi ro advisory ở tính năng đang bật; nâng gấp có rủi ro driver cũ không đọc cache V2. Chưa thể kết luận mức độ khai thác chỉ từ hạn 24 giờ. Ưu tiên tập thay đổi nhỏ để vá, giao chủ sở hữu kiểm tra tắt/xóa cache V2 và tái tạo từ dữ liệu gốc trên staging; test cả khi hai phiên bản cùng tồn tại. Chỉ rollout khi luồng dùng dữ liệu gốc vẫn đúng, việc tái tạo cache không gây tải vượt ngưỡng đã định và có phương án phục hồi được duyệt. Dừng nếu lỗi đọc cache hoặc mất khả năng lấy dữ liệu gốc. Ưu tiên giữ bản đã vá với cache tắt nếu phương án đã kiểm chứng; nếu phải quay về bản cũ, cần biện pháp giảm thiểu advisory được xác nhận hoặc bản sửa thay thế, không xem hạ phiên bản là đủ an toàn.

**Bài 4.** p95 tăng `(216 - 200) / 200 × 100 = 8%`, đạt cổng 10%. Tỷ lệ lỗi cũ `40 / 20000 × 100 = 0,20%`, mới `70 / 20000 × 100 = 0,35%`, tăng **0,15 điểm phần trăm**, vượt 0,1 nên dừng mở rộng. Các việc còn thiếu gồm chạy test retry worker, contract broker, kiểm tra thông điệp cũ/mới, điều tra chênh lệch lỗi canary và rà soát bằng chứng advisory/nguồn cung nếu chưa có. Phải xác nhận worker/artifact cũ đọc được thông điệp đã phát sinh hoặc có cơ chế drain/tách phiên bản đã thử trước khi phục hồi; không có migration chưa trả lời câu hỏi này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `pip freeze` từ máy phát triển không tự bảo đảm tái tạo trên mọi nền tảng?
2. `~=1.4` khác `~=1.4.0` ở cận trên như thế nào, và cả hai có chứng minh tương thích hành vi không?
3. `pip check` trả mã thành công nhưng endpoint vẫn lỗi là mâu thuẫn hay không? Vì sao?
4. Vì sao hash hợp lệ và báo cáo không có advisory vẫn chưa đủ kết luận gói an toàn?
5. `MockTransport` trong sản phẩm mẫu kiểm chứng được điều gì và không kiểm chứng được điều gì về timeout?
6. Khi nào một lần cập nhật cần kiểm tra cả extra và thông điệp giữa web/worker, dù chỉ yêu cầu nâng một gói?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nó chụp các distribution đang cài, có thể gồm gói thử nghiệm và lựa chọn riêng của máy đó. Interpreter, marker, wheel và thư viện hệ thống ở nền tảng khác có thể khác; cần khai báo có chủ đích, bản giải theo phạm vi công cụ và kiểm tra cài sạch trong ma trận.
2. `~=1.4` tương đương cận `>=1.4` với nhánh `1.*`; `~=1.4.0` tương đương `>=1.4.0` với nhánh `1.4.*`, theo quy tắc chỉ định phiên bản. Chúng quy định phiên bản được chọn, không xác nhận mọi phiên bản trong khoảng đã qua test hành vi ứng dụng.
3. Không mâu thuẫn: `pip check` kiểm tra yêu cầu phụ thuộc được distribution khai báo. Endpoint có thể hỏng vì đổi API, validation, cấu hình hoặc dữ liệu mà metadata không mô tả; phải điều tra và thêm test đúng ranh giới đó.
4. Hash chỉ đối chiếu artifact với giá trị đã chấp nhận; một artifact có nội dung nguy hiểm vẫn có hash đúng. Không có advisory chỉ phản ánh dữ liệu lỗ hổng đã biết mà công cụ tra được; nguồn gói, build, quyền truy cập và hành vi vẫn cần rà soát.
5. Nó kiểm tra hàm chuyển `httpx.ReadTimeout` thành `BillingTimeout` và giữ nguyên nguyên nhân lỗi. Nó không đo hay ép mạng thật ngừng sau 5 giây, không chứng minh DNS/TLS/pool hoạt động; cần tích hợp trong sandbox cho những điều kiện đó.
6. Khi gói hoặc phần bắc cầu của nó tham gia tính năng tùy chọn, tuần tự hóa hoặc giao thức mà nhiều tiến trình dùng chung. Extra có thể thêm nhánh phụ thuộc khác và web/worker cũ mới có thể cùng chạy, nên một yêu cầu nâng gói nhỏ vẫn có thể đổi các hợp đồng đó.

</details>

## Checklist trước khi xuất bản

- [ ] Có lý do và phạm vi cập nhật rõ ràng.
- [ ] Đã đọc thay đổi trong toàn bộ khoảng phiên bản cần đi qua.
- [ ] Đã xem diff của cả phụ thuộc trực tiếp lẫn bắc cầu.
- [ ] Nguồn gói, artifact và hash được kiểm soát.
- [ ] Bản giải và khai báo phụ thuộc nhất quán.
- [ ] Cài sạch thành công trên các môi trường cam kết hỗ trợ.
- [ ] CI lưu riêng kết quả giải phụ thuộc, `pip check` và test hành vi; không thay cổng test bằng kết quả cài đặt.
- [ ] Test bao phủ luồng thành công, đường lỗi và tích hợp liên quan.
- [ ] Kiểm tra bảo mật được phân loại theo bề mặt thực tế.
- [ ] Artifact đem triển khai là artifact đã kiểm chứng.
- [ ] Có tiêu chí dừng, chỉ số quan sát và kế hoạch phục hồi dữ liệu nếu cần.
- [ ] Kết quả, ngoại lệ và việc cần xem lại đã có người chịu trách nhiệm.

Cốt lõi của quản lý cập nhật là biến một thay đổi trong đồ thị phụ thuộc thành quyết định có bằng chứng. Một tập gói “cài được” mới chỉ là điểm bắt đầu; một bản phát hành đáng tin còn cần chạy đúng, phù hợp môi trường sử dụng, có rủi ro được hiểu rõ và có đường phục hồi thực tế.

## Tài liệu tham khảo

- [PyPA — Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/): Tra quy tắc phiên bản, toán tử so sánh và compatible release `~=`; không suy Semantic Versioning từ số phiên bản.
- [pip — pip check](https://pip.pypa.io/en/stable/cli/pip_check/): Tra phạm vi kiểm tra phụ thuộc đã cài và ý nghĩa kết quả lệnh; phân biệt với kiểm thử ứng dụng.
- [pip — Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): Tra chế độ hash, yêu cầu bao phủ phụ thuộc và các giới hạn khi cài đặt gói.
- [pip-tools — Tài liệu chính thức](https://pip-tools.readthedocs.io/): Tra `pip-compile`, cập nhật chọn lọc, sinh hash và cách tổ chức requirements theo môi trường.
- [HTTPX — Tài liệu chính thức](https://www.python-httpx.org/): Tra client, ngoại lệ timeout và transports để đối chiếu sản phẩm mẫu với API của phiên bản đang dùng.
- [PyPA — pip-audit](https://github.com/pypa/pip-audit): Tra cách audit requirements, nguồn dữ liệu advisory, các chế độ thực thi và giới hạn của báo cáo lỗ hổng đã biết.
