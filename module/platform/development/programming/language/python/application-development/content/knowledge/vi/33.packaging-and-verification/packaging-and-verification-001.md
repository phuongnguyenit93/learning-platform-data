# Chọn wheel, source distribution hoặc gói ứng dụng theo cách cài đặt và phân phối đã thống nhất

> **Trọng tâm bài học:** Chọn wheel, sdist hoặc gói ứng dụng từ người nhận, môi trường đích và trách nhiệm build đã thống nhất, không từ đuôi file thuận tiện nhất. **Nguyên tắc cốt lõi:** Tách quyết định định dạng khỏi kết luận nghiệm thu; metadata, tag và thiết kế ngoại tuyến chưa thay thế bằng chứng kiểm chứng hiện vật trên môi trường được phép.

## Mục tiêu học tập

- Chọn một loại hiện vật chính dựa trên điều kiện cài đặt và phân phối đã chốt.
- Phân công trách nhiệm cung cấp Python, phụ thuộc, bước build và cấu hình cho từng loại hiện vật.
- Đối chiếu tag wheel, `Requires-Python`, điểm vào và tài nguyên với hợp đồng phân phối.
- Thiết kế tiêu chí kiểm tra tĩnh và kế hoạch nghiệm thu riêng, phân biệt chúng với bằng chứng ứng dụng đã chạy đúng.
- Xử lý trường hợp thiếu wheel tương thích, thiếu đầu vào build hoặc người nhận không quản lý Python mà không tự ý đổi thỏa thuận.

## Bắt đầu từ người nhận và cách vận hành

Một ứng dụng Python đã chạy được trong thư mục phát triển chưa phải là một sản phẩm có thể bàn giao. Người nhận có thể có sẵn Python trong môi trường được quản lý, có thể cần tự biên dịch từ mã nguồn, hoặc chỉ được phép mở một ứng dụng trên máy trạm. Ba cách tiếp nhận này dẫn đến ba loại hiện vật khác nhau: **wheel**, **source distribution (sdist)** và **gói ứng dụng**.

Quyết định đúng không bắt đầu bằng câu hỏi “công cụ đóng gói nào tiện nhất?”, mà bằng một thỏa thuận cụ thể:

> Ai nhận ứng dụng, họ được phép cài gì, ai cung cấp môi trường chạy, và bằng chứng nào cho thấy hiện vật bàn giao dùng được trong môi trường đó?

Trong phát triển ứng dụng Python, quyết định này ảnh hưởng đến công cụ dòng lệnh, dịch vụ web, tác vụ nền, truy cập cơ sở dữ liệu, kiểm thử và phát hành. Tuy nhiên, định dạng phân phối không tự giải quyết các vấn đề vận hành như quản lý cấu hình, vòng đời tiến trình, bí mật hay di trú cơ sở dữ liệu.

Bài dùng một ví dụ nội bộ, thuộc quyền sở hữu của nhóm, xử lý dữ liệu giả lập hoàn toàn ngoại tuyến. Các cây thư mục, metadata và kết quả bên dưới là **minh họa thiết kế**, không phải bằng chứng đã build, cài đặt hay chạy. Không cần cài gói, truy cập kho gói hoặc phát hành hiện vật để làm các bài tập trong bài.

## Một thỏa thuận phân phối phải đủ cụ thể

Trước khi chọn định dạng, hãy ghi câu trả lời cho các câu hỏi sau. Nếu còn thiếu một điều kiện quyết định, ghi rõ điều kiện chưa chốt thay vì mặc định máy người nhận giống máy lập trình viên.

| Nội dung cần chốt | Câu hỏi cần trả lời | Tác động đến lựa chọn |
|---|---|---|
| Người nhận | Lập trình viên, nhóm vận hành hay người dùng nghiệp vụ? | Quyết định mức độ tự quản lý môi trường có thể yêu cầu |
| Giao diện | CLI, giao diện đồ họa, dịch vụ WSGI/ASGI hay worker? | Quyết định điểm vào và cách khởi động; chưa đủ để chọn định dạng |
| Môi trường đích | Phiên bản Python, hệ điều hành, kiến trúc và thư viện hệ thống nào được hỗ trợ? | Xác định ma trận tương thích và số biến thể hiện vật |
| Quyền cài đặt | Có được tạo môi trường ảo, cài wheel hoặc dùng trình cài đặt ứng dụng không? | Loại bỏ các phương án không được phép |
| Kết nối | Máy đích có được truy cập mạng hay chỉ nhận một bộ file đã duyệt? | Phải chuẩn bị đủ đầu vào, không trông chờ tải phụ thuộc lúc cài |
| Trách nhiệm build | Nhóm phát hành build trước hay người nhận tự build? | Phân biệt wheel và sdist |
| Python runtime | Python do máy đích cung cấp hay do nhóm phát hành mang theo? | Phân biệt phân phối package và nhiều kiểu gói ứng dụng |
| Phụ thuộc | Có extension native, trình điều khiển hoặc tài nguyên dữ liệu không? | Có thể làm mất tính dùng chung giữa các nền tảng |
| Cập nhật | Ai nâng phiên bản, lưu bản cũ và khôi phục khi có lỗi? | Quyết định cơ chế bàn giao và nghiệm thu |
| Phạm vi phân phối | Nội bộ qua kênh đã duyệt hay một kênh công khai riêng? | Định dạng file không đồng nghĩa với quyền công bố |

Một hợp đồng tốt có thể viết như sau:

> Nhóm vận hành nhận wheel qua thư mục bàn giao nội bộ. Máy đích có Python 3.11 hoặc 3.12 và môi trường ảo riêng. Bản phát hành không cần truy cập mạng, không build trên máy đích. Chỉ hỗ trợ Windows x86_64 và Linux x86_64 trong danh mục máy đã được xác nhận. Người vận hành cung cấp đường dẫn file đầu vào, không có cấu hình bí mật đi kèm.

Ở đây, phiên bản hệ điều hành và bản vá cụ thể vẫn phải được ghi vào hồ sơ môi trường thực tế trước khi nghiệm thu chạy. Những từ rộng như “Windows” hoặc “Linux” chưa đủ để tuyên bố hỗ trợ mọi biến thể.

## Phân biệt ba loại hiện vật

### Wheel: package được build sẵn cho môi trường Python

Wheel thường có phần mở rộng `.whl`. Nó là định dạng phân phối đã build, có cấu trúc chuẩn để công cụ cài đặt đặt module, tài nguyên và metadata vào môi trường Python đích. Wheel dùng cho cả thư viện lẫn ứng dụng có điểm vào CLI.

