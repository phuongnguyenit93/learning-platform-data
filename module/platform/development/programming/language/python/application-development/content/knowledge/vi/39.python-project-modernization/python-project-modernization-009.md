# Kiểm chứng bản build mới trong môi trường sạch bằng kiểm thử hồi quy, smoke test và so sánh đầu ra với bản cũ

> **Trọng tâm bài học:** Kiểm chứng đúng artifact Python đã cài trong runtime mới, qua smoke test, hồi quy và đối chiếu cũ/mới có oracle độc lập. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi artifact, môi trường và ca đã có bằng chứng; hai bản cho cùng kết quả không đồng nghĩa cả hai đúng, và ca chưa chạy không được ghi là pass.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt build thành công, cài đặt thành công và ứng dụng hoạt động đúng.
- Thiết kế môi trường build, môi trường runtime và môi trường điều khiển kiểm thử độc lập.
- Kiểm chứng wheel đã cài thay vì mã trong checkout hoặc editable install.
- Thiết kế ca hồi quy có đầu vào, oracle, exit code, luồng stdout/stderr và tác dụng phụ rõ ràng.
- Đối chiếu hai bản mà không che mất thay đổi nghiệp vụ dưới bước chuẩn hóa.
- Đưa ra quyết định giữ/chặn bản phát hành dựa trên bằng chứng có nguồn gốc.

Một dự án Python có thể chạy đúng trong thư mục phát triển nhưng hỏng sau khi cài đặt: thiếu tệp dữ liệu trong wheel, thiếu phụ thuộc runtime, sai entry point, hoặc vô tình import mã nguồn thay vì gói đã phát hành. Khi hiện đại hóa cấu trúc dự án, hệ thống build, phiên bản Python hay thư viện, câu hỏi cần trả lời là: **người dùng cài đúng artifact mới trong môi trường được hỗ trợ thì có còn thực hiện được công việc đã cam kết hay không?**

Bài học xây dựng một quy trình kiểm chứng cho CLI nghiệp vụ giả định do nhóm sở hữu. Quy trình nối ba lớp bằng chứng: smoke test cho khả năng khởi động và sử dụng tối thiểu, kiểm thử hồi quy cho hợp đồng hành vi, và đối chiếu bản cũ/bản mới trên cùng dữ liệu. Nó không thay thế kiểm thử tải, kiểm toán bảo mật hay quy trình triển khai dịch vụ web.

> **Phạm vi minh họa:** Tên dự án, phiên bản, đường dẫn, dữ liệu, mã kiểm thử và báo cáo trong bài đều phục vụ học tập. Không có CLI hay artifact thực tế được cung cấp. Các lệnh và đoạn Python dưới đây là ví dụ tĩnh, chưa được chạy; mọi đầu ra được ghi là kỳ vọng hoặc bằng chứng tổng hợp, không phải kết quả kiểm chứng một bản phát hành thật. Không sử dụng dữ liệu khách hàng hay hệ thống bên ngoài.

## 1. Bối cảnh và cách xác định đối tượng kiểm chứng

Đơn vị được chấp nhận là một bộ gồm **artifact cụ thể + phụ thuộc đã phân giải + Python/OS mục tiêu + cấu hình + bộ dữ liệu kiểm chứng**. Chỉ ghi “commit đã qua test” là thiếu: cùng commit nhưng bộ phụ thuộc, nội dung artifact hoặc cách cài khác nhau có thể cho hành vi khác.

Cần phân biệt các tính chất sau:

| Tính chất | Câu hỏi | Bằng chứng thích hợp |
|---|---|---|
| Tương thích hành vi | Bản mới có giữ hợp đồng đầu vào/đầu ra không? | Hồi quy, oracle nghiệp vụ, so sánh cũ/mới |
| Tính đầy đủ của gói | Người dùng có nhận đủ mã, metadata, entry point và dữ liệu không? | Build từ sdist, cài artifact, smoke từ ngoài checkout |
| Khả năng tái lập môi trường | Có dựng lại bộ phụ thuộc và công cụ đã dùng không? | Phiên bản công cụ, nguồn gói, danh sách phân giải, tệp khóa theo nền tảng |
| Build tái lập theo byte | Hai lần build có tạo artifact cùng byte không? | So sánh hash trong quy trình tái lập riêng |

Cùng đầu ra nghiệp vụ không chứng minh hai artifact giống từng byte. Ngược lại, tên wheel giống nhau không chứng minh nội dung giống nhau. Hash nhận diện đúng tệp, không tự chứng minh tệp đúng nghiệp vụ.

## 2. Sản phẩm mẫu: hiện đại hóa và nghiệm thu CLI `tong-don`

Giả định nhóm chuyển dự án `tong-don` từ cấu trúc cũ sang `src/`, cấu hình đóng gói bằng `pyproject.toml` và loại bỏ phụ thuộc chỉ dùng khi phát triển. Bản chuẩn đang dùng là `1.8.4`; ứng viên là `1.9.0rc1`. Đây là nhãn giả định, không phải phiên bản của một sản phẩm ngoài đời.

Phạm vi hỗ trợ của ca học tập: Linux và Windows, Python 3.11 và 3.12. Cả hai bản cùng hỗ trợ các tổ hợp này. Ứng dụng đọc CSV cục bộ và ghi báo cáo JSON; không mạng, cơ sở dữ liệu, đồng hồ hệ thống hay cấu hình cá nhân. Tất cả ca thực hành chỉ dùng thư mục tạm do nhóm kiểm soát.

### 2.1. Hợp đồng ổn định trước khi so sánh

Giao diện chính:

```text
# Cú pháp giả định, chưa thực thi
tong-don --input orders.csv --output report.json
tong-don --help
tong-don --version
```

Hợp đồng nghiệp vụ trong bài:

1. CSV UTF-8 có đúng các cột `order_id,quantity,unit_vnd`; mỗi dòng dữ liệu là một đơn. `order_id` không rỗng và không trùng trong tệp.
2. `quantity` là số nguyên dương; `unit_vnd` là số nguyên không âm, tính bằng đồng Việt Nam. Không thuế, giảm giá, quy đổi tiền hay làm tròn trong ca này.
3. Tổng tiền là tổng `quantity × unit_vnd`; mọi phép tính giữ số nguyên, không đi qua `float`.
4. CSV chỉ có header hợp lệ là tập rỗng và cho báo cáo tổng bằng 0.
5. Thành công: exit code `0`, stderr rỗng, stdout là `WROTE report.json` kèm xuống dòng khi tên đầu ra là `report.json`.
6. JSON có đúng năm trường: `schema`, `currency`, `order_count`, `item_count`, `total_vnd`. `schema` bằng số nguyên `1`, `currency` bằng chuỗi `VND`; ba trường đếm/tổng còn lại là số nguyên không âm.
7. Lỗi dữ liệu có exit code `2`, không ghi báo cáo mới và không làm thay đổi tệp đầu vào. Riêng số lượng không dương có stderr chính xác `error: quantity must be positive` kèm xuống dòng và stdout rỗng.
8. `--help` thoát `0`, hiển thị các tùy chọn bắt buộc. `--version` thoát `0`, in `tong-don <version>`; giá trị phiên bản khác nhau là thay đổi có chủ đích.

Các hợp đồng như xử lý tệp đầu ra đã tồn tại, lỗi không đọc được tệp, BOM, chi tiết thông báo khi header thừa hoặc dòng dữ liệu không đầy đủ phải được chốt riêng trước khi đưa vào cổng phát hành. Không tự suy diễn quy tắc từ cách parser tình cờ hoạt động. Các ví dụ kiểm thử ở dưới chỉ kiểm tra những ca đã định nghĩa rõ.

