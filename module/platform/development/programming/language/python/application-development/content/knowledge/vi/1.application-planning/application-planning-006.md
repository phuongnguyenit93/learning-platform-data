# Xác định ràng buộc về phiên bản Python, hệ điều hành và tài nguyên

> **Trọng tâm bài học:** Biến yêu cầu về Python, hệ điều hành và tài nguyên thành một hợp đồng môi trường thực thi có giá trị, phạm vi và bằng chứng kiểm tra rõ ràng. **Nguyên tắc cốt lõi:** Chỉ cam kết hỗ trợ tổ hợp đã xác minh; luôn tính tài nguyên theo đúng tiến trình, container và số bản sao, rồi kiểm chứng bằng phép đo ở môi trường đích.

## Mục tiêu học tập

- Phân loại nhu cầu, ràng buộc cứng, mục tiêu và giả định trong một kế hoạch triển khai.
- Xác định khoảng Python và ma trận OS/kiến trúc được hỗ trợ, kèm phép thử dependency phù hợp.
- Tính ngân sách bộ nhớ và kết nối theo số tiến trình, mức đồng thời và số bản sao.
- Thiết kế hành vi khi vượt giới hạn đầu vào, thiếu wheel hoặc không đủ tài nguyên.
- Lập tiêu chí nghiệm thu và bằng chứng kiểm thử cho từng cam kết môi trường.

Một ứng dụng Python chạy được trên máy lập trình viên chưa chắc cài được trên máy khách hàng, khởi động được trong container hay chịu được tải của dịch vụ web. Trước khi chọn thư viện, framework và cách đóng gói, cần trả lời ba câu hỏi:

1. Ứng dụng được phép chạy bằng những phiên bản và bản triển khai Python nào?
2. Những hệ điều hành, kiến trúc máy và môi trường thực thi nào được cam kết hỗ trợ?
3. Ứng dụng có thể dùng bao nhiêu CPU, bộ nhớ, dung lượng, kết nối và thời gian xử lý?

Bài học này hướng dẫn biến các câu trả lời thành một **hợp đồng môi trường thực thi** có thể kiểm tra. Hợp đồng này áp dụng cho công cụ dòng lệnh, ứng dụng xử lý dữ liệu, dịch vụ web WSGI hoặc ASGI và tiến trình xử lý tác vụ nền. Nó giúp phát hiện xung đột sớm thay vì đợi đến lúc triển khai mới sửa kiến trúc.

## 1. Phân biệt nhu cầu, ràng buộc và giả định

Ba loại thông tin này cần được ghi riêng:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Nhu cầu | Kết quả người dùng mong muốn | Nhập một tệp dữ liệu và nhận báo cáo trong thời gian phù hợp |
| Ràng buộc cứng | Điều kiện bắt buộc; vi phạm thì phương án không được chấp nhận | Máy triển khai chỉ cho phép một phiên bản Python đã phê duyệt; container có giới hạn bộ nhớ 512 MiB |
| Mục tiêu có thể thương lượng | Chỉ tiêu cần đạt nhưng có thể thay đổi cùng phạm vi hoặc chi phí | Độ trễ p95 dưới 300 ms ở mức tải đã thỏa thuận |
| Giả định | Điều chưa được xác minh nhưng đang dùng để lập kế hoạch | Thư viện xử lý ảnh có gói nhị phân cho máy ARM64 |

Không biến một giả định thành cam kết hỗ trợ. Chẳng hạn, “Python đa nền tảng” không chứng minh rằng một thư viện có mã C, trình điều khiển cơ sở dữ liệu hay chương trình bên ngoài cũng chạy trên tất cả nền tảng đó.

Một bản ghi ràng buộc nên có các trường sau:

- **Giá trị và đơn vị:** 512 MiB, không phải “bộ nhớ ít”.
- **Phạm vi:** cho một tiến trình, một container hay toàn bộ dịch vụ.
- **Nguồn xác nhận:** cấu hình nền tảng, hợp đồng triển khai, kết quả đo hoặc người phụ trách hạ tầng.
- **Mức độ bắt buộc:** cứng, mục tiêu hoặc giả định.
- **Cách kiểm tra:** kiểm tra lúc cài đặt, lúc khởi động, trong kiểm thử hay bằng giám sát vận hành.
- **Hệ quả khi không đạt:** từ chối khởi động, giảm tính năng, xử lý theo lô nhỏ hơn hoặc đổi phương án triển khai.

Ví dụ, “tối đa 60 kết nối cơ sở dữ liệu cho toàn bộ nhóm API và tác vụ nền” rõ hơn nhiều so với “giữ pool nhỏ”. Điều đầu tiên cho phép tính toán; điều thứ hai không cho biết tổng số kết nối của nhiều tiến trình và nhiều bản sao.

## 2. Thu thập thông tin từ nơi ứng dụng thực sự chạy

Không chỉ hỏi cấu hình máy phát triển. Với mỗi nơi thực thi, cần thu thập các thông tin riêng:

| Nơi chạy | Điều cần làm rõ |
|---|---|
| Máy người dùng chạy CLI | Hệ điều hành, quyền cài Python, quyền ghi thư mục, mạng nội bộ, proxy, cách cập nhật |
| Máy chạy kiểm thử | Phiên bản trình thông dịch, kiến trúc CPU, dịch vụ phụ trợ, quyền thực thi |
| Máy chủ hoặc container web | Python trong ảnh triển khai, giới hạn CPU/RAM, số bản sao, cổng nghe, thời hạn yêu cầu |
| Worker nền | Thời gian tối đa cho một tác vụ, số tác vụ đồng thời, dung lượng tệp tạm, chính sách thử lại |
| Môi trường đóng gói | Có trình biên dịch không, có truy cập kho gói không, có được lấy dependency từ Internet không |

Phân biệt **môi trường xây dựng** và **môi trường chạy**. Có thể dùng trình biên dịch trong bước tạo gói nhưng không được có trình biên dịch trong ảnh chạy. Tuy vậy, gói được tạo vẫn phải tương thích với Python, kiến trúc CPU và thư viện hệ thống của nơi chạy.

Nếu chưa có quyền xem cấu hình triển khai, ghi rõ điều chưa biết và ai cần xác nhận. Không tự thay một thông số bắt buộc bằng cấu hình của laptop.

Sơ đồ sau nối việc thu thập ràng buộc với quyết định phát hành. Nhánh quay lại thể hiện rằng xung đột hoặc phép đo thất bại phải làm thay đổi phương án, không chỉ làm thay đổi lời cam kết:

```mermaid
flowchart TD
    A["Thu thập dữ kiện từng nơi chạy"] --> B{"Ràng buộc đã được xác nhận?"}
    B -->|Chưa| C["Ghi giả định và người xác nhận"]
    C --> A
    B -->|Rồi| D["Đối chiếu Python, OS, kiến trúc và wheel"]
    D --> E{"Có xung đột hỗ trợ?"}
    E -->|Có| F["Đổi dependency hoặc phương án triển khai"]
    F --> D
    E -->|Không| G["Tính RAM, CPU, kết nối và tệp tạm"]
    G --> H["Cài mới, kiểm thử biên và đo dưới hạn mức"]
    H --> I{"Đạt tiêu chí chấp nhận?"}
    I -->|Không| F
    I -->|Có| J["Chốt hợp đồng và lưu bằng chứng phát hành"]
```

## 3. Xác định ràng buộc về Python

