# Kiểm soát tệp tạm, đường dẫn được phục vụ và quyền truy cập của ứng dụng Gradio

> **Trọng tâm bài học:** Kiểm soát đường đi của tệp từ vùng làm việc đến trình duyệt, đồng thời quản lý riêng vòng đời tệp nguồn và bản sao cache của Gradio. **Nguyên tắc cốt lõi:** Chỉ công bố dữ liệu đã được duyệt cho đúng đối tượng; quyền đọc của tiến trình, quyền phục vụ đường dẫn và quyền nghiệp vụ theo tài liệu là ba lớp kiểm soát khác nhau.

## Mục tiêu học tập

- Phân biệt tệp nguồn, tệp làm việc, cache và tài nguyên tĩnh.
- Chọn phạm vi `allowed_paths`, `blocked_paths` và vị trí cache phù hợp.
- Giữ tệp tồn tại đủ lâu cho quá trình tải, đồng thời xác định bên chịu trách nhiệm xóa.
- Thiết kế ứng dụng demo có đăng nhập mà không coi cache là kho tệp riêng của từng người.
- Lập tiêu chí kiểm tra cấu hình và dung lượng trước khi phát hành.

Một ứng dụng Gradio có thể chỉ gồm vài thành phần nhập liệu và một nút tải báo cáo, nhưng phía máy chủ vẫn tồn tại nhiều vùng dữ liệu: tệp người dùng gửi lên, tệp trung gian do Python tạo, bản sao trong cache, tài nguyên tĩnh và dữ liệu nội bộ. Việc một tệp nằm trên máy chủ không đồng nghĩa với việc tệp đó được phép xuất hiện trước trình duyệt.

Trong chương **Giao diện dữ liệu** của module xây dựng và phát hành ứng dụng Python, bài này tập trung vào ranh giới giữa xử lý dữ liệu và phân phối dữ liệu qua Gradio. Mục tiêu là thiết kế vòng đời tệp rõ ràng, mở đúng đường dẫn cần thiết và không nhầm đăng nhập với phân quyền từng tài liệu. Các ví dụ chỉ dùng dữ liệu giả lập, không chứa thông tin cá nhân hay bí mật thật.

## 1. Ba lớp quyền cần tách biệt

Xét một báo cáo tồn kho được Python tạo ra trên máy chủ. Có ba câu hỏi độc lập:

| Lớp kiểm soát | Câu hỏi cần trả lời | Cơ chế điển hình |
|---|---|---|
| Hệ điều hành | Tiến trình ứng dụng được đọc, ghi, xóa những gì? | Tài khoản dịch vụ, quyền thư mục, ACL, volume của container |
| Phục vụ tệp qua web | Gradio được phép cung cấp những tệp nào cho trình duyệt? | Cache, đường dẫn cho phép, đường dẫn chặn, tài nguyên tĩnh |
| Nghiệp vụ | Người đang yêu cầu có được nhận tài liệu này không? | Danh tính đã xác minh, quyền sở hữu, tổ chức, vai trò |

Một đường dẫn được Gradio cho phép không khiến Python có thêm quyền đọc ở hệ điều hành. Ngược lại, chặn một đường dẫn khỏi cơ chế phục vụ tệp không ngăn mã Python trong tiến trình đọc đường dẫn đó. Cũng không thể suy ra rằng người dùng A được phép tải tài liệu của B chỉ vì cả hai đăng nhập được vào ứng dụng.

Vì vậy, thiết kế nên bắt đầu bằng chính sách dữ liệu: **tệp nào dành cho toàn bộ người dùng ứng dụng, tệp nào chỉ dành cho một chủ thể, tệp nào tuyệt đối không được đưa ra giao diện**. Sau đó mới chọn thành phần Gradio và cấu hình đường dẫn.

## 2. Tệp đi từ Python đến trình duyệt như thế nào?

### 2.1. Nguồn tệp không chỉ là nút tải xuống