### 2.2. Dữ liệu chuẩn và oracle độc lập

Fixture `orders.csv` giả định:

```csv
order_id,quantity,unit_vnd
ĐH-001,2,12500
ĐH-002,3,7000
```

Tính tay: `2 × 12.500 + 3 × 7.000 = 46.000` đồng; có 2 đơn và 5 sản phẩm. JSON kỳ vọng về ngữ nghĩa:

```json
{
  "schema": 1,
  "currency": "VND",
  "order_count": 2,
  "item_count": 5,
  "total_vnd": 46000
}
```

Đây là **oracle**: kết quả đúng được xác định từ hợp đồng và phép tính độc lập, không phải đầu ra mới được chép thành snapshot. Nếu hai bản cùng trả 45.000 thì phép so sánh cũ/mới vẫn có thể bằng nhau, nhưng cả hai đều sai với oracle 46.000.

### 2.3. Thiết kế sản phẩm kiểm chứng đầu-cuối

Sản phẩm của ca này là **bộ hợp đồng + harness đầy đủ ở mục 6.2 + hồ sơ đối chiếu**, không phải mã triển khai CLI. Harness là nội dung một file kiểm thử minh họa hoàn chỉnh trong phạm vi các ca được nêu; nó nhận hai launcher giả định qua `OLD_CLI`/`NEW_CLI`, tạo fixture riêng, gọi CLI, kiểm tra JSON, luồng xuất và tác dụng phụ, rồi đối chiếu với oracle. Mục 4 mô tả đường đi artifact và mục 8 đặt cổng chấp nhận; không cần thực thi các lệnh để đọc, phân tích hay làm bài thực hành này.

Chuỗi nghiệm thu kỳ vọng cho đầu vào hai đơn đã cho, **không phải bằng chứng đã quan sát**:

| Chặng | Đầu ra/điều kiện kỳ vọng của ca mẫu | Cách khép kín hồ sơ |
|---|---|---|
| Nhận diện | Baseline `1.8.4`, ứng viên `1.9.0rc1`, fixture mục 2.2 | Khi áp dụng thật phải đo hash artifact và fixture; trong bài chưa có artifact để đo |
| Cài và provenance | Hai runtime mới; metadata đúng bản; module nằm trong runtime tương ứng | Gắn log cài và đường dẫn launcher/module vào đúng ô môi trường, không lấy kết quả từ checkout |
| Smoke | Help/version đúng từng bản; ca CSV thoát 0; ca quantity âm thoát 2 | Dừng nếu một điều kiện bắt buộc sai; không gọi help thành công là đủ |
| Hồi quy | JSON đúng năm trường ở mục 2.2; stdout `WROTE report.json\n`, stderr rỗng; input không đổi | So từng bản với oracle `2/5/46000`, không chỉ so hai bản với nhau |
| Đối chiếu | JSON hai bản bằng nhau về ngữ nghĩa; version khác nhau đúng dự kiến | Chỉ bỏ khác biệt khoảng trắng/thứ tự khóa, không ép kiểu tiền |
| Tổng hợp | Từng ô Linux/Windows × Python 3.11/3.12 có kết quả riêng | Bài học để mọi ô ở `NOT_RUN`, quyết định thật là `NOT_ASSESSED`; không tạo số pass giả |

Ba quyết định thiết kế cần giữ khi vận dụng:

1. **Tách controller khỏi runtime:** pytest có thể kéo theo thư viện mà ứng dụng quên khai báo. Để công cụ test ở controller giúp ca cài mới phát hiện thiếu phụ thuộc thật.
2. **Giữ số nguyên và oracle tính tay:** tổng 46.000 VND không cần dung sai. So với kết quả độc lập bắt được cả trường hợp hai bản cùng sai, còn ca số lớn phát hiện mất chính xác qua `float`.
3. **Tách nhận diện khỏi tương thích:** hash trả lời “đang kiểm đúng tệp nào”; JSON và exit code trả lời “tệp đó có giữ hợp đồng không”. Một loại bằng chứng không thay thế loại kia.

**Nhánh biên:** Với CSV chỉ có header hợp lệ, mỗi bản phải thoát 0 và cho đủ năm trường với `order_count=0`, `item_count=0`, `total_vnd=0`, không coi tập rỗng là lỗi. Với dòng `BAD,-1,7000`, phải thoát 2, stdout rỗng, stderr đúng mục 2.1, không có báo cáo mới và input giữ nguyên. Hai nhánh đều đã có ca trong harness; nếu thiếu một CLI thật hoặc chưa đo artifact, chỉ có thiết kế kỳ vọng, chưa có kết luận phát hành.

## 3. Môi trường sạch phải sạch ở những lớp nào?