### 3.1. Không chỉ ghi một con số phiên bản

Mô tả Python nên gồm:

- **Bản triển khai:** ví dụ CPython. Nếu muốn hỗ trợ PyPy hoặc một cấu hình trình thông dịch khác, phải kiểm thử riêng; không mặc định chúng tương đương.
- **Khoảng phiên bản tính năng:** ví dụ một dự án quy ước hỗ trợ hai nhánh 3.x liên tiếp.
- **Chính sách bản vá:** cách cập nhật bản vá và kiểm thử trước khi phát hành.
- **Nguồn cài đặt:** ảnh container được quản lý, bản cài hệ thống hoặc bộ cài do tổ chức phê duyệt.
- **Các đặc tính đặc biệt:** chẳng hạn một bản dựng khác mô hình luồng thông thường, nếu dự án thực sự dùng nó. Không suy ra hành vi đồng thời chỉ từ số phiên bản.

Phiên bản tối thiểu thường bị chi phối bởi bốn phía:

1. Cú pháp và thư viện chuẩn mà mã nguồn sử dụng.
2. Phiên bản tối thiểu của các thư viện phụ thuộc.
3. Python có sẵn hoặc được phép cài ở nơi triển khai.
4. Khả năng bảo trì, cập nhật và kiểm thử của nhóm.

Nếu mã nguồn và dependency yêu cầu một nhánh mới hơn nhánh duy nhất hạ tầng cho phép, đây là **xung đột cần giải quyết**, không phải việc chỉ sửa một dòng cấu hình. Các hướng xử lý có thể là nâng môi trường, chọn dependency khác hoặc loại bỏ đặc tính đòi hỏi phiên bản mới. Mỗi hướng cần được đánh giá lại về tính năng và chi phí bảo trì.

### 3.2. Khoảng hỗ trợ khác phiên bản triển khai cụ thể

Xét ví dụ học tập sau, không phải khuyến nghị về phiên bản mới nhất:

```toml
[project]
name = "report-service"
version = "0.1.0"
requires-python = ">=3.11,<3.13"
```

Khai báo này cho công cụ đóng gói biết dự án chấp nhận Python từ 3.11 đến trước 3.13. Nó **không**:

- Cài đặt Python thay người dùng.
- Chứng minh mã nguồn và mọi dependency đều tương thích.
- Khóa một phiên bản bản vá cụ thể cho ảnh triển khai.
- Chứng minh dự án chạy được trên tất cả hệ điều hành.

Giới hạn trên cần có lý do, chẳng hạn dự án chưa cam kết kiểm thử nhánh mới hơn. Không thêm giới hạn trên theo thói quen vào mọi thư viện; một giới hạn không cần thiết có thể ngăn người dùng cài đặt trên phiên bản mới. Ngược lại, không quảng bá hỗ trợ một nhánh chưa được xác minh.

Đối với ứng dụng triển khai do nhóm kiểm soát, có thể cam kết một khoảng Python nhưng phát hành một ảnh chứa bản vá cụ thể đã kiểm thử. Cần ghi nhận cả hai:

- **Khoảng được hỗ trợ:** cơ sở để kiểm thử và tiếp nhận sự cố.
- **Bản phát hành đang dùng:** thông tin phục vụ tái hiện lỗi và cập nhật.

Khi chọn phiên bản cho dự án thật, xác nhận tình trạng bảo trì của Python và các dependency tại thời điểm ra quyết định. Không coi thông tin vòng đời phiên bản đã ghi từ lâu là còn đúng mãi.

### 3.3. Khả năng cài dependency là một phần của ràng buộc

Một dependency thuần Python và một dependency chứa phần mở rộng native có yêu cầu khác nhau. Với gói native, cần kiểm tra:

- Có wheel phù hợp với Python, hệ điều hành và kiến trúc đích không?
- Wheel có phù hợp với họ thư viện hệ thống của ảnh chạy không?
- Nếu phải xây từ mã nguồn, có trình biên dịch, header và thư viện phát triển cần thiết không?
- Sau khi cài, còn cần thư viện chia sẻ hoặc chương trình hệ thống nào không?
- Có dùng gói riêng, proxy hoặc kho gói nội bộ không? Môi trường sản xuất có được tải trực tiếp từ Internet không?

Trên Linux, khác biệt giữa môi trường dùng glibc và musl có thể ảnh hưởng đến việc chọn wheel. Không mặc định wheel tải trên máy Linux này dùng được cho mọi ảnh Linux khác. Tương tự, x86_64 và ARM64 là hai đích khác nhau.

Có thể dùng phép thử sau **trên đúng môi trường đích hoặc một môi trường tương đương đã xác nhận**:

```sh
python -m pip download --only-binary=:all: -r requirements.txt --dest wheelhouse
```

Phép thử này yêu cầu lấy wheel cho các gói trong danh sách. Nếu thất bại, cần tìm hiểu nguyên nhân: không có wheel tương thích, phiên bản không tồn tại, không truy cập được kho gói hoặc ràng buộc không giải được. Không kết luận mọi lỗi tải đều là lỗi hỗ trợ nền tảng. Thành công cũng chưa chứng minh import và hành vi lúc chạy đúng; vẫn cần cài và chạy kiểm thử trong môi trường đích.

Sau khi cài dependency, lệnh sau giúp phát hiện các yêu cầu phụ thuộc đã cài bị mâu thuẫn hoặc thiếu:

```sh
python -m pip check
```

Đây không phải kiểm thử ứng dụng. Một bộ dependency hợp lệ về metadata vẫn có thể lỗi khi gọi thư viện native hoặc kết nối cơ sở dữ liệu.

### 3.4. Môi trường ảo và container giải quyết những việc khác nhau

- **Môi trường ảo:** tách các gói Python của dự án, không thay hệ điều hành hay tự cài một phiên bản Python khác.
- **Container:** đóng gói môi trường người dùng và dependency theo ảnh; không có nghĩa mọi máy chủ đều tương đương. Kiến trúc CPU, kernel được chia sẻ trên nền tảng Linux, hạn mức tài nguyên và chính sách bảo mật vẫn ảnh hưởng.
- **Tệp khóa dependency:** giúp tái lập việc chọn phiên bản theo công cụ và các đích mà tệp khóa hỗ trợ; không đảm bảo một bộ gói chạy trên mọi nền tảng.

Không sao chép nguyên thư mục môi trường ảo từ máy phát triển sang một hệ điều hành hoặc đường dẫn khác rồi coi đó là cách phát hành đa nền tảng.

## 4. Xác định ràng buộc hệ điều hành và kiến trúc

### 4.1. Định nghĩa tổ hợp hỗ trợ cụ thể

Một đích triển khai nên được mô tả bằng tổ hợp:

```text
Bản triển khai Python + nhánh Python + hệ điều hành/ảnh nền
+ kiến trúc CPU + thư viện hệ thống cần thiết + cách triển khai
```

“Linux” hoặc “Windows” riêng lẻ thường chưa đủ. Một ứng dụng CLI chạy trực tiếp trên máy Windows và cùng ứng dụng chạy bên trong một môi trường Linux là hai bối cảnh khác nhau. Một chương trình đóng gói thành tệp thực thi cũng thường cần sản phẩm phát hành riêng theo hệ điều hành và kiến trúc.

Nên chia mức hỗ trợ:

| Mức | Ý nghĩa nên cam kết |
|---|---|
| Chính thức | Có kiểm thử, cách cài đặt và kênh tiếp nhận sự cố cho tổ hợp đã nêu |
| Thử nghiệm | Đã có một số bằng chứng hoạt động nhưng chưa đáp ứng đầy đủ cam kết |
| Không hỗ trợ | Không đảm bảo hoạt động; không được quảng bá như đích phát hành |

Tránh viết “chạy trên mọi hệ điều hành” chỉ vì chưa tìm thấy đoạn mã phụ thuộc hệ điều hành.

### 4.2. Các khác biệt thường làm ứng dụng hỏng

**Đường dẫn và tên tệp**

- Không ghép đường dẫn bằng cách chèn thủ công dấu `/` hoặc `\`.
- Không giả định hệ thống tệp luôn phân biệt chữ hoa và chữ thường.
- Không mặc định thư mục làm việc là thư mục chứa mã nguồn.
- Không ghi dữ liệu vào thư mục cài đặt nếu nơi đó có thể chỉ đọc.
- Đặt vị trí dữ liệu, log và tệp tạm bằng cấu hình hoặc quy ước rõ ràng.

```python
from pathlib import Path


def write_report(output_dir: Path, content: str) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "report.txt"
    report_path.write_text(content, encoding="utf-8")
    return report_path
```

Đoạn mã này minh họa việc dùng API đường dẫn và chỉ định encoding. Nó chưa giải quyết việc hai tác vụ cùng ghi một tên tệp, giới hạn dung lượng hoặc lỗi thiếu quyền. Các vấn đề đó vẫn cần thiết kế và kiểm thử riêng.

**Tiến trình và tín hiệu**

- Cơ chế tạo tiến trình, truyền dữ liệu giữa tiến trình và xử lý tín hiệu có thể khác nhau.
- Mã dùng multiprocessing nên có điểm khởi chạy được bảo vệ bằng `if __name__ == "__main__":` khi phù hợp với cách khởi chạy; không dựa vào việc trạng thái toàn cục tự có mặt trong tiến trình con.
- Không mặc định các công cụ như `bash`, `grep` hoặc một chương trình chuyển đổi tài liệu đã được cài.
- Cần xác định cách dừng dịch vụ, thời gian hoàn tất công việc đang chạy và hành vi khi bị buộc kết thúc.

**Quyền và mạng**

- Ứng dụng có được chạy bằng tài khoản không đặc quyền không?
- Được ghi vào đâu, được mở cổng nào, được đọc tệp cấu hình nào?
- Có quyền truy cập cơ sở dữ liệu, hàng đợi, DNS và chứng chỉ cần thiết không?
- Có proxy, chính sách chặn kết nối ra ngoài hay mạng không ổn định không?

**Thời gian và dữ liệu văn bản**

- Không dựa vào múi giờ mặc định của máy khi xác định thời điểm nghiệp vụ.
- Không dựa vào encoding mặc định để trao đổi tệp với hệ thống khác.
- Kiểm thử tên tệp và nội dung tiếng Việt nếu đó là dữ liệu thực tế của người dùng.

### 4.3. Hệ điều hành có thể giới hạn cách chạy web

Ứng dụng Python có thể dùng giao diện WSGI hoặc ASGI, nhưng máy chủ triển khai cụ thể vẫn có yêu cầu riêng về hệ điều hành và mô hình tiến trình. Cần kiểm tra khả năng hỗ trợ của máy chủ định chọn thay vì suy ra từ framework.

Ví dụ, nếu dịch vụ phải triển khai trực tiếp trên Windows, không chọn một máy chủ chỉ hỗ trợ hệ Unix rồi kỳ vọng cấu hình nhỏ sẽ khắc phục. Ngược lại, nếu đã chốt chạy trong container Linux, tài liệu vận hành phải mô tả đích container đó chứ không nhập nhằng với việc chạy native trên mọi máy phát triển.

WSGI hay ASGI cũng không tự quyết định ứng dụng dùng ít tài nguyên. Tác vụ bất đồng bộ có thể chờ nhiều I/O mà không cần một luồng riêng cho mỗi yêu cầu, nhưng vẫn giữ dữ liệu, socket và trạng thái trong bộ nhớ. Một thao tác CPU nặng hoặc lời gọi chặn đặt trên event loop có thể làm đình trệ các yêu cầu khác.

## 5. Chuyển “máy đủ mạnh” thành ngân sách tài nguyên

### 5.1. Liệt kê đúng loại tài nguyên

| Tài nguyên | Cần xác định | Ví dụ tác động thiết kế |
|---|---|---|
| CPU | Số lõi hoặc hạn mức CPU, tải duy trì và tải đột biến | Giới hạn số tác vụ CPU chạy cùng lúc |
| RAM | Hạn mức cứng, bộ nhớ nền, đỉnh sử dụng | Đọc luồng thay vì nạp toàn bộ tệp |
| Dung lượng | Dữ liệu bền vững, tệp tạm, log, tốc độ tăng | Dọn tệp tạm và quay vòng log |
| I/O đĩa | Tốc độ đọc/ghi và độ trễ cần thiết | Tránh ghi đồng bộ nhiều tệp nhỏ trên đường xử lý yêu cầu |
| Mạng | Băng thông, độ trễ, timeout, lượng kết nối | Hạn chế kích thước tải lên và thời gian chờ |
| Kết nối | Pool cơ sở dữ liệu, socket, descriptor | Chia ngân sách cho API và worker nền |
| Thời gian | Thời hạn yêu cầu, thời gian tác vụ, thời gian dừng | Chuyển công việc dài sang hàng đợi |

Phân biệt **giới hạn cứng** với **mức đo trung bình**. Trung bình dùng 200 MiB không bảo đảm ứng dụng không vượt container 512 MiB trong lúc nhập tệp lớn. p95 độ trễ tốt cũng không đảm bảo các yêu cầu chậm nhất nằm trong timeout.

### 5.2. Ước lượng bộ nhớ theo thành phần

Một mô hình ban đầu cho một container web:

```text
M_đỉnh ≈ M_tiến_trình_điều_phối
       + tổng M_nền_của_các_worker
       + M_dữ_liệu_đồng_thời
       + M_bộ_đệm_và_thư_viện_native
       + M_phụ_trội