Wheel có các đặc điểm quan trọng:

- Với wheel tương thích đã có sẵn, công cụ cài đặt không phải gọi backend để build chính package đó trên máy đích.
- Máy đích thông thường vẫn cần Python tương thích. Wheel không phải file thực thi tự chứa interpreter.
- Các phụ thuộc khai báo trong metadata không tự được nhét vào wheel của ứng dụng. Một bộ cài ngoại tuyến phải chuẩn bị chúng riêng, nếu có.
- Wheel có thể chứa mã Python thuần hoặc extension đã biên dịch. Không phải wheel nào cũng chạy được trên mọi hệ điều hành và mọi Python.
- Wheel có thể chứa mã nguồn `.py` đọc được. Chọn wheel không phải là một biện pháp giữ kín thuật toán.

Ví dụ tên wheel minh họa:

```text
ban_giao_csv-1.2.0-py3-none-any.whl
```

Ba phần cuối là các tag tương thích:

| Thành phần | Giá trị trong ví dụ | Ý nghĩa |
|---|---|---|
| Python tag | `py3` | Dành cho Python 3 theo tag của wheel |
| ABI tag | `none` | Không đòi hỏi một Python ABI đặc thù trong tag này |
| Platform tag | `any` | Wheel không khai báo ràng buộc nền tảng cụ thể qua tag |

Tên này **không** chứng minh ứng dụng hỗ trợ mọi Python 3. Metadata `Requires-Python` có thể giới hạn phiên bản hẹp hơn, và mã ứng dụng có thể dùng API hoặc đường dẫn chỉ có ở một hệ điều hành. Tag là thông tin để chọn hiện vật, còn phạm vi hỗ trợ phải khớp với mã, metadata và kết quả kiểm chứng.

Wheel chứa extension native có thể mang tag gắn với interpreter, ABI và nền tảng, chẳng hạn nhóm tag dành cho CPython trên Windows hoặc Linux. Không sửa tên file để biến một wheel như vậy thành `py3-none-any`. Muốn mở rộng tương thích phải có hiện vật build phù hợp và bằng chứng tương ứng. Một số extension dùng ABI ổn định có thể có phạm vi khác; cần đọc tag thực tế thay vì suy từ tên thư viện.

### Source distribution: đầu vào mã nguồn để xây dựng package

Sdist theo đặc tả hiện đại thường là một file `.tar.gz`, ví dụ:

```text
ban_giao_csv-1.2.0.tar.gz
```

Sdist cung cấp mã nguồn, metadata và những file cần thiết để xây dựng distribution của dự án. Nó không đồng nghĩa với bản sao nguyên xi của Git repository: bộ nhớ đệm, dữ liệu làm việc, cấu hình cá nhân và các tài nguyên không cần thiết không nên lọt vào hiện vật.

Khi nhận sdist, một quy trình cài đặt hiện đại thường cần dùng backend để tạo wheel rồi mới cài. Vì vậy:

- Người chịu trách nhiệm build phải có Python, backend, build dependencies và, nếu cần, trình biên dịch hoặc thư viện hệ thống.
- Môi trường build và môi trường chạy là hai tập yêu cầu khác nhau. Ứng dụng không có runtime dependency vẫn có thể cần build dependency.
- Trong điều kiện ngoại tuyến, mọi đầu vào build phải có sẵn và được duyệt. Không thể suy rằng “chỉ có file nguồn nên không cần chuẩn bị gì thêm”.
- Backend và các bước build có thể thực thi mã. Không build một sdist chưa xác minh nguồn gốc như cách thử xem bên trong có gì.
- Khả năng build trên nhiều nền tảng không tự bảo đảm ứng dụng chạy đúng trên tất cả các nền tảng đó.

Sdist phù hợp khi người nhận **đã đồng ý chịu trách nhiệm build**, hoặc nhóm cần lưu đầu vào nguồn có thể xây dựng lại trong chuỗi phát hành được kiểm soát. Nó không phải phương án dự phòng tương đương wheel cho máy đích cấm build.

### Gói ứng dụng: đơn vị bàn giao cho cách dùng ứng dụng đã chọn

Trong bài, “gói ứng dụng” chỉ bộ thư mục, tệp thực thi hoặc trình cài đặt dành cho người dùng cuối, thường do công cụ bundling/freezing tạo ra. Nhiều kiểu gói mang theo interpreter và các thư viện đã chọn để người nhận không phải cài Python riêng.

Đây không phải một định dạng chuẩn duy nhất tương đương wheel hoặc sdist. Khi quyết định dùng gói ứng dụng, phải nói rõ:

- Bộ bàn giao có mang theo Python runtime không, hay chỉ gọi Python đã có trên máy?
- Dạng một thư mục, một tệp hay trình cài đặt? Nếu là một tệp, có giải nén tạm khi chạy không?
- Hỗ trợ hệ điều hành, kiến trúc, thư viện hệ thống và chính sách máy trạm nào?
- Cấu hình và dữ liệu người dùng được đặt ở đâu? Cập nhật có ghi đè chúng không?
- Ai chịu trách nhiệm cập nhật runtime và các thư viện được đóng kèm?

Gói chứa runtime thường phải có biến thể cho từng môi trường đích. Mang theo Python không làm biến mất phụ thuộc vào hệ điều hành, thư viện động, quyền truy cập file hoặc chính sách bảo mật. Cũng không nên mặc định mọi công cụ bundling đều hỗ trợ build chéo từ một máy sang mọi nền tảng.

Gói ứng dụng thích hợp cho người dùng không quản lý Python, nhưng đổi lại nhóm phát hành sở hữu nhiều trách nhiệm hơn: chọn đúng nội dung đóng kèm, xử lý tài nguyên, kiểm tra khởi động, cập nhật thành phần bên trong và phân phối bản sửa lỗi.

> Container image, gói hệ điều hành và file khởi chạy có cơ chế riêng. Chúng có thể dùng wheel bên trong, nhưng không được xem như tên gọi khác của wheel. Nếu tổ chức yêu cầu container cho dịch vụ web, cần thống nhất hợp đồng image riêng thay vì ép cả quy trình vào lựa chọn ba đuôi file trong bài này.

## So sánh trách nhiệm, không chỉ so sánh đuôi file