`venv` tạo một bộ gói Python riêng và mặc định tách khỏi các gói hệ thống; môi trường nên được tạo lại thay vì sao chép sang máy khác. Tuy vậy, nó không thay thế máy ảo hoặc container trong việc kiểm soát hệ điều hành, thư viện native hay trạng thái thư mục cá nhân. Vì đường dẫn venv đã có có thể được tái sử dụng, hãy chọn đường dẫn mới cho mỗi lượt xác minh. [Tài liệu Python về venv](https://docs.python.org/3.12/library/venv.html).

Bố trí đề xuất, tất cả tên là đường dẫn minh họa:

```text
release-lab/<run-id>/
├── source-new/          # nguồn ứng viên tại revision đã chốt
├── build-env/           # chỉ công cụ build
├── candidate-dist/      # chỉ artifact của đúng lượt này
├── runtime-old/         # artifact chuẩn + phụ thuộc runtime
├── runtime-new/         # wheel ứng viên + phụ thuộc runtime
├── runtime-sdist/       # nhánh cài sdist nếu định phát hành sdist
├── controller/          # pytest và công cụ điều khiển; không phải runtime
├── contract-tests/      # bộ kiểm thử, không chứa mã ứng dụng
├── work/                # nơi chạy CLI, nằm ngoài checkout
└── evidence/            # nhận diện artifact, log và đối chiếu
```

### 3.1. Kiểm soát nguồn nhiễm bẩn

| Nguồn trạng thái ẩn | Vì sao dễ tạo kết quả “xanh giả” | Biện pháp trong quy trình |
|---|---|---|
| Editable install | Sử dụng mã từ checkout, bỏ qua lỗi thiếu tệp trong wheel | Cài đúng đường dẫn artifact, không `pip install -e .` |
| CWD ở gốc dự án | Flat layout có thể làm Python thấy mã chưa đóng gói | Chạy từ `work/`, kiểm tra đường dẫn module |
| `PYTHONPATH`, `PYTHONHOME` | Trỏ sang nguồn hoặc Python không định dùng | Xóa khỏi môi trường kiểm chứng; ghi nhận cấu hình liên quan |
| Công cụ test trong runtime | Phụ thuộc của pytest có thể vô tình bù cho dependency ứng dụng bị thiếu | Runtime chỉ chứa gói cần chạy; controller nằm riêng |
| Thư mục cá nhân/cấu hình cũ | Máy tác giả có trạng thái mà người cài mới không có | Tài khoản hoặc HOME tạm, cấu hình tối thiểu được chỉ định |
| Cache hoặc thư mục dist dùng chung | Có thể chọn nhầm wheel cũ | Thư mục đầu ra duy nhất theo run-id, tên tệp cụ thể và hash |
| Mạng và nguồn gói không ghi nhận | Cùng lệnh có thể phân giải khác lần trước | Nguồn phân phối được duyệt, ghi bộ phụ thuộc đã phân giải |
| Thư viện OS/native | Venv không tách những thành phần này | Runner/container/VM mục tiêu, ghi image và kiến trúc |

“Sạch” không đồng nghĩa “không được dùng cache trong mọi tình huống”. Cache có nhận diện và kiểm soát có thể dùng để tăng tốc. Nhưng cần có ít nhất một đường xác minh không nhờ artifact tồn dư hay phụ thuộc phát triển đã cài sẵn. Khi nghi cache che lỗi, tạo lượt mới với chính sách cache riêng, không xóa cache dùng chung một cách tùy tiện.

### 3.2. Hai câu hỏi về phụ thuộc, hai nhánh kiểm chứng

- **Nhánh chẩn đoán có kiểm soát:** Giữ cùng Python, OS và bộ phụ thuộc tương thích với cả hai bản để xem thay đổi mã/đóng gói có gây lệch không. Không ép cùng một phiên bản dependency nếu metadata của một bản không cho phép.
- **Nhánh gần triển khai:** Cài bản cũ với bộ phụ thuộc đang dùng, bản mới với bộ phụ thuộc dự kiến triển khai. Nhánh này đo ảnh hưởng của toàn bộ đợt nâng cấp, nhưng nếu có lệch thì chưa thể quy ngay cho mã ứng dụng.

Ghi riêng kết quả hai nhánh. Chỉ dùng nhánh giữ nguyên dependency có thể bỏ sót lỗi do dependency mới; chỉ dùng nhánh thay mọi thứ cùng lúc thì khó tìm nguyên nhân.

## 4. Quy trình kiểm chứng artifact từ nguồn đến runtime

Sơ đồ dưới biểu diễn **quy trình dự kiến**, không mô tả một lượt build/test đã được thực thi:

```mermaid
flowchart TD
    A["Chốt hợp đồng, fixture và ma trận"] --> B["Giữ baseline và nhận diện nguồn ứng viên"]
    B --> C["Build artifact trong môi trường riêng"]
    C --> D["Cài artifact vào runtime cũ và mới"]
    D --> E["Xác nhận launcher, metadata và provenance"]
    E --> F{"Smoke bắt buộc đạt?"}
    F -->|Không| X["Chặn và lưu bằng chứng gốc"]
    F -->|Có| G["Hồi quy từng bản với oracle độc lập"]
    G --> H["So đầu ra cũ và mới theo hợp đồng"]
    H --> I{"Đủ ma trận và giải thích mọi lệch?"}
    I -->|Không| X
    I -->|Có| J["Gắn quyết định với đúng hash artifact"]
```

### 4.1. Chốt đầu vào trước khi tạo bằng chứng

Hồ sơ lượt kiểm chứng tối thiểu cần có:

- Revision nguồn ứng viên, trạng thái nguồn đã chốt, phiên bản dự kiến.
- Artifact chuẩn cũ đã được giữ lại từ lần phát hành trước, cùng hash và nguồn lấy.
- Python đầy đủ phiên bản, OS, kiến trúc, image runner và biến môi trường ảnh hưởng hành vi.
- Phiên bản frontend build, backend build, trình cài đặt và bộ phụ thuộc của từng runtime.
- Phiên bản bộ test, hash fixture, quy tắc chuẩn hóa, ma trận hỗ trợ và tiêu chí chấp nhận.

Không rebuild bản cũ hôm nay rồi gọi nó là artifact người dùng đang chạy: backend hoặc dependency mới có thể làm thay đổi nó. Nếu không còn artifact gốc, ghi rõ “baseline dựng lại” và giới hạn của phép đối chiếu; không nâng mức chắc chắn của kết luận.

### 4.2. Build trong môi trường chuyên dụng

Với `build`, lệnh mặc định tạo sdist rồi tạo wheel từ sdist đã giải nén. Điều này hữu ích để phát hiện thiếu tệp cần cho quá trình build. `--wheel` tạo wheel trực tiếp từ nguồn; dùng đồng thời `--sdist --wheel` không tương đương đường đi mặc định qua sdist. Build isolation mặc định tách phụ thuộc build khỏi môi trường gọi, nhưng không khóa tự động mọi phiên bản hoặc bảo đảm build giống nhau từng byte. [Cách dùng chính thức của build](https://build.pypa.io/en/stable/how-to/basic-usage.html).

Ví dụ tĩnh cho shell POSIX, **không phải tập lệnh đã chạy hoặc sẵn chạy nguyên xi**. `$LAB`, `$SRC_NEW` là các đường dẫn tuyệt đối do người vận hành chọn; mọi thư mục đích phải mới. Tệp `approved-build-tools.txt` là đầu vào quy trình cần chuẩn bị, ghim các công cụ đã được nhóm duyệt, không phải tệp được cung cấp trong bài:

```sh
# MINH HỌA, CHƯA THỰC THI
python3.12 -m venv "$LAB/build-env"
"$LAB/build-env/bin/python" -m pip install -r approved-build-tools.txt
"$LAB/build-env/bin/python" -m build \
  --outdir "$LAB/candidate-dist" "$SRC_NEW"
```

Bộ ghim công cụ frontend không tự khóa các dependency mà backend cài trong môi trường build isolation. Cần quản lý cả yêu cầu build của dự án và ghi lại phiên bản thực sự được phân giải qua nguồn gói đã duyệt. Không thêm `--no-isolation` chỉ để bỏ qua lỗi thiếu dependency: như vậy có thể tái tạo đúng vấn đề lệ thuộc máy phát triển mà ta đang cần phát hiện.

Sau build, giữ nguyên artifact, lập manifest tên tệp/kích thước/SHA-256 và kiểm tra metadata tương ứng với revision. Với ứng dụng Python thuần của ca giả định, wheel có thể mang tên `tong_don-1.9.0rc1-py3-none-any.whl`; không áp tên/tag này cho dự án có native extension. Không lấy `dist/*.whl` từ một thư mục có nhiều phiên bản rồi hy vọng công cụ chọn đúng.

### 4.3. Cài đúng gói trong runtime mới

pip có thể cài trực tiếp từ tệp wheel hoặc sdist cục bộ. Đây là đường đi khác với cài editable từ repository. [Hướng dẫn cài gói trong môi trường ảo của PyPA](https://packaging.python.org/en/latest/guides/installing-using-pip-and-virtual-environments/).

Ví dụ tĩnh tiếp theo dùng bản wheel cụ thể. Nó minh họa đường đi, chưa có tệp thật, chưa áp chính sách khóa dependency của một dự án thật:

```sh
# MINH HỌA, CHƯA THỰC THI
python3.12 -m venv "$LAB/runtime-new"
"$LAB/runtime-new/bin/python" -m pip install \
  "$LAB/candidate-dist/tong_don-1.9.0rc1-py3-none-any.whl"
"$LAB/runtime-new/bin/python" -m pip check
"$LAB/runtime-new/bin/python" -m pip freeze --all
```

Không dùng `--no-deps` để làm cổng cài mới nếu chưa có bước chuẩn bị phụ thuộc được xác minh riêng. Không cài pytest hay backend build vào runtime wheel chỉ để giúp import thành công. Cổng cài đặt thực tế còn phải chỉ định nguồn gói được duyệt, phiên bản công cụ và chính sách dependency; không coi ví dụ trên là cách đạt môi trường khóa hoàn toàn.

`pip check` kiểm tra sự tương thích của các dependency đã khai báo trong metadata. Nó không chứng minh một import bị quên khai báo sẽ hoạt động, cũng không chạy nghiệp vụ. [Tài liệu pip check](https://pip.pypa.io/en/stable/cli/pip_check/).

`pip freeze --all` hữu ích để lưu ảnh chụp các gói đã cài. Nó báo trạng thái hiện có, không tự tính ra lockfile hay chứng minh lần cài sau sẽ tái tạo cùng kết quả. [Tài liệu pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/).

Lặp lại với `runtime-old` và đúng wheel chuẩn cũ. Nếu phát hành sdist, tạo thêm `runtime-sdist` mới và cài **đúng tệp `.tar.gz`**, lưu log build dependency của nhánh này, sau đó kiểm chứng wheel được tạo/cài qua nhánh sdist. Không cài sdist đè lên runtime wheel đã thành công: trạng thái có sẵn có thể che thiếu sót. Việc wheel được build từ sdist vẫn chưa thay thế xác minh cài sdist trên đường cài mà người dùng dự kiến dùng.

### 4.4. Xác nhận đang chạy cái gì

Trước smoke test, xác nhận cả ba tên không bị nhầm:

- Distribution name dùng cho metadata và pip: `tong-don`.
- Import package giả định: `tong_don`.
- Console command: `tong-don`.

Console command được khai báo qua entry point, chẳng hạn `[project.scripts]`. Kiểm tra `python -m tong_don` chỉ có ý nghĩa nếu dự án có hỗ trợ đường gọi đó; nó không thay cho kiểm tra launcher mà người dùng thật dùng. [PyPA về đóng gói công cụ dòng lệnh](https://packaging.python.org/en/latest/guides/creating-command-line-tools/).

Ví dụ tĩnh để quan sát metadata/module từ ngoài checkout:

```sh
# MINH HỌA, CHƯA THỰC THI; work/ là thư mục ngoài source-new/
cd "$LAB/work"
"$LAB/runtime-new/bin/python" -I -c \
  'import importlib.metadata as m, tong_don; print(m.version("tong-don")); print(tong_don.__file__)'
"$LAB/runtime-new/bin/tong-don" --version
```

Với cấu trúc package thường của ca này, đường dẫn `tong_don.__file__` phải nằm trong runtime mới, không phải checkout hay venv khác. Phiên bản metadata và `--version` phải khớp ứng viên. Sự hiện diện đúng số phiên bản vẫn cần đi cùng hash artifact: có thể có hai tệp khác nội dung nhưng cùng version.

Trên Windows, dùng interpreter trong `Scripts/python.exe` và launcher `Scripts/tong-don.exe`, không sao chép nguyên đường dẫn `bin/` của POSIX. Venv tách biệt chưa đủ nếu lệnh thực tế vẫn là `tong-don` tìm thấy từ PATH của bản cũ; dùng đường dẫn tuyệt đối trong harness.

## 5. Smoke test: ngắn, qua đúng cửa vào, có tiêu chí dừng

Smoke test nhằm trả lời nhanh liệu bản cài có đủ sống để chạy tiếp bộ kiểm chứng hay không. Nó phải đi qua CLI đã cài, có timeout và kiểm tra đầu ra tối thiểu. Một import thành công hoặc `--help` thành công chưa đảm bảo nhánh xử lý CSV có đủ dependency.

Bộ smoke cho ca giả định:

| Ca | Điều kiện quan sát | Khi thất bại |
|---|---|---|
| S1. `--version` | Exit 0, đúng version ứng viên | Dừng: có thể nhầm artifact/launcher |
| S2. `--help` | Exit 0, có `--input` và `--output`, không traceback | Dừng: lỗi khởi động hoặc entry point |
| S3. CSV hai dòng chuẩn | Exit 0, tạo JSON, tổng 46.000 VND | Dừng: đường nghiệp vụ tối thiểu hỏng |
| S4. Quantity âm | Exit 2, stderr đúng, không tạo report | Dừng: hợp đồng xử lý lỗi bị phá |

Chạy S3 ở CWD ngoài repository và thư mục không chứa cấu hình người phát triển. Mỗi ca cần thư mục riêng; nếu `report.json` từ ca trước còn tồn tại, một CLI không ghi tệp vẫn có thể khiến test đọc được báo cáo cũ và báo pass sai.

Nếu một nhánh xử lý chỉ được import muộn, thêm một fixture nhỏ đi qua nhánh đó. Smoke không nên biến thành toàn bộ bộ hồi quy; nó giữ vài đường quan trọng đủ để quyết định có đáng chạy phần sau không.

## 6. Kiểm thử hồi quy: giữ hợp đồng, không giữ mọi chi tiết tình cờ

Hồi quy có thể nằm ở mức hàm nghiệp vụ, tích hợp file, hoặc CLI end-to-end. Khi nghiệm thu artifact, phải có các ca đi qua bản đã cài; chỉ unit test trên checkout chưa đủ. Các test mức thấp vẫn có giá trị định vị lỗi, nhưng không được dùng để thay thế cổng artifact.

pytest khuyến nghị `importlib` import mode cho dự án mới để giảm việc thay đổi `sys.path` khi import test. Dù vậy, import mode không tự đảm bảo test dùng wheel. Cần kết hợp CWD ngoài nguồn, không editable install, không cấu hình thêm đường dẫn nguồn và kiểm tra provenance của package. [Thực hành tích hợp của pytest](https://docs.pytest.org/en/stable/explanation/goodpractices.html).

### 6.1. Ma trận hành vi trước khi viết harness

| Nhóm | Fixture minh họa | Oracle hoặc điều kiện cần giữ |
|---|---|---|
| Ca thường | Hai đơn ở mục 2 | 2 đơn, 5 sản phẩm, 46.000 VND |
| Tập rỗng | Chỉ header | 0 đơn, 0 sản phẩm, 0 VND |
| Giá bằng 0 | Một đơn, quantity 2, unit 0 | 1 đơn, 2 sản phẩm, 0 VND |
| Độ chính xác | Quantity 1, unit 9.007.199.254.740.993 | Tổng giữ nguyên số nguyên này, không mất một đồng do float |
| Lỗi nghiệp vụ | Quantity -1 hoặc 0 | Exit 2, không có report mới; thông báo đúng hợp đồng |
| Lỗi định danh | Mã đơn trùng/rỗng | Bị từ chối, không tạo report; chốt nội dung lỗi riêng nếu cần so byte |
| Hành vi file | Input trước và sau | Nội dung input không đổi |
| Mã hóa/đường dẫn | Mã đơn tiếng Việt, thư mục có dấu cách | Kết quả nghiệp vụ như fixture tương ứng |

Con số lớn là dữ liệu biên tổng hợp để phát hiện chuyển đổi qua float, không phải đơn hàng thực tế. Với miền nghiệp vụ có giới hạn số tiền, thay bằng ca biên tại giới hạn đã công bố và kiểm tra quá giới hạn theo hợp đồng.

### 6.2. Harness hồi quy minh họa

Đoạn dưới là **mã kiểm thử minh họa, chưa chạy**, không phải phần triển khai CLI. Nó giả định hai CLI thật đã được cài ở môi trường riêng và controller có pytest. Biến `OLD_CLI`, `NEW_CLI` chứa đường dẫn tuyệt đối tới launcher tương ứng. Bộ mẫu kiểm tra help/version, ba ca dữ liệu hợp lệ và lỗi quantity âm; các hàng còn lại trong ma trận cần test bổ sung trước khi gọi là bộ hồi quy đầy đủ.

Harness này dùng môi trường tiến trình tối thiểu cho POSIX để tránh kéo cấu hình người dùng vào ca học tập. Không lấy nguyên env mẫu này làm cấu hình Windows: Windows cần tập biến nền tảng phù hợp. Nó cũng không phải sandbox hệ điều hành.

```python
# MINH HỌA TĨNH: test_release_contract.py, CHƯA THỰC THI
import json
import os
from pathlib import Path
import subprocess

import pytest

CLI = {
    "old": Path(os.environ["OLD_CLI"]),
    "new": Path(os.environ["NEW_CLI"]),
}
VERSION = {"old": "1.8.4", "new": "1.9.0rc1"}
NORMAL = (
    "order_id,quantity,unit_vnd\n"
    "ĐH-001,2,12500\n"
    "ĐH-002,3,7000\n"
)
FIELDS = {"schema", "currency", "order_count", "item_count", "total_vnd"}


def expected(order_count, item_count, total_vnd):
    return {
        "schema": 1,
        "currency": "VND",
        "order_count": order_count,
        "item_count": item_count,
        "total_vnd": total_vnd,
    }


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        assert key not in obj, f"duplicate JSON key: {key}"
        obj[key] = value
    return obj


def read_report(path):
    data = json.loads(path.read_text(encoding="utf-8"),
                      object_pairs_hook=unique_keys)
    assert type(data) is dict
    assert set(data) == FIELDS
    assert type(data["currency"]) is str
    assert data["currency"] == "VND"
    for key in FIELDS - {"currency"}:
        assert type(data[key]) is int, (key, data[key])
        assert data[key] >= 0
    assert data["schema"] == 1
    return data


def invoke(label, work, *args):
    exe = CLI[label]
    assert exe.is_absolute() and exe.is_file(), exe
    work.mkdir(parents=True, exist_ok=True)
    home = work / "home"
    home.mkdir(exist_ok=True)
    env = {
        "PATH": f"{exe.parent}:/usr/bin:/bin",
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "PYTHONNOUSERSITE": "1",
        "PYTHONUTF8": "1",
        "TZ": "UTC",
    }
    return subprocess.run(
        [str(exe), *args],
        cwd=work,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        timeout=10,
        check=False,
        shell=False,
    )


def run_valid(label, work, csv_text):
    work.mkdir(parents=True)
    source = work / "orders.csv"
    source.write_text(csv_text, encoding="utf-8")
    before = source.read_bytes()
    output = work / "report.json"
    assert not output.exists()
    result = invoke(label, work, "--input", "orders.csv",
                    "--output", "report.json")
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert result.stdout == "WROTE report.json\n"
    assert result.stderr == ""
    assert source.read_bytes() == before
    assert output.is_file()
    return read_report(output)


@pytest.mark.parametrize("label", ["old", "new"])
def test_smoke_metadata(label, tmp_path):
    version = invoke(label, tmp_path / "version", "--version")
    assert version.returncode == 0
    assert version.stdout == f"tong-don {VERSION[label]}\n"
    assert version.stderr == ""
    help_result = invoke(label, tmp_path / "help", "--help")
    assert help_result.returncode == 0
    assert "--input" in help_result.stdout
    assert "--output" in help_result.stdout
    assert help_result.stderr == ""


@pytest.mark.parametrize("label", ["old", "new"])
@pytest.mark.parametrize("csv_text, oracle", [
    (NORMAL, expected(2, 5, 46000)),
    ("order_id,quantity,unit_vnd\n", expected(0, 0, 0)),
    ("order_id,quantity,unit_vnd\nBIG,1,9007199254740993\n",
     expected(1, 1, 9007199254740993)),
])
def test_regression_valid(label, csv_text, oracle, tmp_path):
    actual = run_valid(label, tmp_path / "case", csv_text)
    assert actual == oracle


@pytest.mark.parametrize("label", ["old", "new"])
def test_negative_quantity(label, tmp_path):
    source = tmp_path / "orders.csv"
    source.write_text(
        "order_id,quantity,unit_vnd\nBAD,-1,7000\n", encoding="utf-8")
    before = source.read_bytes()
    result = invoke(label, tmp_path, "--input", "orders.csv",
                    "--output", "report.json")
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr == "error: quantity must be positive\n"
    assert not (tmp_path / "report.json").exists()
    assert source.read_bytes() == before


def test_old_new_equivalence(tmp_path):
    old = run_valid("old", tmp_path / "old", NORMAL)
    new = run_valid("new", tmp_path / "new", NORMAL)
    assert old == expected(2, 5, 46000)
    assert new == expected(2, 5, 46000)
    assert old == new
```

Một số lựa chọn quan trọng trong mẫu:

- Dùng launcher tuyệt đối và danh sách đối số, không ghép chuỗi shell.
- Thu riêng stdout/stderr, kiểm tra exit code thay vì chỉ tìm chữ “success”.
- `check=False` để kiểm thử cả exit code lỗi được mong đợi. Timeout hoặc lỗi không khởi chạy được tiến trình làm ca test thất bại, không biến thành đầu ra rỗng được chấp nhận.
- `stdin=DEVNULL` tránh CLI vô tình chờ nhập liệu tương tác trong luồng xử lý file.
- Mỗi lượt dữ liệu có thư mục mới; so input bằng byte để phát hiện sửa tệp ngoài hợp đồng.
- Kiểm tra `type(value) is int` nhằm không chấp nhận `true` như số 1 trong Python; từ chối thiếu/thừa khóa và khóa JSON lặp.

Các tham số thu đầu ra, mã trả về, môi trường, CWD và timeout của `subprocess.run` được mô tả trong tài liệu Python. Mẫu dùng chúng để quan sát một tiến trình CLI ngắn, không phải mẫu quản lý cây tiến trình nền hay thu log khối lượng lớn. [Tài liệu subprocess](https://docs.python.org/3.12/library/subprocess.html).

Controller có thể gọi bộ mẫu từ ngoài checkout theo cách minh họa sau, khi file test và controller thật đã được chuẩn bị:

```sh
# MINH HỌA, CHƯA THỰC THI; không phải kết quả test
cd "$LAB/work"
OLD_CLI="$LAB/runtime-old/bin/tong-don" \
NEW_CLI="$LAB/runtime-new/bin/tong-don" \
"$LAB/controller/bin/python" -m pytest \
  --import-mode=importlib "$LAB/contract-tests/test_release_contract.py"
```

Mẫu khai báo số phiên bản trong hợp đồng test nên thay bản ứng viên phải cập nhật kỳ vọng phiên bản có review. Không tự đọc `--version` rồi dùng chính giá trị đó làm expected; làm vậy sẽ vô hiệu hóa kiểm tra đang chạy đúng bản.

## 7. So sánh đầu ra cũ/mới mà không xóa mất lỗi

### 7.1. Ba kiểu so sánh cần chọn có chủ đích

| Kiểu | Dùng khi | Không nên áp dụng máy móc |
|---|---|---|
| So byte | Tệp là giao diện chính xác về định dạng, ví dụ bản xuất có hợp đồng xuống dòng/cột | JSON chỉ cam kết cấu trúc, không cam kết khoảng trắng |
| So ngữ nghĩa | JSON có schema và kiểu dữ liệu xác định | Không được ép số thành chuỗi, bỏ khóa mới hoặc loại bỏ lỗi parse |
| So trong dung sai | Miền có sai số số thực được quy định rõ | Tổng tiền nguyên VND của ca này phải bằng chính xác |

Trong bài, parse JSON loại bỏ khác biệt thứ tự khóa/khoảng trắng nhưng giữ nguyên khóa, giá trị và kiểu. Không sắp xếp mọi mảng: nếu vị trí phần tử là một phần hợp đồng, thao tác đó sẽ che lỗi thứ tự. Không dùng `round()` cho tổng tiền để làm hai kết quả bằng nhau.

### 7.2. Kiểm soát yếu tố không tất định

Trước khi thêm bước chuẩn hóa, ưu tiên làm dữ liệu xác định:

1. Cùng bộ input bất biến cho hai bản, nhưng mỗi bản có bản sao làm việc riêng.
2. Chỉ định cấu hình, locale, timezone và encoding nếu ứng dụng có phụ thuộc chúng.
3. Tiêm đồng hồ/seed cố định qua giao diện kiểm thử được thiết kế sẵn nếu nghiệp vụ cần thời gian/ngẫu nhiên.
4. Giữ tác vụ nền/nguồn ngoài khỏi ca CLI cục bộ này; nếu bổ sung vào dự án thật, dùng môi trường tích hợp được sở hữu và hợp đồng riêng.

Nếu báo cáo thật có `generated_at`, chỉ được bỏ qua trường đó khi hợp đồng xác nhận giá trị cụ thể không thuộc tương thích; vẫn kiểm tra trường tồn tại, đúng định dạng, múi giờ và quan hệ thời gian cần thiết. Bộ chuẩn hóa phải có phiên bản, có test cho chính nó và danh sách trường được phép thay đổi. Bỏ mọi trường không biết là cách che lỗi thay đổi schema.

### 7.3. Bản cũ là đường chuẩn, không phải chân lý tuyệt đối

Mỗi ca cần phân loại kết quả so với cả oracle:

| Bản cũ | Bản mới | So với oracle | Quyết định ban đầu |
|---|---|---|---|
| 46.000 | 46.000 | Cả hai đúng | Tương thích cho ca này |
| 46.000 | 45.000 | Bản mới sai | Chặn, điều tra hồi quy |
| 45.000 | 45.000 | Cả hai sai | Chặn hoặc xử lý lỗi đã biết theo chính sách, không gọi pass |
| 45.000 | 46.000 | Chỉ bản mới đúng | Có thể là sửa lỗi có chủ đích, cần hồ sơ duyệt thay đổi |
| Không chạy được | 46.000 | Thiếu baseline hợp lệ | So oracle được, chưa kết luận tương đương cũ/mới |

Các giá trị trong bảng là tình huống tổng hợp độc lập, không phải kết quả của harness.

Thay đổi có chủ đích phải có: ca tái hiện, quy tắc cũ/mới, lý do, người chịu trách nhiệm duyệt và ảnh hưởng tới người dùng. Ví dụ `--version` đổi là khác biệt đã định nghĩa ngay từ đầu. Đổi tên trường `total_vnd` không được hợp thức hóa bằng cách cho normalizer đổi tên lại nếu người nhận JSON chưa chấp nhận thay đổi giao diện.

## 8. Ma trận môi trường và cổng chấp nhận

Đối với ca giả định, ma trận tối thiểu gồm Python 3.11/3.12 trên Linux/Windows, mỗi ô dùng runner tương ứng và môi trường mới. Trên mỗi ô cần xác nhận cài wheel, metadata, smoke, hồi quy và so cũ/mới. Nếu dự án phân phối sdist, bổ sung nhánh cài sdist trên các môi trường đã cam kết hỗ trợ. Cần thiết kế harness Windows tương ứng thay vì gọi nguyên bản POSIX ở mục 6.

Không suy rộng “Linux/Python 3.12 pass” thành hỗ trợ Windows/Python 3.11. Với extension native, còn phải xét ABI, kiến trúc và nền tảng wheel; `py3-none-any` của ví dụ Python thuần không phải bằng chứng cho gói native.

Cổng chấp nhận nên được định nghĩa trước khi xem kết quả:

1. Đủ nhận diện nguồn, công cụ, artifact và bộ môi trường mục tiêu.
2. Build/cài mới thành công bằng đường đi phân phối dự kiến.
3. Không phụ thuộc nguồn checkout, user site hay công cụ phát triển để khởi động.
4. Tất cả smoke bắt buộc pass.
5. Hồi quy nghiệp vụ và side effect bắt buộc pass; ca không thu thập được, timeout, skip ngoài dự kiến là chưa đủ bằng chứng.
6. Mọi khác biệt cũ/mới đã được giải thích và duyệt; oracle vẫn độc lập.
7. Đủ kết quả cho ma trận đã công bố; ô chưa chạy là `NOT_RUN`, không phải `PASS`.
8. Artifact định phát hành chính là artifact đã qua các cổng, được đối chiếu bằng hash.

Không sửa fixture/expected ngay khi ứng viên thất bại chỉ để làm test xanh. Trước hết xác định hợp đồng thay đổi hay implementation sai. Nếu thay hợp đồng, review thay đổi và bổ sung bằng chứng tương ứng; nếu sửa mã, tạo artifact/lượt kiểm chứng mới. Đừng tiếp tục dùng hồ sơ pass của artifact trước.

## 9. Lưu bằng chứng và điều tra lệch kết quả

### 9.1. Hồ sơ có thể kiểm tra lại

Mỗi ca nên lưu ID, đầu vào hoặc hash đầu vào, đường dẫn executable, nhãn môi trường, đối số, CWD, exit code, stdout/stderr nguyên gốc, báo cáo đầu ra, kết quả chuẩn hóa và diff. Không chỉ lưu bản đã chuẩn hóa, vì có thể cần điều tra chính bước chuẩn hóa.

Báo cáo sau là **bằng chứng tổng hợp để minh họa cấu trúc, không phải log đã chạy**:

```text
EVIDENCE_KIND: SYNTHETIC_EXAMPLE_NOT_EXECUTED
candidate_version: 1.9.0rc1
candidate_sha256: <sha256 cần đo từ artifact thật, chưa có>
baseline_version: 1.8.4
baseline_sha256: <sha256 cần đo từ artifact thật, chưa có>
environment: linux / python-3.12.x (nhãn minh họa)
case: normal-two-orders
expected: order_count=2 item_count=5 total_vnd=46000
hypothetical_old: exit=0 total_vnd=46000
hypothetical_new: exit=0 total_vnd=46000
illustrative_interpretation: tương thích riêng ca này nếu đã quan sát thật
actual_execution_status: NOT_RUN
release_decision: NOT_ASSESSED
```

Không điền một chuỗi hash tùy ý trông như thật, không tự dựng số lượng test pass và không biến bảng tổng hợp thành bằng chứng thực thi. Khi áp dụng thật, phiên bản Python phải đầy đủ số patch, đường dẫn log có thật và kết quả phải truy ngược được tới artifact đã đo.

### 9.2. Phân loại trước khi sửa

| Dấu hiệu | Giả thuyết cần kiểm tra đầu tiên | Bằng chứng nên xem |
|---|---|---|
| Trong checkout chạy, ngoài checkout hỏng | Thiếu file/package trong artifact, phụ thuộc đường dẫn tương đối | Nội dung wheel/sdist, đường dẫn module, CWD |
| `--help` pass, xử lý CSV lỗi import | Dependency import muộn bị thiếu | Metadata yêu cầu runtime, traceback nguyên gốc |
| Tổng lệch nhưng schema đúng | Chuyển kiểu số, quy tắc nghiệp vụ hoặc dependency thay đổi | Fixture tối giản, oracle tính tay, phiên bản dependency |
| Chưa chạy CLI mà đã đọc được report | Test đang dùng chung file đầu ra hoặc state | Thư mục ca, thời điểm tạo file, bản sao input |
| CLI in version cũ | PATH/launcher sai hoặc metadata sai | Đường dẫn executable, metadata và hash gói đã cài |
| Wheel pass, sdist fail | Thiếu file build hoặc yêu cầu build chưa khai báo | Log build isolation và nội dung sdist |
| Chỉ một OS fail | Encoding, newline, đường dẫn hoặc dependency nền tảng | Log đúng runner, fixture có dấu cách/Unicode |

Đây là hướng điều tra, không phải kết luận tự động. Ví dụ lỗi phân giải dependency có thể do nguồn gói tạm thời không truy cập được; nó vẫn khiến cổng cài đặt chưa được kiểm chứng, nhưng chưa đủ để kết luận logic tính tổng sai. Giữ nguyên log ban đầu và ghi lý do nếu thử lại. Một lượt pass sau retry không được làm mất dấu lỗi không ổn định.

## Lỗi thường gặp và cách sửa

Các tình huống sau là lỗi thiết kế quy trình có thể nhận diện trên giấy; không cần tạo môi trường hay chạy thử để làm rõ chúng.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chạy unit test sau `pip install -e .` rồi nghiệm thu wheel | Mã được lấy từ checkout, nên file thiếu trong wheel không lộ ra | Sai: chạy trong nguồn. Đúng: cài đường dẫn wheel cụ thể vào runtime mới, chạy ngoài checkout và lưu `tong_don.__file__` để xác nhận nguồn import |
| Cài pytest vào runtime để hết lỗi import CSV | Dependency của công cụ test có thể bù cho khai báo runtime thiếu, tạo pass giả | Giữ pytest ở controller; để runtime chỉ có artifact và dependency runtime; sửa metadata ứng dụng khi xác nhận thiếu, rồi tạo artifact/lượt kiểm chứng mới |
| Hai bản cùng trả 45.000 nên đánh dấu ca chuẩn là pass | So cũ/mới không phát hiện lỗi chung của baseline và ứng viên | So từng bản với oracle tính tay 46.000 trước khi kết luận tương đương; ghi cả hai sai và giữ diff/báo cáo gốc |
| Ép `"46000"` thành `46000`, hoặc làm tròn tổng để diff rỗng | Chuẩn hóa đã xóa lỗi schema/độ chính xác thay vì bỏ khác biệt trình bày | Kiểm đúng khóa và kiểu trước; chỉ bỏ thứ tự khóa/khoảng trắng JSON theo hợp đồng; tổng VND phải bằng số nguyên chính xác |
| CLI không ghi gì nhưng test vẫn đọc được `report.json` hợp lệ | Tệp của ca trước còn trong CWD, che lỗi ghi đầu ra | Tạo thư mục riêng từng ca/bản, xác nhận output chưa tồn tại trước khi gọi và có sau khi thành công; ca lỗi phải không có output mới |
| Ghi toàn ma trận pass từ một ô Linux/Python 3.12 hoặc từ ca timeout | Thiếu bằng chứng bị gộp thành đạt, che lỗi nền tảng hoặc treo tiến trình | Lập trạng thái từng ô; ô chưa chạy ghi `NOT_RUN`, timeout giữ lỗi và log; chặn kết luận toàn ma trận khi còn ô bắt buộc chưa đạt |

## Bài thực hành

Chỉ thiết kế trên giấy từ dữ kiện tổng hợp. Không chạy CLI, build, cài gói hay bộ test; mọi kết quả viết ra phải gắn nhãn **kỳ vọng**, không giả làm log thực thi. Các bài độc lập và tăng từ tính oracle đến biên, đối chiếu và tổng hợp cổng chấp nhận.

1. **Kiểm tra oracle:** Fixture có `ĐH-001,2,12500` và `ĐH-002,3,7000`, header đúng mục 2.1. Hai bản cùng xuất `total_vnd: 45000`; người kiểm thử ghi “không hồi quy”. Hãy sửa kết luận, đưa phép tính xác nhận và ghi ba giá trị `order_count`, `item_count`, `total_vnd` kỳ vọng.
2. **Phát hiện đổi kiểu:** Bản cũ có `total_vnd` là số `46000`; bản mới là chuỗi `"46000"`; bốn trường còn lại đúng hợp đồng. Có được chuẩn hóa cả hai thành chuỗi rồi so không? Đầu ra cần có: quyết định đạt/chặn, trường vi phạm, quy tắc kiểm kiểu và lý do không áp bước ép kiểu.
3. **Thiết kế ca biên:** Hai fixture độc lập, mỗi fixture có header đúng và một dòng, lần lượt `BAD,0,7000` và `ZERO,2,0`. Trong mỗi ca, input nằm ở `orders.csv`, output `report.json` chưa tồn tại. Thiết kế ca cho `quantity=0` và ca giá bằng 0: ghi đầu vào, exit code, stderr/stdout kỳ vọng, input sau xử lý và báo cáo có được tạo hay không; nếu có, viết đủ năm trường JSON. Chỉ dùng các quy tắc đã chốt.
4. **Tách khác biệt hợp lệ:** Cho hai JSON đủ năm trường và cùng giá trị oracle ở mục 2.2 nhưng thứ tự khóa đảo nhau; `--version` cũ là `tong-don 1.8.4\n`, mới là `tong-don 1.9.0rc1\n`. Bản mới chỉ khác thứ tự khóa JSON và version như trên. Hai khác biệt này cần xử lý thế nào? Viết hai quy tắc đối chiếu riêng và một kiểm tra không được bỏ để tránh chấp nhận nhầm bản.
5. **Thiết kế môi trường:** Nhóm chỉ chạy unit test trong checkout đã có editable install. `--help` pass nhưng chưa có kiểm chứng đọc CSV qua wheel. Hãy nêu ba khoảng trống bằng chứng và thay đổi cách bố trí môi trường để kiểm tra artifact. Đầu ra là sơ đồ bằng chữ phân vai build/runtime/controller, CWD dự kiến và danh sách bốn bằng chứng cần thu trước khi ghi đạt.
6. **Tổng hợp ma trận:** Hồ sơ giả định ghi wheel mới pass trên Linux/Python 3.12; Windows/Python 3.11, Linux/Python 3.11 và Windows/Python 3.12 đều chưa được kiểm tra. Viết bảng bốn ô và một dòng trạng thái chính xác, không nói quá bằng chứng. Nêu hai thông tin nhận diện artifact/môi trường phải bổ sung nếu hồ sơ chỉ ghi version ứng viên mà không có hash, OS/Python patch đầy đủ.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Chỉ chứng minh hai đầu ra bằng nhau, không chứng minh đúng. Oracle là `25.000 + 21.000 = 46.000` VND; kỳ vọng `order_count=2`, `item_count=5`, `total_vnd=46000`. Cả hai bản sai và cần xử lý lỗi baseline thay vì gọi ca này pass, vì oracle độc lập có ưu tiên hơn sự trùng nhau giữa hai lỗi.
2. Chặn ca này: `total_vnd` vi phạm kiểu số nguyên. Quy tắc trong harness là `type(data["total_vnd"]) is int`, không ép chuỗi về số và không coi `bool` là số hợp lệ. Chuẩn hóa kiểu sẽ che thay đổi giao diện; kiểm tra schema phải thất bại dù chữ số trông giống nhau.
3. Quantity 0 bị từ chối như số âm: input `BAD,0,7000`, exit 2, stdout rỗng, stderr `error: quantity must be positive\n`, không có report mới. Với input `ZERO,2,0`, exit 0, stderr rỗng, stdout `WROTE report.json\n`; JSON kỳ vọng là `{"schema":1,"currency":"VND","order_count":1,"item_count":2,"total_vnd":0}`. Cả hai input phải giữ nguyên byte, vì hợp đồng cho phép giá bằng 0 nhưng không cho quantity bằng 0.
4. Thứ tự khóa không thuộc hợp đồng JSON nên so đối tượng đã kiểm schema, kiểu và giá trị oracle. Version được kiểm bằng expected riêng của từng bản, không bắt hai chuỗi version bằng nhau và cũng không bỏ hẳn kiểm tra version. Phải giữ kiểm tra launcher/metadata/provenance gắn với artifact, vì JSON đúng không chứng minh đã gọi đúng bản mới.
5. Các khoảng trống gồm provenance import, tính đầy đủ wheel và phụ thuộc runtime. Sơ đồ kỳ vọng: `nguồn đã chốt → build-env → wheel cụ thể → runtime-old/runtime-new`; `controller chứa pytest → gọi launcher tuyệt đối ở runtime → work ngoài checkout`. Bốn bằng chứng cần thu là: nhận diện/hash wheel; log cài và bộ dependency; metadata/module path/launcher đúng; kết quả smoke CSV so oracle kèm exit/stdout/stderr và input không đổi. Help không đi qua đường đọc CSV nên không thay smoke nghiệp vụ; trong bài thiết kế này mọi bằng chứng vẫn chưa được thu.
6. Bảng của hồ sơ giả định: Linux/3.11 `NOT_RUN`, Linux/3.12 `PASS theo dữ kiện đề`, Windows/3.11 `NOT_RUN`, Windows/3.12 `NOT_RUN`. Câu mẫu: “Đã có bằng chứng cho wheel trên Linux/Python 3.12 theo hồ sơ giả định; ba ô còn lại là NOT_RUN, chưa đủ điều kiện chấp nhận toàn ma trận.” Cần bổ sung hash/tên artifact chính xác và nhận diện môi trường gồm OS, kiến trúc, Python đủ patch. Không mở rộng một kết quả thành toàn bộ hỗ trợ và không biến dữ kiện giả định thành trạng thái thực thi của bài học.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `pip check` thành công vẫn có thể đi cùng lỗi import chỉ xuất hiện khi đọc CSV?
2. `pip freeze --all` ghi trạng thái môi trường khác gì một cơ chế khóa phụ thuộc để tái tạo lần cài sau?
3. Wheel được build từ sdist đã đủ để bỏ nhánh cài sdist khi dự án vẫn phát hành sdist chưa? Vì sao?
4. Hai lần build cùng commit có cùng version nhưng khác SHA-256 thì có thể kết luận bản mới sai nghiệp vụ ngay không?
5. Vì sao timeout trong harness phải giữ thành lỗi thay vì đổi stdout/stderr thành rỗng rồi tiếp tục so sánh?
6. Điều gì xảy ra nếu ép hai bản dùng cùng dependency dù metadata của baseline không cho phép phiên bản đó?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `pip check` chỉ xét tính tương thích các yêu cầu đã khai báo. Một thư viện được import muộn mà bị quên khai báo có thể không xuất hiện trong kiểm tra metadata, nên phải có smoke CSV đi qua nhánh đó trong runtime sạch.
2. Freeze ghi các gói đang có, không tự giải bài toán phân giải hay khóa nguồn và tập artifact cho mọi nền tảng. Muốn dựng lại cần chính sách khóa/nguồn gói phù hợp và ghi phiên bản công cụ; không lấy snapshot làm bảo đảm tái lập tự động.
3. Chưa đủ. Build wheel từ sdist kiểm được một đường build, còn người cài sdist có thể gặp môi trường và phân giải build dependency khác. Nhánh cài sdist mới phải được kiểm riêng để phản ánh đúng đường phân phối đã cam kết.
4. Không. Khác hash cho biết byte khác nhau, đòi hỏi nhận diện và điều tra nguồn khác biệt; nó chưa chỉ ra hành vi sai. Ngược lại, cùng version cũng không cho phép thay tệp trong hồ sơ pass mà không kiểm chứng lại artifact mới.
5. Timeout nghĩa là chưa có một lần kết thúc hợp lệ với exit code và đầu ra theo hợp đồng. Xóa lỗi sẽ biến tiến trình treo thành dữ liệu “rỗng hợp lệ”, mất nguyên nhân và có thể cho qua cổng sai; phải lưu lỗi/đầu ra thu được để điều tra.
6. Môi trường đó không còn là baseline hợp lệ theo metadata. Kết quả hỏng có thể do cấu hình bị ép chứ không do thay đổi mã; chỉ dùng bộ dependency chung tương thích cho nhánh chẩn đoán, hoặc ghi rõ hai bộ triển khai khác nhau và giới hạn quy nguyên nhân.

</details>

## Checklist trước khi xuất bản

Checklist này dùng để rà soát **thiết kế và hồ sơ kỳ vọng của bài học**, không xác nhận một bản phát hành thật đã qua test.

- [ ] Ghi rõ baseline/ứng viên, phạm vi Linux/Windows và Python 3.11/3.12; không suy thêm tổ hợp hỗ trợ.
- [ ] Phân tách build-env, từng runtime và controller; CWD của CLI ngoài checkout, không editable install.
- [ ] Mô tả nhận diện artifact bằng tên/hash và phiên bản công cụ; giá trị chưa đo không được giả làm hash thật.
- [ ] Có xác nhận launcher tuyệt đối, metadata và module path thuộc runtime tương ứng, gồm khác biệt đường dẫn Windows/POSIX.
- [ ] Smoke dự kiến phủ help, version, ca CSV chuẩn và lỗi quantity; mỗi ca có tiêu chí dừng, exit code và đầu ra.
- [ ] Oracle chuẩn ghi đúng 2 đơn, 5 sản phẩm, 46.000 VND, độc lập với đầu ra baseline/ứng viên.
- [ ] Hồi quy có tập rỗng, giá 0, quantity không dương và số nguyên lớn; kiểm tra input không đổi và output không tồn dư.
- [ ] Quy tắc so JSON giữ đúng năm trường và kiểu số nguyên; không ép kiểu, làm tròn hay bỏ khóa lạ để che diff.
- [ ] Có trạng thái riêng từng ô ma trận, nhánh sdist nếu phân phối; ô chưa chạy/thiếu bằng chứng không được gọi `PASS`.
- [ ] Báo cáo giữ stdout/stderr, exit code, fixture và diff gốc; mọi kết quả trong bài gắn nhãn kỳ vọng/tổng hợp, thực thi là `NOT_RUN` và quyết định là `NOT_ASSESSED`.

## Kết luận

Kiểm chứng hiện đại hóa dự án Python cần đi qua đúng sản phẩm được phân phối. Tạo môi trường mới, cài artifact cụ thể, xác nhận provenance, chạy smoke qua cửa vào người dùng, kiểm tra hợp đồng hồi quy rồi so cũ/mới bằng quy tắc minh bạch. Giữ oracle độc lập và mọi khác biệt có giải thích. Kết quả cuối cùng phải gắn với đúng artifact và ma trận đã kiểm chứng, không chỉ với một màn hình test xanh trên máy phát triển.

## Tài liệu tham khảo

- [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html) — Tra phạm vi cô lập của môi trường ảo, cách tạo môi trường và lý do nên tạo lại thay vì sao chép venv.
- [PyPA build: Basic usage](https://build.pypa.io/en/stable/how-to/basic-usage.html) — Tra đường build mặc định qua sdist, build wheel trực tiếp và các lựa chọn isolation để đọc đúng bằng chứng đóng gói.
- [pip: pip check](https://pip.pypa.io/en/stable/cli/pip_check/) — Tra điều kiện kiểm tra dependency đã khai báo và ý nghĩa kết quả, không nhầm với kiểm thử nghiệp vụ.
- [pytest: Good Integration Practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html) — Tra bố trí test/import mode để hạn chế nhầm mã nguồn với package được cài.
- [Python 3.12: subprocess](https://docs.python.org/3.12/library/subprocess.html) — Tra `run`, môi trường, CWD, thu stdout/stderr, mã trả về và timeout của harness CLI minh họa.