```

Không cộng trùng dữ liệu đã được tính trong số đo worker. Đây là mô hình lập kế hoạch, không phải phép đo thay thế cho môi trường thực.

Giả sử một phép đo ban đầu cho thấy:

- Tiến trình điều phối dùng 30 MiB.
- Mỗi worker có bộ nhớ nền khoảng 90 MiB, chưa gồm dữ liệu của yêu cầu đang xử lý.
- Mỗi yêu cầu đang xử lý có thể thêm 15 MiB trong trường hợp cần xét.
- Cấu hình có 3 worker và tổng cộng 6 yêu cầu hoạt động cùng lúc.

Ước lượng trước phần phụ trội:

```text
30 + 3 × 90 + 6 × 15 = 390 MiB
```

Với hạn mức 512 MiB, còn 122 MiB cho các phần chưa tính và biến động. Không được coi con số này là chứng nhận an toàn: giải nén, thư viện native, cache, thu gom rác và dữ liệu lớn có thể làm đỉnh tăng thêm. Cần đo dưới tải đại diện và với đầu vào gần giới hạn.

Tăng lên 4 worker trong cùng giả định về số yêu cầu hoạt động:

```text
30 + 4 × 90 + 6 × 15 = 480 MiB
```

Khoảng trống chỉ còn 32 MiB. Tăng worker vì muốn nhanh hơn có thể khiến dịch vụ bị kết thúc do thiếu bộ nhớ. Nếu số yêu cầu đồng thời cũng tăng, mức dùng thực tế còn có thể cao hơn.

Bộ nhớ giữa các tiến trình có thể có phần chia sẻ tùy cách khởi chạy và nền tảng. Đừng dựa vào kỳ vọng chia sẻ đó để cam kết dung lượng khi chưa đo. Theo dõi cả tổng bộ nhớ bị tính vào hạn mức container, không chỉ nhìn từng tiến trình riêng lẻ.

### 5.3. Ước lượng mức đồng thời và hàng đợi

Trong điều kiện ổn định, định luật Little cho quan hệ:

```text
L = λ × W
```

Trong đó:

- `L`: số công việc trung bình trong hệ thống đang xét.
- `λ`: tốc độ công việc đến trung bình.
- `W`: thời gian trung bình một công việc ở trong hệ thống đó.

Ví dụ, 40 yêu cầu/giây và thời gian trung bình 0,2 giây cho mức trung bình khoảng 8 yêu cầu trong hệ thống. Phải dùng cùng ranh giới đo: nếu `W` gồm thời gian xếp hàng, `L` cũng phải gồm yêu cầu đang xếp hàng.

Con số 8 **không có nghĩa phải đặt đúng 8 worker**. Nó chưa tính đỉnh tải, phân bố thời gian xử lý, giới hạn pool hoặc khác biệt giữa tiến trình, luồng và coroutine. Không thay thời gian trung bình bằng p95 rồi gọi kết quả là áp dụng chính xác định luật Little.

Khi tốc độ đến lâu dài vượt khả năng xử lý, hàng đợi tăng. Vì vậy cần một trong các biện pháp: tăng năng lực, giới hạn đầu vào, giảm chi phí mỗi tác vụ hoặc từ chối có kiểm soát. Hàng đợi không tạo thêm CPU hay bộ nhớ.

### 5.4. CPU, tiến trình và công việc nền

Không đặt số worker chỉ theo số CPU của máy chủ vật lý. Container có thể thấy thông tin CPU khác với hạn mức được cấp; cấu hình vận hành và phép đo mới là cơ sở quyết định.

Với công việc CPU nặng, thêm coroutine không làm phép tính tự chạy song song. Khả năng tận dụng CPU phụ thuộc vào bản triển khai Python, cách dùng luồng hoặc tiến trình và thư viện có giải phóng cơ chế khóa trình thông dịch hay không. Với công việc chờ I/O, tăng đồng thời có thể hữu ích cho đến khi chạm giới hạn bộ nhớ, kết nối hoặc hệ thống phía sau.

Tác vụ nền nên có ngân sách riêng. Nếu API và worker nền cùng dùng một hạn mức hoặc cùng máy, chúng có thể tranh CPU, RAM và kết nối. Tách tiến trình không đồng nghĩa đã tách tài nguyên.

### 5.5. Tính tổng kết nối thay vì nhìn một pool

Một giới hạn trên đơn giản cho kết nối cơ sở dữ liệu:

```text
C_tổng = tổng trên từng loại dịch vụ (
    số bản sao × số tiến trình mỗi bản sao × kết nối tối đa mỗi tiến trình
) + kết nối dành cho vận hành và công việc khác
```

Ví dụ:

- API: 2 bản sao, mỗi bản sao 3 tiến trình, tối đa 5 kết nối/tiến trình: 30 kết nối.
- Worker nền: 2 tiến trình, tối đa 4 kết nối/tiến trình: 8 kết nối.
- Dành 12 kết nối cho tác vụ quản trị và dịch vụ khác.

Tổng ngân sách là `30 + 8 + 12 = 50` kết nối. Nếu phần được cấp là 60, còn 10 kết nối trong giả định này. Cần tính cả kết nối tràn nếu pool cho phép, các pool riêng theo từng cơ sở dữ liệu và các bản sao tăng thêm trong lúc triển khai cuốn chiếu. Pool không nhất thiết mở tất cả kết nối ngay, nhưng cấu hình tối đa vẫn có thể tạo áp lực khi tải tăng.

## 6. Ví dụ hoàn chỉnh: hợp đồng cho một ứng dụng báo cáo

Giả sử nhóm xây ứng dụng có CLI nhập dữ liệu, API nhận yêu cầu tạo báo cáo và worker nền xử lý báo cáo dài. Các thông số sau là **dữ kiện giả định của bài học**, chưa phải kết quả đo hay yêu cầu mặc định cho mọi dự án.

| Hạng mục | Hợp đồng ban đầu | Cách xác minh |
|---|---|---|
| Python | CPython, khoảng hỗ trợ `>=3.11,<3.13`; bản vá triển khai được ghi nhận theo lần phát hành | Kiểm tra metadata và chạy bộ kiểm thử trên từng nhánh đã cam kết |
| CLI | Hỗ trợ chính thức Windows x86_64 và Linux x86_64 theo phiên bản hệ điều hành cụ thể do đội phát hành ghi nhận | Cài mới, chạy tệp tiếng Việt, kiểm tra đường dẫn và quyền |
| API và worker | Container Linux x86_64 trên cùng ảnh nền đã phê duyệt | Xây ảnh, cài gói và chạy smoke test trong ảnh |
| API | Mỗi container giới hạn 1 đơn vị CPU tương đương một lõi theo nền tảng triển khai, 512 MiB RAM | Kiểm thử với chính hạn mức đó |
| Worker báo cáo | 1 tác vụ/container tại một thời điểm, 1 GiB RAM | Đo báo cáo lớn và hành vi thử lại |
| Đầu vào | Tệp tối đa 20 MiB | Kiểm thử dưới, tại và vượt giới hạn |
| Tệp tạm | 200 MiB/container, có dọn sau tác vụ | Kiểm tra nhiều tác vụ liên tiếp và lỗi giữa chừng |
| Cơ sở dữ liệu | Tổng nhóm ứng dụng không vượt ngân sách kết nối đã cấp | Tính theo bản sao, tiến trình và cấu hình pool |
| Mạng | Không tải dependency từ Internet khi khởi động | Thử khởi động từ ảnh đã xây khi chặn truy cập kho gói |

Các quyết định đi kèm:

1. CLI dùng API tệp và đường dẫn đa nền tảng; không yêu cầu shell Unix.
2. Xử lý báo cáo dài đi qua worker để không giữ một yêu cầu web chờ toàn bộ quá trình.
3. Ảnh chạy chứa sẵn dependency. Không cài gói mỗi lần khởi động.
4. Không nạp toàn bộ nội dung tệp và mọi bản ghi đã phân tích vào RAM nếu có thể xử lý theo dòng hoặc theo lô.
5. Mức worker web là cấu hình cần đo, không sao chép từ công thức có sẵn trên Internet.

Giới hạn tải lên 20 MiB không chứng minh dữ liệu sau giải nén hoặc phân tích cũng chỉ dùng 20 MiB. Nếu chấp nhận định dạng nén, cần giới hạn kích thước sau giải nén và lượng dữ liệu được xử lý. Nếu quy trình sinh nhiều tệp trung gian, ngân sách tệp tạm phải tính tổng cùng lúc, không chỉ một tệp đầu vào.

### 6.1. Sản phẩm bàn giao và công cụ kiểm tra kế hoạch

Luồng đầu-cuối của ca này là: CLI nhập tệp hợp lệ → API ghi nhận yêu cầu → worker xử lý báo cáo dài → ghi kết quả vào vị trí dữ liệu được cấp quyền. Hợp đồng phải nghiệm thu cả CLI và ảnh chạy API/worker; công cụ dưới đây tự động hóa riêng hai phép tính dễ sai trước khi cho phép chạy bộ kiểm thử triển khai.

Để chốt cấu hình minh họa, nhóm dùng các dữ kiện cụ thể sau, đều là giả định học tập cần đo lại khi áp dụng:

- API có 2 container, mỗi container 3 tiến trình, mỗi tiến trình tối đa 5 kết nối DB, không có kết nối tràn.
- Có 2 container worker, mỗi container 1 tiến trình, tối đa 4 kết nối và 1 tác vụ đang xử lý; hạn mức RAM của từng worker vẫn là 1 GiB như bảng hợp đồng.
- Tổng hạn mức DB là 60, trong đó dành riêng 12 cho vận hành và dịch vụ khác; vì vậy script phải cộng cả phần này, không trừ hai lần.
- Trong mỗi container API: điều phối 30 MiB, nền mỗi tiến trình 90 MiB, tối đa 6 yêu cầu hoạt động, mỗi yêu cầu thêm 15 MiB. Nhóm tạm dành 100 MiB cho biến động chưa mô hình hóa trong hạn mức 512 MiB.

Lưu toàn bộ mã sau thành `budget_check.py`. Chương trình dùng thư viện chuẩn, chạy được trên Python trong khoảng đã nêu và không tạo kết nối DB hay đọc bí mật. Tham số dòng lệnh là số bản sao API dự kiến, không phải số worker trong một container.

```python
import argparse