| Tiêu chí | Wheel | Sdist | Gói ứng dụng mang runtime |
|---|---|---|---|
| Người nhận điển hình | Nhóm có môi trường Python được quản lý | Nhóm phát triển hoặc hệ thống build | Người dùng cuối hoặc máy không có Python riêng |
| Python để chạy | Thường do môi trường đích cung cấp | Cần môi trường chạy sau khi build và cài | Do gói cung cấp theo thiết kế đã xác nhận |
| Build package trên máy nhận | Không cần với wheel phù hợp đã có | Có bước build nếu dùng nguồn để cài | Thông thường nhóm phát hành build trước |
| Phụ thuộc ứng dụng | Thường nhận riêng qua công cụ cài đặt/bộ hiện vật | Cần cả đầu vào build và runtime thích hợp | Thường đóng kèm theo cấu hình; phải xác minh không bỏ sót |
| Tính dùng chung nền tảng | Tùy tag và hành vi thực tế | Tùy khả năng build và mã nguồn | Thường cần bản riêng cho mỗi đích |
| Chuẩn cấu trúc thống nhất | Có đặc tả wheel | Có đặc tả sdist | Tùy công cụ và loại gói |
| Cập nhật | Thay package trong môi trường quản lý | Build lại rồi cập nhật | Thay bộ gói hoặc dùng cơ chế cập nhật riêng |
| Chi phí nhóm phát hành | Quản lý metadata, tài nguyên, tương thích và tập phụ thuộc | Thêm việc duy trì đầu vào build đầy đủ | Thêm runtime, hệ điều hành đích và cơ chế triển khai |

“Có thể cài” là một điều kiện; “đúng với cách tổ chức đã thống nhất” là điều kiện khác. Một sdist hoàn toàn hợp lệ vẫn sai với hợp đồng yêu cầu máy đích không build. Một gói ứng dụng mở được trên máy người tạo vẫn chưa đáp ứng hợp đồng hỗ trợ máy nghiệp vụ khác.

## Quy trình ra quyết định

Có thể dùng các bước sau trước khi chọn công cụ:

1. **Xác định đơn vị bàn giao.** Người nhận sẽ cài một package vào Python, tự build từ nguồn, hay chạy một bộ ứng dụng hoàn chỉnh?
2. **Loại những lựa chọn vi phạm ràng buộc cứng.** Máy đích không có Python và không được cài Python thì wheel đơn lẻ chưa đủ. Máy đích cấm build thì sdist không thể là hiện vật cài trực tiếp.
3. **Phân người chịu trách nhiệm.** Với mỗi bước cung cấp runtime, build, cài phụ thuộc, cấu hình, cập nhật, phải có chủ thể chịu trách nhiệm.
4. **Kiểm tra nguồn lực ngoại tuyến.** Mọi đầu vào cần thiết có thể được bàn giao hợp lệ và đầy đủ qua kênh đã duyệt không?
5. **Chọn hiện vật chính và hiện vật hỗ trợ.** Có thể bàn giao wheel cho vận hành và lưu sdist cho chuỗi build, nhưng phải ghi rõ người nhận nào dùng hiện vật nào.
6. **Lập tiêu chí nghiệm thu trước khi build.** Tên file, nội dung, metadata, ma trận môi trường và hành vi cần kiểm tra phải phản ánh chính hợp đồng đó.

Sơ đồ rút gọn, trong phạm vi ba loại hiện vật của bài:

```mermaid
flowchart TD
    A["Thỏa thuận phân phối"] --> B{"Người nhận được giao build nguồn?"}
    B -->|Có| C{"Được phép build và đủ đầu vào ngoại tuyến?"}
    C -->|Có| D["Chọn sdist cho hệ thống build"]
    C -->|Không| E["Dừng và làm rõ đầu vào hoặc thỏa thuận"]
    B -->|Không| F{"Có môi trường Python được quản lý?"}
    F -->|Có| G["Chọn wheel tương thích cho môi trường đích"]
    F -->|Không| H{"Được nhận gói ứng dụng mang runtime?"}
    H -->|Có| I["Chọn bundle riêng theo đích được duyệt"]
    H -->|Không| E
    D --> J["Lập tiêu chí kiểm chứng đúng loại hiện vật"]
    G --> J
    I --> J
    J --> K["Chỉ nghiệm thu khi đủ bằng chứng và quyền thực hiện"]
```

Sơ đồ không cho phép bỏ qua tương thích. Nếu chỉ có wheel sai nền tảng, câu trả lời không phải là “vẫn chọn wheel đó”, mà là “cần đúng wheel hoặc sửa thỏa thuận phân phối”.

## Sản phẩm mẫu: công cụ nội bộ kiểm tra file CSV

### Dữ kiện và yêu cầu đã chốt trong tình huống

Nhóm sở hữu ứng dụng giả lập **Bàn giao CSV**, tên distribution là `ban-giao-csv`, tên import là `ban_giao_csv`. Công cụ nhận file CSV do chính nhóm tạo, kiểm tra ba cột `ma_hang`, `so_luong`, `don_gia` rồi ghi báo cáo tổng hợp sang một đường dẫn đầu ra riêng. Không gọi API, không truy cập cơ sở dữ liệu, không sửa file đầu vào.

Phạm vi bản `1.2.0` trong tình huống:

- CLI dự kiến mang tên `ban-giao-csv`.
- Chỉ dùng thư viện chuẩn Python, không có extension native và không có runtime dependency bên thứ ba.
- Có một tài nguyên văn bản đóng kèm: `resources/report_header.txt`.
- Nhóm vận hành có Python 3.11 hoặc 3.12 và được dùng môi trường ảo riêng trên các máy Windows x86_64 và Linux x86_64 đã thống nhất.
- Máy vận hành không truy cập mạng, không có toolchain build và không được build package trong bước cài.
- Chỉ bàn giao nội bộ. Không có yêu cầu hay quyền công bố lên kho package công khai.
- Cấu hình chỉ gồm đường dẫn đầu vào và đầu ra; không có mật khẩu, token hoặc dữ liệu thật trong package.

Dữ liệu nhỏ để mô tả hành vi mong đợi:

```csv
ma_hang,so_luong,don_gia
BUT01,2,5000
VO01,3,12000
```

Với dữ liệu giả lập này, tổng số lượng là `5`, tổng giá trị là `46000` đơn vị tiền đã quy ước trong tình huống. Đây là kết quả tính tay để định nghĩa tiêu chí, không phải đầu ra đã chạy của ứng dụng. Cách xử lý dòng sai, làm tròn hoặc mã hàng lặp cần được quy định trong kiểm thử nghiệp vụ riêng; lựa chọn wheel không giải quyết các quy tắc đó.

### Quyết định: wheel là hiện vật cài đặt chính

Theo các dữ kiện trên, chọn wheel làm hiện vật chính vì:

1. Người nhận đã có Python và cơ chế quản lý môi trường rõ ràng.
2. Wheel phù hợp không đòi hỏi build package ứng dụng trên máy đích.
3. Không có runtime dependency bên thứ ba trong ví dụ, nên không phải chuẩn bị wheel phụ thuộc cho bản này.
4. Cùng một wheel Python thuần có thể là ứng viên cho các môi trường đã thỏa thuận. Việc xác nhận cuối cùng vẫn cần metadata và kiểm chứng trên từng đích.

Không chọn sdist làm hiện vật cài chính vì máy đích không có nhiệm vụ và đầu vào build. Không chọn gói mang runtime vì Python đã được cung cấp tập trung; mang thêm một runtime sẽ làm tăng kích thước và công việc vá lỗi mà chưa đáp ứng thêm nhu cầu nào của nhóm nhận.

Sdist vẫn có thể được lưu như đầu vào tái build nếu quy trình lưu trữ đã cho phép. Việc lưu sdist không thay đổi chỉ dẫn dành cho vận hành: họ nhận và cài wheel, không chuyển sang build nguồn khi gặp trục trặc.

### Hình dung cấu trúc dự án và metadata

Cấu trúc sau chỉ minh họa các thành phần cần đóng gói, không yêu cầu tạo dự án hay chạy chúng:

```text
ban-giao-csv/
├── pyproject.toml
├── src/
│   └── ban_giao_csv/
│       ├── __init__.py
│       ├── cli.py
│       └── resources/
│           └── report_header.txt
└── tests/
    └── fixtures/
        └── valid.csv
```

Một đoạn metadata dự án có thể mô tả ý định như sau:

```toml
[project]
name = "ban-giao-csv"
version = "1.2.0"
requires-python = ">=3.11,<3.13"
dependencies = []

[project.scripts]
ban-giao-csv = "ban_giao_csv.cli:main"
```

Đây là **trích đoạn metadata**, không phải cấu hình build hoàn chỉnh. Backend, phiên bản đầu vào build và quy tắc đưa tài nguyên vào package phải được chọn trong quy trình build đã duyệt; bài không giả định chúng có sẵn. `dependencies = []` chỉ nói đến runtime dependencies của dự án, không khẳng định bước build không cần công cụ bên thứ ba.

Tên distribution `ban-giao-csv` dùng trong metadata không bắt buộc giống tên import `ban_giao_csv`. Tên wheel có thể dùng dấu gạch dưới do quy tắc chuẩn hóa tên. Không coi sự khác nhau hợp lệ đó là lỗi, và cũng không tùy ý sửa tên import theo tên file wheel.

Khai báo `[project.scripts]` cho phép công cụ cài tạo điểm vào CLI gọi `main`. Một wheel có khai báo script vẫn cần được cài vào môi trường Python tương thích; không được xem việc nhấp đúp file `.whl` là giao diện chạy ứng dụng đã cam kết.

Tài nguyên `report_header.txt` phải được backend đưa vào package và mã ứng dụng phải đọc bằng cách phù hợp với tài nguyên package, chẳng hạn qua `importlib.resources`. Nếu mã chỉ đọc đường dẫn tương đối với thư mục làm việc hiện tại, ứng dụng có thể chạy trong repository nhưng lỗi sau cài đặt.

### Cấu trúc wheel cần nhìn thấy khi kiểm tra tĩnh

Một bản liệt kê nội dung **giả lập** tối giản cho ví dụ:

```text
ban_giao_csv/__init__.py
ban_giao_csv/cli.py
ban_giao_csv/resources/report_header.txt
ban_giao_csv-1.2.0.dist-info/METADATA
ban_giao_csv-1.2.0.dist-info/WHEEL
ban_giao_csv-1.2.0.dist-info/entry_points.txt
ban_giao_csv-1.2.0.dist-info/RECORD
```

Các file metadata có vai trò khác nhau:

| File | Điều cần đối chiếu |
|---|---|
| `METADATA` | Tên, phiên bản, `Requires-Python`, các dòng `Requires-Dist` nếu có |
| `WHEEL` | Phiên bản định dạng wheel, thông tin build và tag tương thích |
| `entry_points.txt` | Điểm vào `ban-giao-csv` trỏ đúng module và hàm dự kiến |
| `RECORD` | Danh mục file, kích thước và hash theo quy tắc wheel; dòng của chính `RECORD` không có hash và kích thước |

Ví dụ phần liên quan trong `METADATA`:

```text
Name: ban-giao-csv
Version: 1.2.0
Requires-Python: >=3.11,<3.13
```

Ví dụ phần điểm vào:

```ini
[console_scripts]
ban-giao-csv = ban_giao_csv.cli:main
```

Các đoạn này được lược bớt trường để dễ đọc, không phải toàn bộ nội dung bắt buộc của từng định dạng. Khi kiểm tra hiện vật thật, phải dùng đặc tả phù hợp với phiên bản metadata của chính hiện vật đó.

Trong trường hợp này, việc thiếu `report_header.txt` là lỗi bàn giao dù các file Python đều có mặt. Việc xuất hiện `.env`, bản sao CSV của người dùng thật hoặc file thông tin xác thực cũng là lỗi; không cần mở nội dung bí mật để quyết định loại hiện vật đó khỏi bộ phát hành.

### Đầu ra hoàn chỉnh: phiếu quyết định từ hợp đồng ngoại tuyến

Đoạn Python độc lập dưới đây là một **sản phẩm hỗ trợ ra quyết định**, không phải mã xử lý CSV hay công cụ build. Đầu vào là hợp đồng giả lập của chính ứng dụng Bàn giao CSV; đầu ra là phiếu chọn định dạng và trạng thái bằng chứng. Có thể đọc và đối chiếu toàn bộ luồng trên giấy; bài không yêu cầu lưu hoặc thực thi mã này, cài package hay truy cập mạng.

```python
from dataclasses import dataclass
import json


@dataclass(frozen=True)
class Contract:
    target_has_python: bool
    receiver_builds_source: bool
    target_allows_build: bool
    offline_build_inputs_complete: bool
    accepts_runtime_bundle: bool


def choose_artifact(contract: Contract) -> dict[str, str]:
    if contract.receiver_builds_source:
        if not contract.target_allows_build:
            return {"artifact": "none", "status": "BLOCKED",
                    "reason": "Hop dong giao build nhung may nhan cam build"}
        if not contract.offline_build_inputs_complete:
            return {"artifact": "none", "status": "BLOCKED",
                    "reason": "Chua du dau vao build ngoai tuyen"}
        artifact = "sdist"
        runtime = "moi truong build va chay do nhom nhan quan ly"
    elif contract.target_has_python:
        artifact = "wheel"
        runtime = "moi truong dich cung cap Python tuong thich"
    elif contract.accepts_runtime_bundle:
        artifact = "application-bundle"
        runtime = "nhom phat hanh dong kem va cap nhat runtime"
    else:
        return {"artifact": "none", "status": "BLOCKED",
                "reason": "Chua thong nhat cach cung cap Python runtime"}
    return {"artifact": artifact, "runtime_owner": runtime,
            "status": "DECISION_ONLY_NOT_RELEASE_VERIFIED"}


def main() -> None:
    csv_contract = Contract(
        target_has_python=True,
        receiver_builds_source=False,
        target_allows_build=False,
        offline_build_inputs_complete=False,
        accepts_runtime_bundle=False,
    )
    print(json.dumps(choose_artifact(csv_contract), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
```