Tài liệu Gradio mô tả cache chứa cả tệp tải lên, một số tài nguyên cấu hình sẵn và tệp do callback trả về. Tệp trong cache có URL mà các người dùng của ứng dụng đang chạy có thể truy cập. Do đó, cache không phải vùng lưu trữ riêng theo tài khoản. [Gradio: Security and File Access](https://gradio.app/guides/file-access)

Luồng xuất báo cáo có thể hình dung như sau:

```mermaid
flowchart TD
    A["Dữ liệu nghiệp vụ giả lập"] --> B["Kiểm tra quyền và chọn dữ liệu"]
    B --> C["Xử lý trong vùng làm việc"]
    C --> D{"Được duyệt để chia sẻ cho mọi người dùng demo?"}
    D -->|Có| E["Tệp đầu ra dùng chung đã duyệt"]
    E --> F["Thành phần File và cache Gradio"]
    F --> G["Trình duyệt tải xuống"]
    D -->|Không| H["Giữ ở kho riêng và dùng backend kiểm tra quyền"]
```

Điểm quyết định nằm **trước khi** trả tệp cho thành phần đầu ra. Không nên đưa tài liệu riêng vào cache trước rồi mới dự định bổ sung kiểm tra quyền ở một nút khác.

Một hàm trả về chuỗi cho `gr.File` đang trả về thông tin để Gradio tìm và phân phối tệp, không đơn thuần là hiển thị văn bản. Nếu muốn hiện tên tài liệu như chữ thông thường, hãy dùng thành phần văn bản phù hợp. `gr.File` có thể dùng làm đầu vào tải tệp lên hoặc đầu ra tải tệp xuống. [Gradio: File](https://gradio.app/docs/gradio/file)

### 2.2. Không phải mọi tệp trong thư mục làm việc đều tự động công khai

Với callback trả đường dẫn, Gradio có quy tắc kiểm tra trước khi chuyển tệp vào cache, liên quan đến thư mục làm việc, thư mục tạm của hệ thống hoặc `allowed_paths`. Điều này không có nghĩa toàn bộ thư mục làm việc được liệt kê công khai. Tuy nhiên, không được nối một ô nhập văn bản tùy ý vào đầu ra tệp. [Gradio: quy tắc chuyển tệp vào cache](https://gradio.app/guides/file-access)

Hệ quả thiết kế là tránh đặt mã nguồn, cấu hình triển khai, dữ liệu nội bộ và tệp xuất dùng chung trong cùng một vùng. Tên bắt đầu bằng dấu chấm hay tên khó đoán cũng không phải chính sách bảo vệ dữ liệu.

### 2.3. Static không phải cache có thời gian sống ngắn

`gr.set_static_paths` phục vụ trực tiếp từ hệ thống tệp thay vì sao chép vào cache. Nếu khai báo một thư mục, toàn bộ tệp bên trong thuộc phạm vi tài nguyên tĩnh; lời gọi còn ảnh hưởng đến các ứng dụng Gradio trong cùng phiên trình thông dịch. Chỉ dùng cho tài nguyên đã được duyệt để chia sẻ, chẳng hạn ảnh minh họa hoặc tài liệu hướng dẫn dùng chung. [Gradio: set_static_paths](https://gradio.app/docs/gradio/set_static_paths)

Không chọn một thư mục làm static chỉ để tránh chi phí sao chép nếu thư mục đó đồng thời nhận tệp người dùng hoặc báo cáo riêng. Tối ưu dung lượng không được làm thay đổi đối tượng được quyền nhận dữ liệu.

## 3. Tổ chức vùng lưu trữ và phạm vi đường dẫn

### 3.1. Phân vùng theo mục đích

Một cách bố trí khi triển khai dịch vụ là:

```text
Vùng mã nguồn chỉ đọc
Vùng cấu hình nội bộ chỉ đọc đối với tài khoản dịch vụ
Vùng tài nguyên dùng chung đã được duyệt
Vùng runtime riêng cho ứng dụng
    ├── work/       tệp trung gian, không đăng ký phục vụ
    ├── exports/    chỉ các đầu ra đã được duyệt để chia sẻ
    └── cache/      cache Gradio, có chính sách dọn riêng
Kho tài liệu riêng theo người dùng hoặc tổ chức
    └── được truy cập qua backend có kiểm tra quyền
```

Đây là các **vai trò lưu trữ**, không phải yêu cầu tất cả phải là thư mục con của một gốc duy nhất. Với dữ liệu riêng, nên tách volume hoặc kho lưu trữ để việc công bố vùng `exports` không vô tình bao trùm dữ liệu đó.

`GRADIO_TEMP_DIR` cho phép chỉ định thư mục tạm của Gradio. Thiết lập biến này trước khi import và khởi tạo Gradio giúp cấu hình không phụ thuộc vào thứ tự tạo các component. Nó không thay cho cấu hình thư mục tạm của mọi thư viện Python khác. [Gradio: Environment Variables](https://gradio.app/guides/environment-variables)

### 3.2. Cho phép hẹp, chặn có chủ đích

`allowed_paths` nhận đường dẫn tuyệt đối của tệp hoặc thư mục. Cho phép một thư mục đồng nghĩa cho phép cả tệp trong các thư mục con. `blocked_paths` cũng dùng đường dẫn tuyệt đối và có độ ưu tiên cao hơn vùng cho phép. [Gradio: Blocks.launch](https://gradio.app/docs/gradio/blocks)

Áp dụng vào quyết định cấu hình:

| Nhu cầu | Lựa chọn nên ưu tiên | Lý do |
|---|---|---|
| Một mẫu CSV dùng chung | Cho phép đúng tệp mẫu | Không mở rộng quyền khi một tệp khác được thêm vào thư mục |
| Nhiều ảnh tài liệu đã duyệt | Vùng tài nguyên riêng, chỉ chứa ảnh được công bố | Dễ kiểm kê và quản lý thay đổi |
| Nhiều báo cáo công bố trong thời gian chạy | Vùng xuất riêng và quy trình duyệt trước khi ghi | Cần coi cả tệp sẽ được tạo sau này là thuộc phạm vi chia sẻ |
| Cấu hình, khóa dịch vụ, bản sao cơ sở dữ liệu | Đặt ngoài vùng phục vụ; chặn thêm khi thích hợp | Không dựa vào một danh sách chặn để bù cho phạm vi cho phép quá rộng |
| Báo cáo riêng của từng khách hàng | Backend tải xuống có kiểm tra quyền | Danh sách đường dẫn Gradio không biểu đạt quan hệ chủ sở hữu |

Danh sách chặn là lớp phòng vệ bổ sung. Không chọn toàn bộ ổ đĩa, thư mục nhà hoặc gốc repository làm vùng cho phép rồi cố liệt kê từng tệp nhạy cảm để chặn lại. Danh sách như vậy sẽ nhanh chóng lỗi thời khi có tệp mới.

Cũng cần kiểm kê biến môi trường `GRADIO_ALLOWED_PATHS` và `GRADIO_BLOCKED_PATHS` trong cấu hình dịch vụ. Hai biến này có thể chứa danh sách đường dẫn cấu hình ngoài mã nguồn. Không kết luận phạm vi phục vụ chỉ bằng việc đọc một lời gọi `launch()`. [Gradio: biến môi trường đường dẫn](https://gradio.app/guides/environment-variables)

### 3.3. Dùng mã tài liệu, không dùng đường dẫn do người dùng chọn

Đầu vào nghiệp vụ nên là mã như `inventory-demo`, sau đó máy chủ ánh xạ mã đó sang tệp đã biết. Với dữ liệu thật, thao tác ánh xạ còn phải kiểm tra người yêu cầu thuộc đúng tổ chức hoặc có quyền đối với bản ghi.

Khi cần xác minh một tệp nằm trong vùng xuất, dùng đối tượng `Path` và quan hệ đường dẫn sau khi phân giải, không dùng so sánh tiền tố chuỗi. `Path.resolve()` phân giải liên kết tượng trưng; `is_relative_to()` kiểm tra quan hệ đường dẫn nhưng tự nó không truy cập hệ thống tệp để phân giải. [Python: pathlib](https://docs.python.org/3/library/pathlib.html)

Các kiểm tra đó không thay thế quyền hệ điều hành. Nếu bên không tin cậy có thể thay đổi thư mục hoặc liên kết trong lúc ứng dụng kiểm tra và mở tệp, một lần kiểm tra đường dẫn chưa tạo ra ranh giới an toàn hoàn chỉnh. Cách đơn giản hơn cho demo là dùng thư mục do chính tiến trình tạo, không cho người dùng khác ghi vào và không nhận cấu trúc thư mục từ phía trình duyệt.

## 4. Vòng đời tệp: tạo, đóng, phục vụ, xóa

### 4.1. Tệp nguồn và bản sao cache là hai đối tượng cần quản lý

Một tác vụ có thể tạo ra đồng thời:

1. Tệp tải lên trong vùng do framework quản lý.
2. Bản làm việc do ứng dụng tạo để xử lý.
3. Tệp kết quả gốc do ứng dụng xuất ra.
4. Bản sao cache dùng để phân phối kết quả.
5. Bản người dùng đã tải về, nằm ngoài quyền kiểm soát của máy chủ.

Lập bảng trách nhiệm cho từng loại trước khi viết chức năng xóa:

| Loại tệp | Bên quản lý | Mốc giữ lại dự kiến |
|---|---|---|
| Trung gian của một tác vụ | Mã xử lý tác vụ | Đến khi tác vụ hoàn tất hoặc thất bại |
| Kết quả gốc trong vùng xuất | Ứng dụng hoặc worker | Đủ để chuyển giao và đáp ứng chính sách sản phẩm |
| Cache Gradio | Cấu hình cache và vận hành | Một khoảng giữ lại có chủ đích |
| Tài nguyên tĩnh | Quy trình phát hành | Đến khi phiên bản tài nguyên bị thay thế |
| Tài liệu lưu trữ dài hạn | Backend lưu trữ | Theo chính sách dữ liệu nghiệp vụ |

Không mặc định rằng xóa tệp gốc sẽ xóa bản sao cache, hoặc xóa cache sẽ xóa mọi thư mục mà ứng dụng tự tạo.

### 4.2. Không xóa trước khi thành phần đầu ra kịp đọc

Callback thường kết thúc trước khi người dùng nhấn tải xuống. Nếu tệp bị xóa ngay khi callback trả đường dẫn, quá trình xử lý đầu ra có thể không còn dữ liệu để đọc. Tệp cần tồn tại qua bước chuyển giao cho framework, không chỉ qua thời điểm ghi xong.

`TemporaryDirectory` xóa nội dung khi context kết thúc; `NamedTemporaryFile` có tùy chọn kiểm soát xóa khi đóng. Việc mở lại tệp theo tên còn có khác biệt giữa các nền tảng, vì vậy nên đóng handle ghi trước khi giao đường dẫn cho thành phần khác. [Python: tempfile](https://docs.python.org/3/library/tempfile.html)

Có hai chiến lược thường dùng:

- **Vùng làm việc theo tác vụ:** đóng và xóa trung gian khi xử lý xong; chỉ giữ đầu ra cần bàn giao.
- **Vùng runtime theo tiến trình:** dùng cho demo nhỏ hoặc fixture cố định; giữ đến khi máy chủ dừng, cộng thêm cơ chế dọn phần còn sót sau sự cố trong môi trường triển khai.

Không đặt `TemporaryDirectory` chỉ quanh phần ghi bên trong callback rồi trả đường dẫn ra ngoài context đó. Với tệp tải xuống, lựa chọn thời điểm kết thúc context phải gắn với vòng đời phục vụ.

### 4.3. Dọn cache có chu kỳ, không phải thời hạn thu hồi tuyệt đối

`delete_cache=(frequency, age)` trên `gr.Blocks` dùng đơn vị giây: ứng dụng kiểm tra định kỳ và xóa tệp cache đủ tuổi. Ví dụ `(60, 600)` diễn đạt ý định kiểm tra mỗi phút và dọn tệp cũ hơn mười phút. Đây không phải bộ hẹn giờ xóa chính xác tại giây thứ 600. [Gradio: Resource Cleanup](https://gradio.app/guides/resource-cleanup)

Chọn thời gian giữ đủ cho tác vụ đang chờ, thời gian xử lý và cửa sổ tải xuống mong muốn. Đặt quá ngắn gây liên kết hết hiệu lực khi người dùng còn làm việc; đặt quá dài làm tăng dung lượng và thời gian lưu dữ liệu. Đừng dùng chu kỳ dọn cache để hứa rằng một tài liệu đã được thu hồi khỏi mọi nơi.

Sự kiện đóng trang có thể hỗ trợ dọn tài nguyên, nhưng không nên là cơ chế duy nhất: trình duyệt mất mạng, tiến trình bị kết thúc đột ngột hoặc máy chủ khởi động lại đều cần được tính đến. Vùng runtime tùy chỉnh phải có cách dọn riêng, không được giả định `delete_cache` quản lý toàn bộ nó.

## 5. Sản phẩm mẫu: tải một báo cáo tồn kho giả lập

Ví dụ sau dành cho chạy dưới dạng **script Python trong terminal**, không dùng notebook, chế độ tự nạp lại hoặc nhiều worker. Giả định môi trường đã cài một phiên bản Gradio được dự án khóa và đã đối chiếu với tài liệu API tương ứng. Python 3.10 trở lên hỗ trợ các phép kiểm tra đường dẫn dùng trong ví dụ; hãy chọn phiên bản Python mà bản Gradio của dự án hỗ trợ.

Chính sách của demo:

- Mọi người được cấp tài khoản demo đều được nhận cùng một CSV giả lập.
- Không có thành phần nhận đường dẫn cục bộ hay nhận tệp người dùng tải lên.
- Chỉ cho phép thêm đúng tệp CSV cần phân phối, không mở cả vùng runtime.
- Cache nằm trong thư mục riêng của lần chạy.
- Một tệp đánh dấu nội bộ hoàn toàn vô hại được đặt trong vùng chặn để minh họa cấu trúc, không chứa bí mật thật.
- Thông tin đăng nhập được nhập ở terminal, không ghi vào mã nguồn hoặc tệp dữ liệu.

Kịch bản đầu-cuối: người vận hành lưu mã dưới tên `report_demo.py`, chạy `python report_demo.py` trong môi trường đã cài Gradio và nhập tài khoản thử ở terminal. Người học mở địa chỉ loopback mà máy chủ thông báo, đăng nhập bằng tài khoản đó, chọn mã `inventory-demo`, nhấn nút và tải CSV. Đầu vào nghiệp vụ gồm hai bản ghi `SKU-DEMO-A: 12` và `SKU-DEMO-B: 7`; đầu ra phải có đúng hai dòng dữ liệu bên dưới. Khi kết thúc demo bình thường, máy chủ đóng trước khi vùng runtime của lần chạy được dọn.

```python
import csv
import os
import tempfile
from getpass import getpass
from pathlib import Path


def main():
    username = input("Tài khoản demo: ").strip()
    password = getpass("Mật khẩu demo cho lần chạy này: ")
    if not username or not password:
        raise SystemExit("Cần tài khoản và mật khẩu không rỗng.")

    # Context sống cùng máy chủ, không kết thúc trong callback.
    with tempfile.TemporaryDirectory(prefix="gradio-training-") as run_dir:
        root = Path(run_dir).resolve()
        cache_dir = root / "cache"
        export_dir = root / "exports"
        private_dir = root / "private"
        for directory in (cache_dir, export_dir, private_dir):
            directory.mkdir(mode=0o700)

        # Thiết lập trước khi import và khởi tạo các component.
        os.environ["GRADIO_TEMP_DIR"] = str(cache_dir)
        import gradio as gr

        (private_dir / "internal-fixture.txt").write_text(
            "FIXTURE_ONLY: không chứa dữ liệu thật.\n",
            encoding="utf-8",
        )

        report_path = export_dir / "inventory-demo.csv"
        with report_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["sku", "quantity"])
            writer.writerow(["SKU-DEMO-A", 12])
            writer.writerow(["SKU-DEMO-B", 7])

        # Mã nghiệp vụ → tệp do máy chủ tạo; không nhận đường dẫn từ UI.
        reports = {"inventory-demo": report_path}

        def get_report(report_id: str):
            selected = reports.get(report_id)
            if selected is None:
                raise gr.Error("Không có báo cáo demo này.")

            try:
                selected = selected.resolve(strict=True)
            except OSError:
                raise gr.Error("Báo cáo hiện không sẵn sàng.") from None
            if not selected.is_relative_to(export_dir):
                raise gr.Error("Báo cáo không nằm trong vùng xuất.")
            if not selected.is_file():
                raise gr.Error("Báo cáo hiện không sẵn sàng.")
            return str(selected)

        with gr.Blocks(delete_cache=(60, 600)) as demo:
            gr.Markdown(
                "# Báo cáo tồn kho giả lập\n"
                "Mọi tài khoản của demo đều được tải cùng báo cáo này."
            )
            report_id = gr.Dropdown(
                choices=["inventory-demo"],
                value="inventory-demo",
                label="Mã báo cáo",
            )
            button = gr.Button("Chuẩn bị tệp tải xuống")
            result = gr.File(label="CSV giả lập", interactive=False)
            button.click(get_report, inputs=report_id, outputs=result)

        try:
            demo.launch(
                server_name="127.0.0.1",
                share=False,
                auth=(username, password),
                allowed_paths=[str(report_path)],
                blocked_paths=[str(private_dir)],
                max_file_size="2mb",
                show_error=False,
            )
        finally:
            demo.close()


if __name__ == "__main__":
    main()
```

Kết quả dự kiến sau khi đăng nhập và nhấn nút là tệp có nội dung:

```csv
sku,quantity
SKU-DEMO-A,12
SKU-DEMO-B,7
```

Hai dòng có tổng số lượng là **19**. Đây chỉ là dữ liệu kiểm tra tính đúng của luồng xuất, không phải dữ liệu hàng hóa thực tế.

### Giải thích các ranh giới của ví dụ

- `allowed_paths` chỉ thêm quyền phục vụ đúng CSV. Nó không biến cache thành vùng riêng theo người dùng và không vô hiệu hóa những cơ chế phục vụ mặc định khác.
- `blocked_paths` nêu rõ vùng nội bộ không được phục vụ. Quyền đọc của mã Python đối với vùng đó vẫn là câu chuyện khác.
- Danh sách mã báo cáo được kiểm tra lại trong callback, không dựa hoàn toàn vào các lựa chọn đang hiển thị trong dropdown.
- Việc phân giải và kiểm tra đường dẫn chỉ là lớp kiểm tra bổ sung; vùng runtime trong ví dụ do tiến trình sở hữu và không được chia sẻ quyền ghi cho bên khác.
- `TemporaryDirectory` bao quanh toàn bộ máy chủ. `demo.close()` chạy trước khi rời context, giúp kết thúc sử dụng tệp trước bước dọn thư mục.
- `delete_cache` dọn cache theo chu kỳ; CSV nguồn nhỏ, cố định được giữ đến khi kết thúc demo. Không nên sao chép chiến lược giữ mọi đầu ra đến lúc dừng máy chủ cho ứng dụng tạo hàng nghìn báo cáo.
- `mode=0o700` thể hiện ý định hạn chế quyền thư mục trên hệ POSIX. Khi triển khai Windows, phải cấu hình và xác minh ACL tương ứng; không xem các bit mode là giải pháp đa nền tảng đầy đủ.

`server_name="127.0.0.1"` giới hạn địa chỉ lắng nghe của ví dụ ở loopback. Điều đó không thay thế kiểm soát proxy, tunnel hoặc cấu hình nền tảng triển khai. Các tham số khởi chạy cần được đánh giá trong toàn bộ đường đi mạng của dịch vụ. [Gradio: cấu hình máy chủ](https://gradio.app/docs/gradio/blocks)

Mật khẩu ở đây chỉ là cổng đăng nhập đơn giản phục vụ bài học. Với dịch vụ chạy không tương tác, sử dụng cách cung cấp thông tin xác thực và quản lý danh tính của môi trường triển khai, không thêm mật khẩu mặc định vào mã để bỏ qua bước nhập.

**Nhánh ngoại lệ:** Nếu mã báo cáo không nằm trong danh mục máy chủ, callback dừng với thông báo “Không có báo cáo demo này”, không tạo đường dẫn từ chuỗi đầu vào. Nếu fixture nguồn không còn sẵn sàng khi phân giải đường dẫn, nhánh `except OSError` trả thông báo chung thay vì đưa lỗi hệ thống tệp ra giao diện. Các trường hợp này chỉ được kiểm chứng trong môi trường fixture do nhóm sở hữu; không sử dụng tài liệu thật để thử phạm vi phục vụ.

## 6. Đăng nhập không tạo phân quyền tệp theo tài khoản

### 6.1. Phân biệt authentication và authorization

- **Xác thực:** hệ thống biết người đang truy cập là ai.
- **Phân quyền:** hệ thống quyết định người đó được thao tác trên tài nguyên nào.

`auth` có thể đặt cổng đăng nhập cho ứng dụng. Khi gắn Gradio vào FastAPI, `auth_dependency` có thể tích hợp với hệ thống xác thực ngoài bằng cách trả về danh tính hoặc từ chối truy cập; không dùng đồng thời với `auth`. [Gradio: mount_gradio_app](https://gradio.app/docs/gradio/mount_gradio_app)

Các cơ chế này không tự biểu đạt quy tắc “nhân viên chi nhánh A chỉ được tải báo cáo A”. Một ứng dụng cho người dùng tải dữ liệu riêng cần thiết kế thêm kiểm tra quyền đối với từng tài nguyên, không chỉ đối với callback chuẩn bị dữ liệu.

Đặc biệt, việc lưu một đường dẫn trong `gr.State`, gắn mã phiên vào tên thư mục, dùng tên tệp ngẫu nhiên hoặc ẩn nút tải không chứng minh rằng tệp được cách ly theo tài khoản. Những biện pháp đó có thể hữu ích cho tổ chức trạng thái hoặc tránh đụng tên, nhưng không phải quyền truy cập.

### 6.2. Kiến trúc cho báo cáo riêng

```text
Giao diện Gradio
    → gửi mã báo cáo theo nghiệp vụ
    → backend xác minh danh tính từ phiên đáng tin cậy
    → backend kiểm tra quyền với báo cáo và tổ chức
    → backend đọc từ kho riêng
    → cơ chế tải xuống được bảo vệ tương ứng
```

Trong kiến trúc này, không đưa bản riêng vào `gr.File` hoặc cache dùng chung chỉ để lấy một liên kết tiện lợi. Có thể dùng endpoint tải xuống riêng kiểm tra quyền trên mỗi yêu cầu, hoặc cơ chế cấp quyền tải có thời hạn của kho đối tượng sau khi kiểm tra quyền. Dù chọn cách nào, cần xác định rõ ai có thể dùng liên kết, thời gian hiệu lực, khả năng thu hồi và chính sách ghi log. Nếu liên kết trao quyền cho bất kỳ người giữ nó, phải coi bản thân liên kết là dữ liệu nhạy cảm.

Khi mount Gradio vào ứng dụng ASGI, chính sách của ứng dụng cha, vùng mount và endpoint tải riêng phải thống nhất. Không mặc định một middleware chỉ bảo vệ trang giao diện sẽ bao phủ mọi đường truy cập tệp của hệ thống.

## 7. Tệp tải lên và giới hạn tài nguyên

Không có upload trong demo là một lựa chọn giảm phạm vi, không phải hạn chế bắt buộc của Gradio. Nếu bổ sung nhận CSV:

- Dùng thành phần đầu vào đúng mục đích; không yêu cầu người dùng nhập đường dẫn trên máy chủ.
- Khai báo loại tệp mong muốn để hướng dẫn thao tác, rồi kiểm tra nội dung ở máy chủ: encoding, tên cột, số dòng, số cột, kiểu dữ liệu và giới hạn kích thước trường.
- Không coi phần mở rộng hoặc MIME do phía gửi cung cấp là bằng chứng nội dung hợp lệ.
- Chỉ hỗ trợ định dạng thực sự cần; không tự mở rộng sang giải nén hay các dạng tuần tự hóa có khả năng thực thi mã.
- Tạo tên lưu nội bộ tại máy chủ; giữ tên gốc làm nhãn nếu cần, không dùng nó làm quyền chọn vị trí ghi.
- Không ghi đè lên đầu vào khi có thể còn callback khác đang đọc; tạo bản làm việc riêng với vòng đời rõ ràng.

`max_file_size` giới hạn kích thước **mỗi tệp tải lên**, không phải hạn mức tổng dung lượng theo tài khoản hoặc toàn dịch vụ. Có thể đặt bằng chuỗi đơn vị như trong demo. [Gradio: giới hạn upload](https://gradio.app/docs/gradio/server)

Vẫn cần giới hạn số tệp, số tác vụ đồng thời, thời gian xử lý, dung lượng đầu ra và tổng dung lượng runtime. Một tệp đầu vào nhỏ vẫn có thể sinh đầu ra lớn; dọn cache không thay thế quota.

Ví dụ ước lượng độc lập: nếu mỗi phút có 4 báo cáo mới, mỗi báo cáo tạo 10 MiB đầu ra gốc và 10 MiB bản cache, giữ cả hai trong 15 phút thì riêng phần này cần khoảng `4 × 20 × 15 = 1.200 MiB` cho một tiến trình ở trạng thái ổn định. Chưa tính đầu vào, tệp trung gian, độ trễ dọn, dung lượng dự phòng và các bản sao dịch vụ. Đây là phép ước lượng bảo thủ, không mặc định cache luôn khử trùng lặp được.

Nên theo dõi dung lượng, số inode nếu phù hợp với hệ thống tệp, số lần xóa thất bại, thời gian chờ tác vụ và tốc độ tăng của vùng runtime. Khi gần hết chỗ, ứng dụng cần từ chối tác vụ mới bằng thông báo rõ ràng thay vì tiếp tục nhận đến khi mọi thao tác ghi đều lỗi.

## 8. Kiểm tra an toàn bằng fixture trước khi phát hành

Chỉ thực hiện trên ứng dụng do bạn quản lý và dữ liệu thử không nhạy cảm. Bảng dưới đây là tiêu chí nghiệm thu hành vi mong muốn, không phải hướng dẫn dò tìm lỗ hổng.

| Hạng mục | Cách kiểm tra có kiểm soát | Kết quả mong đợi |
|---|---|---|
| Đăng nhập | Mở trang demo trong phiên trình duyệt mới, sau đó đăng nhập bằng tài khoản thử | Có cổng đăng nhập và thao tác hợp lệ sau xác thực |
| Nội dung đầu ra | Tải CSV bằng nút của ứng dụng | Đúng hai dòng fixture, tổng số lượng 19 |
| Phạm vi chia sẻ | Đọc cấu hình đã triển khai và danh mục tệp thuộc vùng xuất | Chỉ dữ liệu được duyệt; không có tệp nội bộ hoặc bản sao cơ sở dữ liệu |
| Biến môi trường | Kiểm tra các biến đường dẫn và chia sẻ của dịch vụ | Không còn cấu hình rộng từ môi trường phát triển |
| Vòng đời nguồn | Dùng log vận hành hoặc công cụ quản trị thư mục runtime của fixture | Nguồn tồn tại trong thời gian phục vụ, được dọn khi kết thúc demo bình thường |
| Cache | Quan sát vùng cache fixture qua hơn một chu kỳ giữ và dọn | Tệp cũ đủ điều kiện được dọn; không dựa vào thời điểm tuyệt đối |
| Dung lượng | Chạy khối lượng công việc thử đã giới hạn | Vùng lưu trữ không tăng vượt ngân sách đã tính |
| Phân quyền nghiệp vụ | Nếu có backend riêng, kiểm thử bằng hai tài khoản và bản ghi giả thuộc hai tổ chức | Chính sách backend cho phép đúng chủ thể, không đưa tài liệu riêng vào cache chung |

Nếu dự án yêu cầu báo cáo riêng mà thiết kế hiện tại vẫn trả tệp qua cache chung, kết luận nghiệm thu phải là **cần đổi kiến trúc phân phối**, không phải chỉ thêm một kiểm tra ở giao diện.

## Lỗi thường gặp và cách sửa

Khi xử lý lỗi, trước hết xác định lỗi thuộc lớp hệ điều hành, phục vụ tệp hay nghiệp vụ. Không dùng một thay đổi ở lớp này để che đi thiếu sót của lớp khác.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Không ghi được CSV dù đã thêm `allowed_paths` | Quyền phục vụ không cấp quyền ghi cho tiến trình; volume chỉ đọc, hết chỗ hoặc ACL sai vẫn làm thao tác thất bại | Kiểm tra tài khoản dịch vụ, quyền ghi vào đúng vùng runtime, trạng thái volume và dung lượng; chỉ cấp quyền cần thiết, không mở rộng vùng phục vụ |
| Callback trả đường dẫn nhưng đầu ra không đọc được | Handle ghi còn mở hoặc `TemporaryDirectory` đã kết thúc ngay trong callback; tệp chưa sẵn sàng hoặc đã bị xóa trước chuyển giao | Đóng handle trước khi trả đường dẫn; giữ context nguồn qua thời gian máy chủ cần dùng như ví dụ, hoặc thiết kế lịch dọn nguồn riêng theo tác vụ |
| Tệp dùng chung hợp lệ bị chặn, rồi mở cả repository để chữa | Đường dẫn chưa tuyệt đối hoặc nằm dưới vùng chặn; mở rộng toàn cây làm thêm dữ liệu không được duyệt vào phạm vi phục vụ | Đối chiếu đường dẫn đã phân giải và giao nhau allow/block; chuyển đúng fixture công bố sang vùng xuất riêng, cho phép đúng tệp cần thiết và giữ vùng nội bộ bị chặn |
| Coi đăng nhập hoặc tên tệp ngẫu nhiên là cách ly báo cáo cửa hàng | Xác thực không biểu đạt quyền sở hữu; cache không phải kho riêng theo tài khoản | Không đưa báo cáo riêng vào cache chung; dùng backend lấy danh tính đáng tin cậy và kiểm tra quyền ở cả lúc tạo lẫn mỗi yêu cầu tải |
| Dung lượng vẫn tăng sau khi cache được dọn | `delete_cache` không quản lý mọi bản gốc và trung gian do ứng dụng tạo | Lập danh mục nguồn, trung gian, cache và bên chịu trách nhiệm; thêm lịch dọn vùng ứng dụng và phần còn sót sau sự cố, theo dõi dung lượng từng vùng |
| Liên kết không còn dùng được khi người học còn làm việc, hoặc hứa xóa đúng giây thứ 600 | Hạn giữ không đủ cho hàng đợi và thời gian tải; chu kỳ dọn không phải bộ hẹn giờ chính xác | Tách thời hạn nguồn và cache; chọn cửa sổ giữ có dự phòng, thông báo rõ thời hạn và quan sát qua nhiều chu kỳ trên fixture |
| Đăng ký thư mục runtime làm static để tiết kiệm bản sao | Tài nguyên static được phục vụ trực tiếp; thư mục còn nhận tệp mới nên phạm vi công bố có thể thay đổi ngoài ý định | Chỉ đăng ký vùng tài nguyên dùng chung đã duyệt và không nhận dữ liệu người dùng; không dùng static thay cho chính sách quản lý báo cáo |
| Chỉ đặt `max_file_size` rồi coi dung lượng toàn dịch vụ đã được giới hạn | Giới hạn từng tệp upload không chặn nhiều tác vụ hoặc đầu ra lớn; dịch vụ vẫn có thể hết dung lượng | Thêm hạn mức tổng runtime, số tệp, đồng thời, thời gian xử lý và kích thước đầu ra; từ chối nhận tác vụ mới khi chạm ngưỡng đã định |

Không sửa lỗi phục vụ tệp bằng cách mở toàn bộ thư mục dự án hoặc tắt các lớp kiểm soát. Log phía máy chủ nên đủ truy vết bằng mã tác vụ, trạng thái và loại lỗi, nhưng không chứa mật khẩu, nội dung tệp, liên kết tải riêng hay đường dẫn nội bộ không cần thiết.

## Bài thực hành

Chỉ dùng tên và nội dung giả lập dưới đây trong môi trường do bạn quản lý. Các bài độc lập, tăng dần từ phân loại đến thiết kế tổng hợp; không cần đưa dữ liệu thật vào ứng dụng.

### Bài 1. Phân loại và chọn phạm vi phục vụ

Đầu vào là năm fixture: `guide.txt` dành cho mọi tài khoản demo; `inventory-demo.csv` là báo cáo dùng chung đã duyệt; `normalized.csv` là tệp trung gian; `internal-fixture.txt` là ghi chú nội bộ vô hại; `store-demo.csv` mô phỏng báo cáo chỉ dành cho một cửa hàng. Không tệp nào chứa dữ liệu thật.

Đầu ra: lập bảng năm dòng nêu vùng lưu trữ, có được đưa vào cơ chế phục vụ chung của Gradio hay không, và bên chịu trách nhiệm dọn. Chọn phạm vi `allowed_paths` cho CSV dùng chung, nêu cách xử lý tài liệu hướng dẫn và vùng cần chặn; không cần viết một ứng dụng mới.

### Bài 2. Sửa vòng đời nguồn và cache

Một callback tạo CSV hai dòng fixture trong `TemporaryDirectory`, đóng handle, trả đường dẫn rồi rời context ngay. Người dùng dự kiến tải trong vòng 10 phút. Cache đặt `delete_cache=(60, 600)`.

Đầu ra: mô tả ít nhất năm bước từ tạo đến dọn, chỉ ra chỗ sai và đề xuất vòng đời thay thế cho demo một tiến trình. Phân biệt thời điểm xóa nguồn, thời điểm dọn cache và điều kiện khởi chạy lại sau sự cố; giải thích vì sao cấu hình cache không tự sửa được lỗi nguồn bị xóa sớm.

### Bài 3. Nghiệm thu ngân sách dung lượng

Đầu vào độc lập: 4 báo cáo/phút, mỗi báo cáo có 10 MiB nguồn và 10 MiB cache; cả hai được giữ 15 phút. Các tệp khác chiếm cố định 256 MiB. Ngân sách runtime là 1.536 MiB, phải để trống ít nhất 20% ngân sách. Giả định không khử trùng lặp và chưa tính độ trễ dọn.

Đầu ra: tính lượng báo cáo lưu giữ, tổng sử dụng và phần vượt mức cho phép. Kết luận có được nghiệm thu cấu hình này không; đề xuất hai biện pháp khác nhau để giảm rủi ro mà không công bố thêm dữ liệu hoặc coi `max_file_size` là hạn mức tổng.

### Bài 4. Thiết kế tổng hợp cho nhiều cửa hàng

Một nhóm có ứng dụng Gradio gồm tài liệu hướng dẫn chung, chức năng tạo báo cáo doanh số riêng theo cửa hàng và chức năng nhận CSV đầu vào. Họ dự định đặt tất cả trong một thư mục runtime rồi cho phép phục vụ cả thư mục đó. Cache được dọn mỗi 5 phút, tệp cũ hơn 1 giờ được xóa.

Đầu ra là bản thiết kế gồm năm phần, chỉ dùng tài khoản và bản ghi cửa hàng giả lập khi nghiệm thu:

1. Cách tách vùng lưu trữ và phạm vi được phục vụ cho từng loại dữ liệu.
2. Vị trí kiểm tra quyền đối với báo cáo của cửa hàng.
3. Chính sách giữ lại cho đầu vào, trung gian, kết quả gốc và cache.
4. Các giới hạn còn thiếu ngoài chu kỳ dọn cache.
5. Ba bằng chứng cần có trước khi cho người dùng thật truy cập.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một phương án đạt yêu cầu:

| Fixture | Vùng và phạm vi chia sẻ | Trách nhiệm dọn |
|---|---|---|
| `guide.txt` | Vùng tài nguyên đã duyệt; có thể phục vụ chung bằng cấu hình hẹp | Quy trình phát hành thay thế tài liệu cũ |
| `inventory-demo.csv` | Vùng xuất riêng; cho phép đúng đường dẫn tuyệt đối của tệp | Ứng dụng giữ nguồn đủ lâu và dọn; Gradio có chính sách dọn bản cache riêng |
| `normalized.csv` | Vùng làm việc, không đăng ký phục vụ chung | Tác vụ xử lý dọn khi hoàn tất hoặc thất bại |
| `internal-fixture.txt` | Vùng nội bộ ngoài vùng công bố, thêm vào `blocked_paths` qua đường dẫn tuyệt đối của vùng đó | Ứng dụng hoặc vận hành quản lý |
| `store-demo.csv` | Kho riêng; không đưa vào cache hoặc static dùng chung | Backend quản lý theo chính sách tài liệu riêng |

`allowed_paths` cho CSV là danh sách chứa đúng tệp đã duyệt, không phải toàn bộ thư mục chứa cả năm fixture. Tài liệu hướng dẫn có thể được cho phép riêng hoặc đặt trong vùng static chỉ chứa tài nguyên đã duyệt. Cách tách này khiến tệp mới ở vùng nội bộ không tự đi vào phạm vi công bố; cache vẫn phải được xem là vùng chia sẻ chứ không phải quyền riêng từng người.

**Bài 2.** Trình tự thay thế cho demo nhỏ: (1) mở context runtime ở cấp `main`; (2) tạo các vùng làm việc, xuất và cache; (3) ghi và đóng CSV; (4) callback chỉ trả đường dẫn nguồn còn tồn tại từ danh mục máy chủ để framework chuyển giao; (5) giữ máy chủ và nguồn trong cửa sổ phục vụ; (6) đóng máy chủ trước khi rời context dọn nguồn. Cache có lịch dọn riêng và cửa sổ giữ phải xét cả thời gian chờ, không chỉ thời điểm callback chạy. Lỗi ban đầu nằm ở việc nguồn bị xóa trước bước framework đọc, nên thay tuổi cache không thể khôi phục nguồn. Sau sự cố, vận hành kiểm kê phần runtime còn sót thuộc các lần chạy đã kết thúc rồi dọn theo chính sách; không xóa lẫn vùng của tiến trình đang chạy. Chỉ khởi chạy lại khi vùng runtime mới ghi được, đủ ngân sách dung lượng và phạm vi phục vụ đã được kiểm kê; không tự công bố lại vùng cũ. Cấu hình `(60, 600)` cũng không bảo đảm mỗi người luôn có đủ đúng 10 phút tải kể từ lúc họ nhìn thấy liên kết.

**Bài 3.** Có `4 × 15 = 60` báo cáo giữ đồng thời, chiếm `60 × 20 = 1.200 MiB`; cộng tệp khác thành `1.456 MiB`. Mức sử dụng tối đa là `1.536 × 80% = 1.228,8 MiB`, nên vượt `227,2 MiB` và **chưa được nghiệm thu**. Đây còn là ước lượng chưa tính độ trễ dọn. Hai hướng xử lý: giảm lượng công việc được nhận bằng quota/backpressure và điều chỉnh thời gian giữ riêng cho nguồn/cache theo nhu cầu tải đã xác định. Ví dụ giảm xuống 3 báo cáo/phút cho 15 phút tạo `900 + 256 = 1.156 MiB`, nằm dưới mức tính toán nhưng vẫn phải kiểm chứng độ trễ, tải đồng thời và khoảng dự phòng thực tế. Tăng ngân sách lưu trữ cũng là phương án vận hành, không thay thế việc đặt hạn mức và dọn tệp.

**Bài 4.** Năm phần tương ứng yêu cầu:

1. Tài liệu chung có vùng riêng đã duyệt. Dữ liệu cửa hàng ở kho riêng, không nằm dưới thư mục được công bố và không đưa vào cache dùng chung. CSV upload có quy trình tiếp nhận, kiểm tra và giữ lại phù hợp với mức độ nhạy cảm; không coi upload là vùng riêng mặc định. Việc tách vùng khiến cấu hình phục vụ chung không bao trùm báo cáo riêng.
2. Backend lấy danh tính đáng tin cậy, đối chiếu quyền của cửa hàng khi yêu cầu tạo và khi yêu cầu tải tài liệu. Mã cửa hàng do giao diện gửi không tự chứng minh quyền sở hữu, nên chỉ kiểm tra ở nút tạo là chưa đủ.
3. Trung gian kết thúc theo tác vụ; nguồn đầu ra có hạn giữ riêng; cache có cấu hình dọn; phần còn sót sau sự cố có cơ chế vận hành. Không hứa rằng xóa máy chủ sẽ xóa được bản tải về vì bản đó nằm ngoài quyền quản lý của dịch vụ.
4. Cần hạn mức mỗi tệp, tổng dung lượng, số tác vụ, thời gian xử lý và kích thước đầu ra. Chu kỳ `(300, 3600)` chỉ mô tả dọn cache định kỳ, không cung cấp các hạn mức đó.
5. Ba bằng chứng có thể gồm danh mục đường dẫn đã triển khai, kiểm thử backend bằng hai tổ chức giả lập và quan sát vòng đời/dung lượng qua một đợt tải thử được giới hạn. Chúng lần lượt chứng minh phạm vi công bố, chính sách theo tài nguyên và tính bền vững vận hành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cho phép một đường dẫn trong Gradio không giải quyết lỗi quyền ghi ở hệ điều hành?
2. Vì sao đăng nhập thành công chưa chứng minh người dùng được nhận mọi báo cáo?
3. Điều gì xảy ra về chính sách phục vụ nếu một tệp nằm trong cả vùng cho phép và vùng chặn?
4. Tài nguyên static khác bản sao cache ở điểm nào liên quan đến việc dọn và phạm vi công bố?
5. Có thể hứa tệp biến mất đúng giây thứ 600 chỉ từ `delete_cache=(60, 600)` không? Vì sao?
6. Vì sao `max_file_size` không phải hạn mức dung lượng toàn dịch vụ?
7. Vì sao không kiểm tra vùng xuất bằng tiền tố chuỗi, và `Path.resolve()` có đủ thay thế quyền hệ điều hành không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. `allowed_paths` điều khiển phạm vi phục vụ tệp cho trình duyệt, không cấp quyền ghi cho tài khoản tiến trình. Cần kiểm tra quyền/ACL, trạng thái volume và dung lượng ở lớp hệ điều hành.
2. Đăng nhập xác minh danh tính, còn quyền nhận báo cáo phụ thuộc tài nguyên, tổ chức và chính sách nghiệp vụ. Cache chung không tự tạo quan hệ chủ sở hữu nên tài liệu riêng cần đường tải kiểm tra quyền riêng.
3. `blocked_paths` có ưu tiên cao hơn. Cần xem lại cách tách vùng và ý định công bố, không sửa bằng cách mở rộng cho phép toàn bộ cây thư mục.
4. Static phục vụ trực tiếp từ đường dẫn đã đăng ký, không phải bản sao cache có chính sách dọn tương ứng. Đăng ký một thư mục static công bố phạm vi tệp trong đó; quy trình phát hành phải kiểm kê và quản lý tài nguyên đó riêng.
5. Không. `60` là chu kỳ kiểm tra, `600` là tuổi đủ điều kiện dọn; thời điểm thực tế còn phụ thuộc lịch chạy. Cấu hình này cũng không thu hồi được bản đã tải về hay mọi bản gốc của ứng dụng.
6. Nó giới hạn từng tệp tải lên, không cộng tổng upload, đầu ra và cache của nhiều tác vụ. Cần thêm quota dung lượng và giới hạn đồng thời, số tệp, thời gian cùng kích thước đầu ra.
7. Tiền tố ký tự không biểu đạt quan hệ cha-con của đường dẫn. Phân giải rồi dùng quan hệ đường dẫn giúp kiểm tra đúng mục đích hơn, nhưng không ngăn bên có quyền ghi thay đổi vùng lưu trữ trong lúc xử lý; vẫn phải hạn chế quyền ghi và dùng vùng do tiến trình quản lý.

</details>

## Checklist trước khi xuất bản

- [ ] Có danh mục tách rõ nguồn, trung gian, đầu ra công bố, cache, static và tài liệu riêng; mỗi loại có bên chịu trách nhiệm dọn.
- [ ] Tài khoản dịch vụ chỉ có quyền hệ điều hành cần thiết; quyền thư mục hoặc ACL đã được kiểm chứng trên hệ điều hành triển khai.
- [ ] `allowed_paths`, `blocked_paths` và các biến môi trường tương ứng dùng phạm vi đã duyệt, không chứa gốc repository, thư mục nhà hay toàn ổ đĩa.
- [ ] Vùng static chỉ chứa tài nguyên dùng chung đã duyệt và không nhận upload hay báo cáo riêng trong thời gian chạy.
- [ ] Callback nhận mã nghiệp vụ đã ánh xạ ở máy chủ, không nhận quyền chọn đường dẫn; mọi đầu ra demo đều được duyệt cho cùng nhóm người dùng.
- [ ] Nếu có tài liệu riêng, backend kiểm tra danh tính và quyền với từng tài nguyên khi tạo lẫn tải; không đưa bản riêng vào cache dùng chung.
- [ ] Handle ghi đã đóng trước khi giao đường dẫn; nguồn còn tồn tại đủ cho framework đọc và đã có chính sách dọn nguồn tách khỏi cache.
- [ ] Tuổi và chu kỳ dọn cache phù hợp cửa sổ sử dụng, đã quan sát bằng fixture; có quy trình dọn runtime còn sót sau sự cố mà không xóa dữ liệu của tác vụ đang chạy.
- [ ] Nếu mở upload, nội dung được kiểm tra ở máy chủ; đồng thời có giới hạn từng tệp, tổng dung lượng, số tác vụ, thời gian xử lý và kích thước đầu ra.
- [ ] Kiểm tra fixture cho kết quả đúng hai dòng, tổng 19; nhánh báo cáo không sẵn sàng có thông báo chung, log không chứa mật khẩu, nội dung tệp hoặc liên kết tải riêng.
- [ ] Ước lượng và tải thử có giới hạn chứng minh tổng nguồn/cache/trung gian còn trong ngân sách có dự phòng; có ngưỡng ngừng nhận tác vụ trước khi hết chỗ.

## Kết luận

Với Gradio, an toàn tệp bắt đầu từ việc quyết định **ai được nhận dữ liệu**, rồi mới quyết định **tệp được đặt ở đâu và được dọn khi nào**. Giữ vùng phục vụ nhỏ, tách tệp nội bộ khỏi đầu ra dùng chung, không nhận đường dẫn tùy ý từ trình duyệt và quản lý cả nguồn lẫn cache. Khi dữ liệu cần quyền riêng theo tài khoản, sử dụng một cơ chế phân phối thực sự kiểm tra quyền thay vì dựa vào tên tệp, phiên giao diện hoặc cổng đăng nhập chung.

## Tài liệu tham khảo

- [Gradio: Security and File Access](https://gradio.app/guides/file-access): Tra cứu phạm vi tệp được truy cập, quy tắc cache và ranh giới giữa tệp nội bộ với tệp được phục vụ.
- [Gradio: Blocks](https://gradio.app/docs/gradio/blocks): Đối chiếu tham số `launch`, cấu hình xác thực, đường dẫn cho phép/chặn và tùy chọn `delete_cache` theo phiên bản dự án.
- [Gradio: Resource Cleanup](https://gradio.app/guides/resource-cleanup): Tra cứu cơ chế dọn cache định kỳ và quản lý tài nguyên của ứng dụng.
- [Gradio: Environment Variables](https://gradio.app/guides/environment-variables): Kiểm kê `GRADIO_TEMP_DIR` và cấu hình đường dẫn ngoài mã nguồn khi triển khai.
- [Python: pathlib](https://docs.python.org/3/library/pathlib.html): Tra cứu `Path.resolve`, quan hệ đường dẫn và thao tác kiểm tra tệp.
- [Python: tempfile](https://docs.python.org/3/library/tempfile.html): Tra cứu vòng đời `TemporaryDirectory`, tùy chọn xóa và lưu ý mở lại tệp theo tên trên các nền tảng.