def main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra ngân sách kế hoạch API")
    parser.add_argument("--api-replicas", type=int, default=2)
    args = parser.parse_args()
    if args.api_replicas < 1:
        parser.error("--api-replicas phải là số nguyên dương")

    api_processes = 3
    api_pool_max = 5
    background_containers = 2
    background_processes = 1
    background_pool_max = 4
    other_connections = 12
    db_limit = 60

    coordinator_mib = 30
    process_base_mib = 90
    active_requests = 6
    request_extra_mib = 15
    reserve_mib = 100
    ram_limit_mib = 512

    modeled_mib = (
        coordinator_mib
        + api_processes * process_base_mib
        + active_requests * request_extra_mib
    )
    planned_mib = modeled_mib + reserve_mib
    connections = (
        args.api_replicas * api_processes * api_pool_max
        + background_containers * background_processes * background_pool_max
        + other_connections
    )
    print(f"API/container: mô hình {modeled_mib} MiB; dự phòng {reserve_mib} MiB")
    print(f"RAM kế hoạch: {planned_mib}/{ram_limit_mib} MiB")
    print(f"Kết nối toàn nhóm: {connections}/{db_limit}")

    violations = []
    if planned_mib > ram_limit_mib:
        violations.append("RAM kế hoạch vượt hạn mức mỗi container API")
    if connections > db_limit:
        violations.append("Tổng kết nối vượt hạn mức DB")
    if violations:
        for message in violations:
            print(f"REJECT_PLAN: {message}")
        return 2

    print("PASS_PLAN: đủ ngân sách trên mô hình; vẫn phải kiểm thử và đo thực tế")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Với lệnh `python budget_check.py`, đầu ra dự kiến đầy đủ là:

```text
API/container: mô hình 390 MiB; dự phòng 100 MiB
RAM kế hoạch: 490/512 MiB
Kết nối toàn nhóm: 50/60
PASS_PLAN: đủ ngân sách trên mô hình; vẫn phải kiểm thử và đo thực tế
```

Sau bước này, nhóm cài mới và chạy smoke test trên từng đích chính thức, kiểm thử tệp 20 MiB và tệp vượt giới hạn, rồi đo trong hạn mức container. Chỉ khi các bằng chứng đó đạt tiêu chí chấp nhận mới cho phát hành; `PASS_PLAN` không phải chứng nhận đủ RAM hay chứng nhận tương thích OS.

### 6.2. Phân tích thiết kế và nhánh ngoại lệ

1. **Tách phạm vi tính:** RAM 490 MiB là của một container API, không nhân hai rồi so với giới hạn 512 MiB của một container. DB là tài nguyên chung nên phải cộng mọi bản sao và phần vận hành.
2. **Tính cả mức tối đa:** Mỗi tiến trình có pool riêng; cấu hình không có overflow giúp phép tính 50 có ranh giới rõ. Nếu bật overflow hoặc thêm pool, công thức và dữ kiện phải đổi trước khi dùng lại.
3. **Dự phòng tường minh:** 100 MiB là quyết định kế hoạch, không phải số đo hay tỷ lệ an toàn phổ quát. Khi đo đỉnh thực tế, phải đối chiếu toàn bộ bộ nhớ container để tránh bỏ sót phần native hoặc cộng trùng.
4. **Từ chối thay vì im lặng điều chỉnh:** Script không tự giảm pool hay đổi số bản sao. Các thay đổi đó ảnh hưởng năng lực phục vụ và phải được xét cùng yêu cầu độ trễ, mức đồng thời và kiểm thử.

**Ngoại lệ khi tăng bản sao:** Chạy `python budget_check.py --api-replicas 3` cho tổng DB `3 × 3 × 5 + 2 × 1 × 4 + 12 = 65`, vượt 60; chương trình in `REJECT_PLAN` và thoát mã 2. RAM mỗi container vẫn 490 MiB trên mô hình. Nếu ba bản sao chỉ xuất hiện tạm thời lúc triển khai cuốn chiếu, chúng vẫn có thể làm quá tải DB: phải tính cấu hình chồng lấn đó, không chỉ trạng thái ổn định. Với `--api-replicas 0` hoặc giá trị không phải số nguyên, bộ phân tích tham số từ chối trước khi tính.

## 7. Biến ràng buộc thành kiểm tra thực thi

### 7.1. Kiểm tra nhỏ khi khởi động

Có thể tạo một bước preflight để báo lỗi rõ ràng về trình thông dịch và kiến trúc. Đoạn mã dưới đây chỉ kiểm tra hợp đồng Python/CPU của **thành phần chạy container trong ví dụ**, không phải bộ kiểm tra mọi môi trường:

```python
import platform
import sys


def check_runtime() -> None:
    problems: list[str] = []
    version = sys.version_info[:2]

    if platform.python_implementation() != "CPython":
        problems.append("Thành phần này chỉ hỗ trợ CPython.")

    if not ((3, 11) <= version < (3, 13)):
        problems.append("Yêu cầu Python >=3.11,<3.13 theo hợp đồng dự án.")

    if sys.platform != "linux":
        problems.append("Thành phần này phải chạy trong môi trường Linux.")

    machine = platform.machine().lower()
    if machine not in {"x86_64", "amd64"}:
        problems.append(f"Kiến trúc chưa được hỗ trợ: {machine!r}.")

    if problems:
        raise RuntimeError("\n".join(problems))


if __name__ == "__main__":
    check_runtime()
    print("Đạt kiểm tra trình thông dịch và nền tảng ban đầu.")
```

Không dùng thông báo thành công này để kết luận CPU/RAM, chứng chỉ, kết nối mạng và dependency native đều đạt. Kiểm tra giới hạn tài nguyên cần dựa vào cơ chế của nền tảng triển khai; không có một phép kiểm tra thư viện chuẩn đơn giản nào bảo đảm đọc đúng mọi hạn mức container trên mọi hệ điều hành.