Phiếu đầu ra **suy luận từ mã, chưa chạy** cho bộ dữ kiện này:

```json
{
  "artifact": "wheel",
  "runtime_owner": "moi truong dich cung cap Python tuong thich",
  "status": "DECISION_ONLY_NOT_RELEASE_VERIFIED"
}
```

Ba điểm thiết kế đáng chú ý:

1. **Ưu tiên trách nhiệm build đã chốt:** nhánh sdist chỉ được chọn khi người nhận được giao build, được phép build và có đủ đầu vào. `offline_build_inputs_complete` bao gồm Python dùng để build, backend, build dependencies và toolchain cần thiết; không đồng nhất nó với `dependencies = []` của runtime.
2. **Không mang runtime thừa:** hợp đồng Bàn giao CSV có Python do vận hành quản lý, vì vậy kết quả là wheel dù ứng dụng có giao diện CLI. Khi người nhận không có Python và chấp nhận bundle, nhánh bundle mới được cân nhắc.
3. **Không biến quyết định thành chứng nhận:** hàm không đọc artifact, không kiểm tra phiên bản Python, tag, hash hoặc tài nguyên. Trạng thái `DECISION_ONLY_NOT_RELEASE_VERIFIED` buộc hồ sơ giữ riêng các bằng chứng còn thiếu ở các phần tiếp theo; không dùng kết quả này làm giấy phép cài hay phát hành.

**Nhánh ngoại lệ đầu-cuối:** nếu hợp đồng đổi thành `receiver_builds_source=True` nhưng giữ `target_allows_build=False`, hàm trả `artifact=none`, `status=BLOCKED` cùng lý do xung đột hợp đồng. Không chuyển sang sdist chỉ vì không tìm được wheel. Ngay cả nhánh wheel bình thường cũng phải bị chặn ở cổng nghiệm thu nếu danh sách file thiếu `report_header.txt`; lúc đó nhóm phát hành cần sửa hiện vật qua quy trình riêng, không yêu cầu vận hành tự build nguồn.

## Kiểm chứng phải bám vào loại hiện vật đã chọn

### Tầng 1: kiểm tra tĩnh, chưa chạy mã

Các kiểm tra có thể thiết kế từ hợp đồng, không cần thực thi ứng dụng:

- Nguồn gốc hiện vật có nằm trong kênh và danh mục bàn giao được duyệt không?
- Tên distribution và phiên bản có nhất quán giữa tên file, metadata và biên bản không?
- Tag wheel và `Requires-Python` có phù hợp với các môi trường nhận không?
- Có đủ module, điểm vào và tài nguyên không? Danh sách file có thành phần ngoài phạm vi không?
- Nếu là sdist, có cấu hình build và các đầu vào nguồn cần thiết theo backend đã chọn không?
- Nếu là bundle, có bản kê runtime, thư viện và đích hệ điều hành/kiến trúc không? Có hướng dẫn cấu hình ngoài gói không?
- Hash của file bàn giao có khớp với giá trị trong danh mục đáng tin cậy không?

Đọc metadata hoặc liệt kê archive là kiểm tra tĩnh. Chạy backend, import package, mở executable hay khởi động dịch vụ đều đã vượt khỏi tầng này. Với archive chưa xác minh, ưu tiên đọc danh sách mục bằng công cụ đã được duyệt; không giải nén tùy tiện vào thư mục đang làm việc và không chạy file kèm theo.

`RECORD` giúp kiểm tra tính toàn vẹn nội dung theo cấu trúc wheel, nhưng không tự chứng minh người phát hành là ai. Tương tự, hash SHA-256 của cả artifact chỉ có giá trị đối chiếu nguồn gốc khi giá trị tham chiếu được nhận qua kênh đáng tin cậy. Một file bị thay cùng với file hash đi kèm vẫn có thể khớp nhau.

### Tầng 2: kiểm tra cài đặt và khởi động trong môi trường cô lập

Tầng này là một phần của kế hoạch nghiệm thu cần được cho phép riêng trong môi trường kiểm thử, **không được thực hiện trong bài học này**. Phải dùng hiện vật đã xác minh và bộ đầu vào ngoại tuyến đã duyệt.

Với ví dụ Bàn giao CSV, kế hoạch cần bao phủ:

| Kiểm tra dự kiến | Bằng chứng cần thu | Vì sao cần |
|---|---|---|
| Cài wheel trong môi trường sạch phù hợp | Tên wheel, môi trường, log và kết quả cài | Tránh vô tình dựa vào file hoặc thư viện từ repository |
| Kiểm tra điểm vào CLI | Tên lệnh và kết quả trợ giúp/phiên bản theo giao diện đã quy định | Metadata có mặt chưa chứng minh điểm vào chạy được |
| Đọc tài nguyên từ một thư mục làm việc khác | Bằng chứng tìm được tiêu đề báo cáo | Phát hiện phụ thuộc đường dẫn tương đối sai |
| Xử lý fixture giả lập | Báo cáo và mã thoát đáp ứng yêu cầu | Xác nhận hành vi ứng dụng sau đóng gói |
| Chạy không có mạng | Ghi nhận không cần tải thêm thành phần | Phù hợp hợp đồng ngoại tuyến |
| Gỡ hoặc thay bản theo quy trình | Ghi nhận phạm vi thay đổi và đường dẫn dữ liệu giữ lại | Tránh xóa dữ liệu người dùng khi cập nhật |

Không lấy việc chạy trực tiếp mã nguồn trong checkout hoặc dùng cài đặt editable làm bằng chứng thay thế cho việc kiểm tra wheel phát hành. Cả hai có thể vô tình đọc file mà artifact không chứa.

Với sdist, kế hoạch phải bổ sung việc build trong môi trường sạch, đủ đầu vào đã duyệt, sau đó kiểm tra wheel tạo ra. Với bundle, kế hoạch phải dùng máy đích phù hợp không trông chờ Python phát triển đã cài sẵn, đồng thời kiểm tra tài nguyên, thư viện động và các đường dẫn cấu hình.

### Tầng 3: xác nhận điều kiện vận hành

Nếu ứng dụng là dịch vụ web hoặc worker, cài được package mới là một bước:

- Wheel của ứng dụng không tự chọn máy chủ WSGI/ASGI hoặc quản lý tiến trình. Máy chủ và phiên bản tương thích phải thuộc cấu hình triển khai đã chốt.
- Cấu hình kết nối cơ sở dữ liệu, thông tin xác thực và khóa API được cung cấp qua cơ chế môi trường đích, không đóng vào wheel, sdist hay bundle.
- Migration, tác vụ nền và khởi động nhiều tiến trình có vòng đời riêng. Việc package có chứa module migration không có nghĩa là được tự động chạy migration khi cài.
- Bản rollback phải xét cả tương thích dữ liệu. Hạ phiên bản package không tự khôi phục cơ sở dữ liệu đã thay đổi.

Những điều này giải thích vì sao quyết định đóng gói cần phối hợp với vận hành, thay vì chỉ do lập trình viên đổi một công cụ build.

## Bộ bàn giao tối thiểu cho ví dụ

Một bộ bàn giao nội bộ có thể gồm các thành phần sau, theo phạm vi đã được tổ chức cho phép:

```text
release-1.2.0/
├── ban_giao_csv-1.2.0-py3-none-any.whl
├── CHECKSUMS.sha256
├── release-manifest.txt
└── huong-dan-van-hanh.txt
```

Đây là cấu trúc đề xuất, không phải các file đã được tạo. `release-manifest.txt` nên ghi nguồn hiện vật, phiên bản ứng dụng, đích hỗ trợ, tập phụ thuộc và trạng thái các bằng chứng kiểm tra. `huong-dan-van-hanh.txt` cần nói rõ cách nhận đầu vào, vị trí đầu ra, ai cung cấp môi trường Python và ai xử lý khi cần cập nhật.

Không đưa toàn bộ môi trường ảo vào bộ bàn giao rồi giả định chuyển sang máy khác sẽ chạy. Môi trường ảo không phải định dạng phân phối có tính di động được bảo đảm. Không đưa công cụ build vào máy vận hành chỉ để che lỗi thiếu wheel phù hợp.

Trong bản minh họa không có phụ thuộc runtime bên thứ ba. Nếu một phiên bản sau thêm thư viện, bộ bàn giao phải được thiết kế lại: chuẩn bị tập wheel tương thích và các phụ thuộc bắc cầu theo chính sách, kể cả các nhánh phụ thuộc do environment markers. File khóa hoặc danh sách phiên bản chỉ ghi lại lựa chọn, không tự chứa nội dung các package để máy ngoại tuyến dùng.

## Khi yêu cầu thay đổi, lựa chọn cũng phải đổi

### Người dùng nghiệp vụ không có Python

Giả sử bản sau dành cho máy trạm do bộ phận nghiệp vụ sử dụng; người nhận không được cài Python và chỉ được nhận trình cài đặt nội bộ đã duyệt. Wheel đơn lẻ không còn đáp ứng cách dùng. Nhóm cần đánh giá gói ứng dụng mang runtime, lập ma trận đích và cơ chế cập nhật tương ứng.

Không được giữ nguyên bản wheel rồi đổi tên thành `.exe`. Cũng không chỉ sao chép một thư mục Python bất kỳ và xem như đã có bundle hợp lệ. Cần một quy trình đóng gói phù hợp, quyền phân phối các thành phần và kiểm chứng trên máy đích.

### Nhóm nhận có chuỗi build riêng

Giả sử nhóm nhận là một đội nền tảng được giao build từ nguồn trong hệ thống biệt lập, với backend và toolchain đã duyệt. Họ muốn lưu nguồn phát hành để kiểm tra và tạo wheel theo chuẩn nội bộ. Khi đó sdist là đầu vào hợp lý; wheel tạo ra vẫn có thể là hiện vật được cài vào môi trường chạy.

Cần ghi riêng hai hợp đồng: đầu vào cho hệ thống build và đầu vào cho hệ thống vận hành. Có sdist trong kho lưu trữ không buộc mọi máy triển khai phải tự build.

### Thêm phụ thuộc có thành phần native

Nếu ứng dụng bổ sung thư viện có extension native, không thể chỉ nhìn vào mã riêng của ứng dụng để kết luận cả bộ phát hành độc lập nền tảng. Wheel ứng dụng có thể vẫn là `py3-none-any`, nhưng tập phụ thuộc cho Windows, Linux hoặc các phiên bản Python có thể khác nhau.

Cần xem toàn bộ chuỗi phụ thuộc và các thư viện hệ thống mà chúng cần. Nếu không có hiện vật phù hợp và máy đích cấm build, đó là một thiếu hụt phải giải quyết trước phát hành; không âm thầm chuyển sang sdist để việc build xảy ra tại máy nhận.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Ứng dụng là CLI nên phải làm executable” | Nhầm giao diện với cách cài; CLI cũng có thể dùng wheel và console script, còn bundle làm tăng trách nhiệm vá runtime | Ghi ai quản lý Python; với vận hành đã có Python, đối chiếu wheel và `entry_points.txt` trước khi đề xuất executable |
| “Sdist nhẹ hơn nên dùng cho máy ngoại tuyến” | Bỏ qua đầu vào build và toolchain; máy nhận không thể hoàn tất cài khi thiếu chúng | Kiểm kê backend và build dependencies; máy cấm build thì yêu cầu wheel tương thích, không tự tải bổ sung |
| “Wheel chứa mọi thư viện cần dùng” | Metadata phụ thuộc không đồng nghĩa đóng kèm phụ thuộc; máy ngoại tuyến có thể thiếu package | Đối chiếu `Requires-Dist`, phụ thuộc bắc cầu và environment markers với bộ hiện vật thực nhận của từng đích |
| “`any` nghĩa là đã hỗ trợ mọi máy” | Tag không thay thế kiểm chứng hành vi và điều kiện vận hành; có thể bỏ sót giới hạn phiên bản Python | Đọc cả `Requires-Python` và ma trận đích; không duyệt Python 3.10 khi metadata yêu cầu `>=3.11,<3.13` |
| “Một file bundle là không còn phụ thuộc” | Vẫn có ràng buộc hệ điều hành, thư viện và chính sách máy; có thể lỗi khởi động trên đích khác | Ghi runtime đóng kèm, đích hệ điều hành/kiến trúc và thư viện hệ thống còn cần vào manifest; lập kế hoạch kiểm chứng từng đích |
| “Chạy được trong repository là đủ” | Có thể đang dùng tài nguyên không được đóng gói; sau cài thiếu `report_header.txt` | Đối chiếu tài nguyên với danh sách wheel và lập kế hoạch kiểm tra hiện vật cài trong môi trường sạch, khác thư mục nguồn, khi được phép |
| “Có hash là biết ai phát hành” | Hash không tự xác thực nguồn gốc; artifact và file hash có thể cùng bị thay | Đối chiếu SHA-256 với danh mục nhận qua kênh tham chiếu đáng tin cậy, không dùng chính file hash chưa xác minh làm bảo chứng |
| “Đóng gói xong là được đăng công khai” | Nhầm định dạng với quyền phân phối; có thể tiết lộ mã hay dữ liệu ngoài phạm vi nội bộ | Ghi rõ kênh và đối tượng đã được phép; bài này chỉ thiết kế bàn giao nội bộ, không upload hoặc công bố hiện vật |