Các kiểm tra khác nên phù hợp với từng thành phần:

- Thư mục dữ liệu và tệp tạm có ghi được không?
- Thư viện bắt buộc có import được không?
- Cấu hình timeout và số tác vụ đồng thời có hợp lệ không?
- Dịch vụ phụ trợ đã sẵn sàng hay ứng dụng cần chờ và thử lại có giới hạn?

Không ghi toàn bộ biến môi trường hoặc chuỗi kết nối vào log để chẩn đoán. Chỉ ghi thông tin cần thiết, không lộ mật khẩu và token.

### 7.2. Ma trận kiểm thử môi trường

Một ma trận tối thiểu nên liên kết mỗi tổ hợp được cam kết với bằng chứng kiểm thử. Ví dụ:

| Thành phần | Đích | Kiểm tra đặc thù |
|---|---|---|
| CLI | Windows x86_64 trên mỗi nhánh Python đã cam kết | Cài mới, đường dẫn có dấu/có khoảng trắng, mã thoát, ghi tệp |
| CLI | Linux x86_64 trên mỗi nhánh Python đã cam kết | Cài mới, phân biệt hoa/thường, quyền đọc/ghi |
| API | Ảnh container triển khai | Khởi động máy chủ, gọi endpoint, kết nối DB, dừng đúng hạn |
| Worker nền | Ảnh container triển khai với hạn mức thật | Tác vụ lớn, thử lại, dọn tệp tạm, đỉnh bộ nhớ |

Không cần chạy mọi bài kiểm thử tốn kém trên mọi phép tổ hợp lý thuyết. Có thể phân tầng:

1. Cài đặt và smoke test cho mọi tổ hợp chính thức.
2. Kiểm thử chức năng cốt lõi trên các đích đại diện có lý do rõ ràng.
3. Kiểm thử riêng các khác biệt hệ điều hành hoặc dependency native trên từng đích liên quan.
4. Kiểm thử tải trong đúng cấu hình triển khai, không dùng tốc độ laptop làm số liệu năng lực sản xuất.

Nếu không đủ nguồn lực kiểm thử một tổ hợp, thu hẹp cam kết hoặc ghi rõ mức thử nghiệm. Không giữ một cam kết rộng chỉ vì mã từng chạy thành công một lần.

### 7.3. Đặt tiêu chí chấp nhận trước khi đo

Một kế hoạch đo cần nêu:

- Kiểu đầu vào, kích thước và phân bố dữ liệu.
- Mức tải, thời lượng tải, số người dùng hoặc công việc đồng thời.
- CPU, RAM, số bản sao và cấu hình pool thực tế.
- Độ trễ trung bình và phân vị cần theo dõi; tỷ lệ lỗi chấp nhận được.
- Đỉnh bộ nhớ, kích thước hàng đợi và mức sử dụng kết nối.
- Hành vi khi vượt giới hạn: từ chối có thông báo, chờ có giới hạn hay giảm tải.

Ví dụ: “Ở 40 yêu cầu/giây với bộ dữ liệu đại diện, trong cấu hình API đã ghi nhận, p95 dưới 300 ms và không vượt hạn mức bộ nhớ trong suốt phép thử.” Cần ghi cả tỷ lệ lỗi và các giới hạn đầu vào; nếu hệ thống trả lỗi nhanh cho phần lớn yêu cầu thì chỉ số độ trễ đẹp không còn chứng minh chất lượng phục vụ.

Kết quả đo chỉ có giá trị trong điều kiện đã đo. Khi đổi dependency xử lý dữ liệu, máy chủ web, số worker hoặc loại đầu vào, phải đánh giá lại các giả định bị ảnh hưởng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao nguy hiểm | Cách thay thế |
|---|---|---|
| Chọn Python theo máy của người viết | Có thể vượt khả năng nâng cấp của môi trường đích | Xác minh ràng buộc hạ tầng và dependency trước |
| Ghi “Python 3” là đủ | Không xác định được cú pháp, dependency và ma trận kiểm thử | Ghi bản triển khai, khoảng hỗ trợ và bản phát hành thực tế |
| Dùng container nên bỏ qua hệ điều hành | Vẫn còn kiến trúc, thư viện hệ thống, kernel và quyền | Kiểm thử đúng ảnh trên nền tảng đích |
| Tăng worker theo số CPU máy chủ | Có thể vượt CPU được cấp hoặc cạn RAM/kết nối | Dựa vào hạn mức và phép đo của ứng dụng |
| Chuyển sang async để sửa mọi vấn đề hiệu năng | Không loại bỏ chi phí CPU hoặc giới hạn dịch vụ phía sau | Phân loại CPU/I/O, đo điểm nghẽn rồi chọn mô hình |
| Chỉ đo trung bình | Bỏ sót đỉnh bộ nhớ, đuôi độ trễ và dữ liệu bất lợi | Đo phân bố, đầu vào biên và tải kéo dài |
| Khởi động được nghĩa là được hỗ trợ | Chưa chứng minh cài mới, chức năng, dừng và cập nhật | Gắn từng cam kết với kiểm thử và quy trình phát hành |
| Bỏ qua ngân sách khi tăng bản sao | Tổng kết nối và tài nguyên ngoài có thể vượt hạn mức | Tính lại cả trạng thái thường và lúc triển khai |

## Bài thực hành

### Bài 1 — Lập ma trận cam kết hỗ trợ

Dữ kiện: một CLI cam kết CPython 3.11 và 3.12 trên Windows 11 x86_64 và Ubuntu 24.04 x86_64. API chỉ chạy trong ảnh Ubuntu 24.04 x86_64 trên hai nhánh Python đó. ARM64 mới là ý tưởng, chưa cài thử; dự án khai báo `requires-python = ">=3.11,<3.13"`. Đây là phạm vi giả định của bài tập, không phải khuyến nghị chọn phiên bản cho dự án mới.

Yêu cầu đầu ra: lập bảng đủ các tổ hợp thành phần/Python/OS/kiến trúc chính thức và một phép smoke test cho mỗi thành phần. Ghi cách xử lý yêu cầu hỗ trợ ARM64, đồng thời giải thích metadata Python có chứng minh hỗ trợ OS không.

### Bài 2 — Đặt giới hạn tại đầu vào biên

Dữ kiện: worker nhận tệp nén tối đa 20 MiB, cho phép dữ liệu sau giải nén tối đa 160 MiB. Một container chỉ xử lý 1 tác vụ; hạn mức tệp tạm là 200 MiB, trong đó dành 20 MiB cho log và phần tạm khác. Tác vụ lưu cả tệp nén và dữ liệu giải nén cùng lúc. Ba tệp độc lập có kích thước `(nén, sau giải nén)` lần lượt là A `(19, 150)`, B `(20, 161)` và C `(21, 150)`, đơn vị MiB. Quy tắc nhận là nhỏ hơn hoặc bằng giới hạn.

Yêu cầu đầu ra: lập bảng chấp nhận/từ chối cho từng tệp kèm thời điểm phát hiện lỗi; tính mức tệp tạm cực đại ở đúng hai giới hạn. Mô tả cách dừng giải nén và dọn dữ liệu khi vượt giới hạn mà không cần biết trước kích thước sau giải nén; không được coi giới hạn nén là giới hạn RAM.

### Bài 3 — Tính ngân sách và kiểm tra giả định triển khai