## Bài thực hành

Không cần tạo file, cài đặt hay chạy ứng dụng. Bốn trường hợp độc lập dưới đây dùng công cụ và dữ liệu giả lập thuộc quyền sở hữu của nhóm, từ lựa chọn cơ bản đến xử lý xung đột. Với mỗi trường hợp, hãy nộp một phiếu gồm: hiện vật chính, ai cung cấp runtime, ai build, đầu vào nào còn thiếu và bằng chứng nào cần trước khi chấp nhận. Ghi riêng kết luận “định dạng phù hợp” và “đủ điều kiện nghiệm thu” nếu chúng khác nhau.

1. **Trường hợp A:** công cụ Python thuần của nhóm, dùng thư viện chuẩn, nhận bởi đội vận hành có Python phù hợp. Máy đích ngoại tuyến và cấm build. Có một file mẫu báo cáo phải đi kèm.
2. **Trường hợp B:** công cụ xử lý file của nhóm, người dùng không có Python và không được cài Python riêng. Tổ chức cho phép nhận gói ứng dụng nội bộ theo từng hệ điều hành. Chưa có bằng chứng kiểm tra các thư viện đóng kèm.
3. **Trường hợp C:** đội nền tảng cần đầu vào mã nguồn phát hành để build trong môi trường biệt lập. Họ có toolchain, nhưng danh mục backend và build dependencies của bản nguồn chưa được xác nhận đầy đủ.
4. **Trường hợp D:** vận hành chỉ có Python 3.12 trên Linux x86_64, cấm build. Bộ bàn giao hiện chỉ có một wheel dành cho CPython 3.11 trên Windows x86_64 và một sdist. Có thể nghiệm thu bộ này không?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Trường hợp A:** wheel là lựa chọn chính. Python do vận hành cung cấp, nhóm phát hành build trước. Kiểm tra metadata, tài nguyên mẫu, điểm vào và tính đầy đủ của bộ ngoại tuyến; tiếp theo mới là nghiệm thu cài và chạy được phép trong môi trường sạch. Chọn được định dạng chưa chứng minh đã đạt vì chưa có các bằng chứng này.
2. **Trường hợp B:** xem xét gói ứng dụng mang runtime cho từng đích đã duyệt. Nhóm phát hành build bundle, cung cấp và chịu trách nhiệm cập nhật Python cùng thư viện bên trong. Còn thiếu bản kê thành phần, danh mục đích cụ thể và kiểm chứng trên máy đích nên chưa thể kết luận sẵn sàng bàn giao. Không chọn executable chỉ dựa trên việc nó mở được ở máy người phát triển.
3. **Trường hợp C:** sdist phù hợp vai trò đầu vào nguồn; đội nền tảng cung cấp Python, toolchain và thực hiện build trong môi trường biệt lập, rồi tạo wheel cho môi trường chạy đã quản lý. Còn chặn ở tính đầy đủ của backend và build dependencies. Cần hoàn tất danh mục đó trước khi tuyên bố build được ngoại tuyến; không tải bổ sung tùy tiện để làm cho bước build thành công. Bằng chứng tiếp theo là kiểm tra nội dung sdist và, trong quy trình riêng được phép, log build sạch cùng kiểm chứng wheel tạo ra.
4. **Trường hợp D:** chưa nghiệm thu được. Python do vận hành cung cấp; nhóm phát hành phải build trước đúng hiện vật. Wheel có sẵn không phù hợp môi trường nhận; sdist đòi hỏi bước build trái hợp đồng. Cần wheel phù hợp Python 3.12/Linux x86_64 cùng tập phụ thuộc tương ứng hoặc một thỏa thuận triển khai mới được phê duyệt. Chỉ tiếp tục khi metadata, tag và các bằng chứng kiểm chứng cho đúng đích đã đầy đủ, không đổi tên wheel Windows để vượt kiểm tra.

</details>

## Câu hỏi tự kiểm tra

1. Wheel có đồng nghĩa với một file chạy độc lập, không cần Python trên máy đích không? Vì sao?
2. Hai thông tin `py3-none-any` và `Requires-Python: >=3.11,<3.13` bổ sung cho nhau như thế nào?
3. Tại sao dự án có `dependencies = []` vẫn có thể cần đầu vào bên thứ ba khi build từ sdist?
4. `RECORD` và hash SHA-256 của cả artifact giải quyết phần nào của kiểm tra, và không tự chứng minh điều gì?
5. Điều gì có thể xảy ra nếu tài nguyên được đọc theo thư mục làm việc hiện tại thay vì qua cơ chế tài nguyên package?
6. Tại sao wheel chứa module migration không đồng nghĩa với việc được phép chạy migration ngay khi cài package?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Wheel là distribution đã build để cài vào môi trường Python tương thích; nó không mặc định mang interpreter. Gói ứng dụng mang runtime mới giải quyết nhu cầu không quản lý Python riêng theo thiết kế của gói đó.
2. **Tag hỗ trợ chọn hiện vật, metadata giới hạn phiên bản.** `py3-none-any` không ràng buộc ABI/nền tảng đặc thù trong tag, nhưng `Requires-Python` loại các Python ngoài khoảng 3.11 đến trước 3.13. Cả hai vẫn chưa chứng minh hành vi đúng trên mọi hệ điều hành.
3. **Runtime và build là hai tập yêu cầu khác nhau.** Backend và công cụ build có thể là package bên thứ ba dù mã ứng dụng chỉ dùng thư viện chuẩn. Muốn build ngoại tuyến phải chuẩn bị riêng các đầu vào build được duyệt.
4. **Chúng giúp đối chiếu tính toàn vẹn ở hai phạm vi.** `RECORD` mô tả file bên trong wheel theo quy tắc định dạng; hash cả artifact đối chiếu toàn file bàn giao. Không cái nào tự xác nhận danh tính người phát hành nếu thiếu nguồn tham chiếu đáng tin cậy.
5. **Có thể chạy đúng trong checkout nhưng lỗi sau cài hoặc khi đổi thư mục.** Tài nguyên có thể không được đóng gói hoặc đường dẫn tương đối trỏ sai. Cần vừa đưa file vào artifact vừa dùng cách đọc tài nguyên package như `importlib.resources`; chỉ sửa một vế chưa đủ.
6. **Đóng gói mã không cấp quyền thay đổi dữ liệu.** Migration có thứ tự, quyền truy cập, thời điểm và rủi ro rollback riêng. Kế hoạch vận hành phải quy định người thực hiện và bằng chứng an toàn, không gộp ngầm vào bước cài.

</details>

## Mẫu ghi lại một quyết định có thể kiểm tra

Một ghi nhận ngắn cần giữ được lý do và điều kiện thay vì chỉ ghi “chọn wheel”:

```text
Ứng dụng: Bàn giao CSV 1.2.0 (tình huống giả lập)
Người nhận: nhóm vận hành nội bộ
Hiện vật chính: wheel Python thuần
Cơ sở: có Python 3.11/3.12; máy đích ngoại tuyến; không build tại máy đích
Tập phụ thuộc runtime bên thứ ba: không có trong tình huống này
Tài nguyên bắt buộc: ban_giao_csv/resources/report_header.txt
Hiện vật hỗ trợ: manifest, checksum và hướng dẫn vận hành theo kênh đã duyệt
Không dùng sdist để cài tại vận hành; không cần mang thêm Python runtime
Bằng chứng hiện có: phân tích thiết kế trong bài, chưa có hiện vật build thật
Bằng chứng còn cần: nội dung wheel, metadata, nguồn gốc, cài và chạy trên ma trận đích
Điều kiện phải xem xét lại: người nhận không có Python hoặc thay đổi phụ thuộc/đích chạy
```

Ghi “chưa kiểm chứng” chính xác hơn ghi “đạt” khi mới nhìn tên file. Một quyết định tốt có thể đúng về định dạng nhưng vẫn đang chờ bằng chứng phát hành.

## Checklist nghiệm thu / rà soát

Checklist này rà hồ sơ quyết định trên giấy. Những kiểm tra cần artifact thật, cài đặt hoặc chạy chỉ được ghi là kế hoạch còn chờ, không đánh dấu đã thực hiện trong bài.

- [ ] Ghi người nhận, giao diện dùng, quyền cài đặt và kênh phân phối cụ thể, không mặc định được công bố công khai.
- [ ] Chọn đúng một hiện vật cài đặt chính cho từng nhóm nhận; ghi riêng sdist lưu nguồn nếu có, tránh để vận hành dùng nhầm.
- [ ] Chỉ định người cung cấp và cập nhật Python runtime, người build và người quản lý phụ thuộc.
- [ ] Ghi phiên bản Python, hệ điều hành và kiến trúc đích; đánh dấu điều kiện chưa chốt thay vì tuyên bố tương thích rộng hơn dữ kiện.
- [ ] Lập đối chiếu tên, phiên bản, tag, `Requires-Python` và điểm vào; ví dụ Bàn giao CSV phải trỏ tới `ban_giao_csv.cli:main`.
- [ ] Đưa `report_header.txt` vào danh mục tài nguyên bắt buộc và nêu cách phát hiện thiếu file sau đóng gói.
- [ ] Phân biệt runtime dependencies với build dependencies; nếu có phụ thuộc thì kiểm kê đủ hiện vật cho từng đích ngoại tuyến, không chỉ một file khóa.
- [ ] Quy định nguồn tham chiếu hash đáng tin cậy và danh sách file bị loại như `.env`, dữ liệu thật, thông tin xác thực; không mở bí mật để làm bài.
- [ ] Ghi cổng chặn cho wheel sai tag, máy cấm build nhưng chỉ có sdist, hoặc bundle thiếu bản kê runtime; không tự đổi tên file hay đổi hợp đồng.
- [ ] Tách bằng chứng tĩnh khỏi kế hoạch cài/chạy trong môi trường sạch được phép; ghi rõ mọi bằng chứng chưa có và trách nhiệm cập nhật/rollback.

## Kết luận

Chọn **wheel** khi người nhận quản lý Python và cần hiện vật package đã build phù hợp. Chọn **sdist** khi người nhận có trách nhiệm build và có đủ đầu vào nguồn, backend cùng toolchain đã duyệt. Chọn **gói ứng dụng mang runtime** khi cách dùng yêu cầu người nhận không phải quản lý Python, đồng thời chấp nhận trách nhiệm đóng gói và cập nhật theo nền tảng.

Trong mọi trường hợp, hãy gắn lựa chọn với người nhận, đích chạy, quyền cài đặt, tập phụ thuộc và tiêu chí nghiệm thu. Đuôi file nói lên loại hiện vật; hợp đồng phân phối và bằng chứng kiểm chứng mới cho biết hiện vật đó có đáp ứng việc bàn giao hay chưa.

## Tài liệu tham khảo

Các liên kết sau dẫn đến tài liệu chính thức của Python Packaging Authority và Python. Bài dùng chúng làm mốc khái niệm và cấu trúc; trước một quy trình phát hành thực tế cần đối chiếu phiên bản đặc tả và công cụ đã được tổ chức phê duyệt. Không cần truy cập mạng để hoàn thành bài tập ở trên.

- [Package Formats](https://packaging.python.org/en/latest/discussions/package-formats/): phân biệt distribution đã build và source distribution.
- [Binary distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/): tên, cấu trúc và metadata của wheel.
- [Source distribution format](https://packaging.python.org/en/latest/specifications/source-distribution-format/): cấu trúc sdist theo đặc tả hiện đại.
- [Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): ý nghĩa các tag Python, ABI và nền tảng.
- [Core metadata specifications](https://packaging.python.org/en/latest/specifications/core-metadata/): các trường như `Requires-Python` và `Requires-Dist`.
- [The pyproject.toml specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/): metadata dự án, build system và khai báo scripts.
- [Entry points specification](https://packaging.python.org/en/latest/specifications/entry-points/): cơ chế điểm vào và console scripts.
- [importlib.resources](https://docs.python.org/3/library/importlib.resources.html): truy cập tài nguyên gắn với package.