Một nhóm dự định chạy dịch vụ nhập dữ liệu với các dữ kiện độc lập sau:

- API có 2 bản sao, mỗi bản sao 2 tiến trình.
- Mỗi tiến trình API cho phép tối đa 6 kết nối cơ sở dữ liệu; không có kết nối tràn.
- Có 3 tiến trình nền, mỗi tiến trình cho phép tối đa 4 kết nối.
- Ngân sách cơ sở dữ liệu cấp cho API và worker là 40 kết nối. Đây là ngân sách sau khi đã trừ phần quản trị.
- Mỗi container API giới hạn 512 MiB RAM. Tiến trình điều phối dùng 20 MiB; mỗi tiến trình API có bộ nhớ nền 100 MiB.
- Mỗi container có thể xử lý đồng thời 4 yêu cầu, mỗi yêu cầu thêm tối đa 25 MiB trong mô hình ước lượng. Chưa có số đo cho phần phụ trội.
- Môi trường chạy không có trình biên dịch. Một dependency bắt buộc chưa được xác nhận có wheel phù hợp.

Yêu cầu:

1. Tính giới hạn kết nối tối đa trong cấu hình hiện tại.
2. Tính lại nếu chỉ tăng API lên 3 bản sao, giữ nguyên worker nền.
3. Ước lượng bộ nhớ mỗi container API trước phần phụ trội. Có thể kết luận chắc chắn không thiếu RAM không?
4. Chỉ ra điều gì phải xác minh trước khi cam kết triển khai dependency.
5. Viết một ràng buộc có đủ giá trị, phạm vi và cách kiểm tra.

### Bài 4 — Tổng hợp phương án phát hành bị ràng buộc

Dữ kiện: đích chạy bắt buộc là container Linux ARM64, CPython 3.12; không có compiler, không tải gói từ Internet lúc khởi động, hệ thống tệp gốc chỉ đọc. Chỉ `/tmp` được ghi với hạn mức 128 MiB. Thư viện native bắt buộc hiện chỉ có wheel x86_64 trong kho nội bộ, chưa có bằng chứng ARM64. CI được phép dùng runner ARM64 tương đương và compiler để tạo sản phẩm. Một tác vụ cần tối đa 60 MiB tệp tạm, phần dùng chung cần 20 MiB; nhóm đang đề xuất 3 tác vụ đồng thời trong một container. Không có số đo RAM đáng tin cậy.

Yêu cầu đầu ra: viết một bản quyết định ngắn gồm các điểm đang chặn phát hành, phương án xử lý và bằng chứng cần có. Tính số tác vụ đồng thời tối đa chỉ xét hạn mức tệp tạm; chỉ ra vì sao con số đó chưa đủ để chọn cấu hình cuối. Đưa ra ít nhất 3 tiêu chí nghiệm thu có thể kiểm tra mà không đổi đích chạy bắt buộc.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1**

| Thành phần | Python | OS/kiến trúc chính thức | Smoke test tối thiểu |
|---|---|---|---|
| CLI | CPython 3.11 | Windows 11 x86_64 | Cài mới, đọc tệp tiếng Việt trong đường dẫn có khoảng trắng, ghi báo cáo và kiểm tra mã thoát |
| CLI | CPython 3.12 | Windows 11 x86_64 | Cùng smoke test CLI trên đúng nhánh này |
| CLI | CPython 3.11 | Ubuntu 24.04 x86_64 | Cài mới, đọc/ghi báo cáo với quyền của người dùng triển khai |
| CLI | CPython 3.12 | Ubuntu 24.04 x86_64 | Cùng smoke test CLI trên đúng nhánh này |
| API | CPython 3.11 | Ảnh Ubuntu 24.04 x86_64 | Khởi động ảnh, gọi endpoint kiểm tra, dừng đúng thời hạn cấu hình |
| API | CPython 3.12 | Ảnh Ubuntu 24.04 x86_64 | Cùng smoke test API trên đúng nhánh này |

Chưa quảng bá ARM64 là được hỗ trợ vì chưa có bằng chứng cài đặt hay chạy; ghi nó là yêu cầu cần khảo sát và giao người xác nhận. `requires-python` chỉ giới hạn phiên bản trình thông dịch cho công cụ đóng gói, không xác nhận OS, kiến trúc hay dependency native. Ma trận có 6 tổ hợp chứ không phải tự nhân mọi OS cho cả API.

**Bài 2**

| Tệp | Kết quả theo giới hạn kích thước | Điểm kiểm tra và lý do |
|---|---|---|
| A | Chấp nhận | 19 ≤ 20 và 150 ≤ 160; tổng tệp tạm `19 + 150 + 20 = 189 MiB` không vượt 200 |
| B | Từ chối | Tệp nén 20 đạt biên, nhưng bộ đếm dữ liệu giải nén vượt 160 phải dừng; không giải nén hết rồi mới kiểm tra |
| C | Từ chối | Vượt 20 MiB ngay ở bước nhận tệp, không cần bắt đầu giải nén |

Ở hai giới hạn, tệp nén 20 MiB cộng dữ liệu giải nén 160 MiB và phần khác 20 MiB bằng đúng **200 MiB**. Đây là không gian trống bằng 0 theo mô hình: trước khi triển khai phải kiểm tra chi phí thực của hệ thống tệp và việc có phát sinh bản sao trung gian không; nếu có, giảm giới hạn hoặc tăng dung lượng. Đọc/giải nén theo khối, kiểm tra số byte tích lũy trước khi ghi vượt hạn mức, dừng và đóng luồng khi vi phạm, xóa cả tệp nén lẫn sản phẩm dở trong nhánh dọn dẹp. Dữ liệu và đối tượng trong RAM có thể lớn hơn số byte trên đĩa nên cần phép đo riêng.

**Bài 3**

1. API dùng tối đa `2 × 2 × 6 = 24`; worker nền dùng `3 × 4 = 12`. Tổng là **36 kết nối**, còn 4 trong ngân sách 40.
2. Với 3 bản sao API, tổng là `3 × 2 × 6 + 3 × 4 = 48`, vượt ngân sách **8 kết nối**. Cần thay đổi pool, mức đồng thời, số bản sao hoặc được cấp ngân sách cao hơn trước khi triển khai. Còn phải xét các bản sao chồng lấn nếu cách phát hành tạo ra chúng.
3. Bộ nhớ ước lượng là `20 + 2 × 100 + 4 × 25 = 320 MiB`. Còn 192 MiB trên giấy, nhưng chưa đủ cơ sở kết luận an toàn vì phần phụ trội và đỉnh thực tế chưa được đo.
4. Xác nhận có wheel và các thư viện chạy cần thiết cho đúng Python/OS/kiến trúc; nếu phải xây từ nguồn, xác định bước xây ở môi trường riêng và kiểm thử sản phẩm trong ảnh chạy. Không bắt đầu cài nguồn tại nơi triển khai rồi mới phát hiện thiếu compiler.
5. Ví dụ: “Mỗi container API không vượt 512 MiB theo cách tính bộ nhớ của nền tảng triển khai; xác minh bằng phép thử tải đại diện và đầu vào lớn nhất được phép, đồng thời kiểm tra hành vi khi tiến gần giới hạn.”

**Bài 4**

- **Chặn về dependency:** wheel x86_64 không phải sản phẩm cho ARM64. Thử tạo wheel trên runner CI tương đương, giữ đủ thư viện chia sẻ lúc chạy, đưa sản phẩm vào ảnh rồi cài và import trong ảnh đích. Đây là hướng cần xác minh, chưa phải bằng chứng chắc chắn build thành công; nếu không tạo được sản phẩm phù hợp, phải thay dependency hoặc điều chỉnh yêu cầu với bên có thẩm quyền.
- **Chặn về tệp tạm:** 3 tác vụ cần `3 × 60 + 20 = 200 MiB`, vượt 128. Chỉ xét tệp tạm, tối đa `floor((128 - 20) / 60) = 1` tác vụ; 2 tác vụ đã cần 140 MiB. Cấu hình tạm đặt 1, nhưng còn phải đo RAM, CPU và thời gian để quyết định có đạt năng lực phục vụ không.
- **Chặn về cách khởi động và quyền:** không cài gói khi khởi động; ảnh phải chứa đủ dependency và dữ liệu cần thiết. Mọi ghi tạm phải vào `/tmp`, không ghi cache hoặc log ra hệ thống tệp gốc chỉ đọc. Dọn tệp cả khi thành công, thất bại và thử lại để các tác vụ sau không thừa hưởng rác.
- **Bằng chứng nghiệm thu:** (1) ảnh ARM64 cài sẵn gói, import thư viện native và smoke test thành công khi chặn mạng ra ngoài; (2) chạy với hệ thống tệp gốc chỉ đọc, chỉ `/tmp` ghi được và không có lỗi ghi ngoài vùng cho phép; (3) tác vụ đầu vào cực đại với mức đồng thời 1 giữ tổng tệp tạm ≤ 128 MiB, sau lỗi vẫn dọn được; (4) phép thử có ghi hạn mức RAM/CPU thực tế, đỉnh RAM và thời gian xử lý đạt tiêu chí đã chốt. Không thể lấy phép tính tệp tạm làm bằng chứng đủ RAM.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `requires-python` hợp lệ không đủ để tuyên bố ứng dụng chạy trên mọi hệ điều hành?
2. Môi trường ảo, container và tệp khóa dependency tách biệt những vấn đề nào?
3. Vì sao tăng coroutine không tự giải quyết được một tác vụ Python nặng CPU?
4. Trong định luật Little, vì sao không thay thời gian trung bình bằng p95 rồi coi kết quả là mức đồng thời trung bình chính xác?
5. Điều gì xảy ra với ngân sách kết nối khi số bản sao tạm tăng trong lúc triển khai cuốn chiếu, dù pool mỗi tiến trình không đổi?
6. Một mô hình RAM thấp hơn hạn mức có chứng minh không xảy ra thiếu bộ nhớ không? Cần thêm bằng chứng gì?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Metadata này ràng buộc phiên bản Python, không kiểm chứng API hệ điều hành, kiến trúc, wheel hay thư viện chia sẻ. Cần cài và kiểm thử trên từng tổ hợp chính thức vì thành công trên một máy không bao phủ các tổ hợp còn lại.
2. Môi trường ảo tách gói Python; container đóng gói môi trường người dùng nhưng vẫn chịu kiến trúc, kernel và hạn mức của nền tảng; tệp khóa tái lập việc chọn phiên bản trong phạm vi công cụ và đích hỗ trợ. Không công cụ nào tự chứng minh hành vi đa nền tảng.
3. Coroutine giúp sắp xếp việc chờ I/O, không tự cung cấp thêm CPU. Phép tính hoặc lời gọi chặn trên event loop có thể làm đình trệ công việc khác; phải đo rồi xét tiến trình, luồng hoặc thư viện phù hợp với bản triển khai Python và hạn mức thật.
4. Quan hệ `L = λ × W` dùng các đại lượng trung bình trên cùng ranh giới hệ thống trong điều kiện ổn định. p95 là một phân vị chứ không phải trung bình; thay như vậy trộn hai loại thống kê và không còn tính đúng `L` trung bình.
5. Tổng kết nối tối đa tăng theo số bản sao vì mỗi bản sao tạo thêm các pool riêng. Phải tính cả giai đoạn chồng lấn và dịch vụ khác; nếu không, một cấu hình ổn định đạt ngân sách vẫn có thể vượt lúc phát hành.
6. Không, vì mô hình có thể bỏ sót native, cache, giải nén, biến động hoặc tính sai phần chia sẻ. Cần phép đo toàn container với hạn mức thực, tải đại diện, đầu vào biên và hành vi khi vượt giới hạn; ghi rõ điều kiện đo để biết kết quả áp dụng khi nào.

</details>

## Checklist nghiệm thu

Một kế hoạch môi trường đủ dùng cần trả lời rõ:

- [ ] Đã chốt bản triển khai Python, khoảng phiên bản và chính sách cập nhật.
- [ ] Đã chỉ rõ các tổ hợp OS/kiến trúc được hỗ trợ, thử nghiệm hoặc không hỗ trợ.
- [ ] Đã kiểm tra dependency native, thư viện hệ thống và cách cài khi không có Internet.
- [ ] Đã phân biệt môi trường xây dựng, kiểm thử và chạy.
- [ ] Đã ghi hạn mức CPU, RAM, tệp tạm, kết nối và thời gian cho từng thành phần.
- [ ] Đã tính ảnh hưởng của số tiến trình, số bản sao và công việc nền.
- [ ] Đã đặt giới hạn đầu vào cùng hành vi khi vượt giới hạn.
- [ ] Đã gắn các cam kết quan trọng với kiểm thử hoặc phép đo cụ thể.
- [ ] Đã ghi riêng những giả định chưa xác minh và người chịu trách nhiệm xác nhận.
- [ ] Đã thử đầu vào dưới, tại và trên giới hạn; lỗi có thông báo rõ và tệp tạm được dọn sau thất bại.
- [ ] Đã kiểm tra log preflight và báo cáo lỗi không chứa mật khẩu, token hoặc toàn bộ chuỗi kết nối.

## Tổng kết

Ràng buộc không chỉ để loại bỏ phương án. Chúng giúp chọn đúng mức độ phức tạp: một CLI nhỏ có thể không cần máy chủ, một báo cáo dài có thể cần worker nền, một giới hạn RAM thấp có thể đòi hỏi xử lý theo luồng. Khi hợp đồng môi trường rõ ràng, việc chọn framework, cơ sở dữ liệu, mô hình WSGI/ASGI và cách đóng gói sẽ dựa trên bằng chứng thay vì thói quen.

## Tài liệu tham khảo

- [Python Developer’s Guide — Status of Python versions](https://devguide.python.org/versions/): Tra cứu tình trạng bảo trì và vòng đời nhánh Python trước khi chọn hoặc cập nhật khoảng hỗ trợ.
- [PyPA — pyproject.toml specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/): Tra cứu trường `requires-python` trong metadata dự án và phân biệt metadata phiên bản với bằng chứng tương thích thực tế.
- [pip — pip download](https://pip.pypa.io/en/stable/cli/pip_download/): Tra cứu `--only-binary`, đích tải gói và các tùy chọn chọn wheel theo môi trường đích.
- [Python Standard Library — platform](https://docs.python.org/3/library/platform.html): Tra cứu API nhận diện bản triển khai Python và kiến trúc, cùng giới hạn của thông tin nền tảng dùng trong preflight.
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): Tra cứu cách áp hạn mức bộ nhớ/CPU cho container và lý do cần đo trong hạn mức thay vì suy từ cấu hình máy chủ.
