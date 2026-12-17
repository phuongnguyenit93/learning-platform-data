# Truyền cấu hình, secret và xử lý dữ liệu bền vững

> **Trọng tâm bài học:** Tách hợp đồng cấu hình công khai, tham chiếu secret đã duyệt và bằng chứng dữ liệu bền vững để đánh giá từng vòng đời độc lập. **Nguyên tắc cốt lõi:** Chỉ tiếp tục rà soát khi mọi bằng chứng bắt buộc đều đạt; thiếu hoặc sai thì dừng, giữ nguyên dữ liệu và không tìm giá trị secret để vượt điều kiện.

Một ứng dụng Python đóng gói trong container cần ba loại đầu vào có vòng đời khác nhau: cấu hình công khai, thông tin xác thực và dữ liệu phải được giữ lại. Gộp cả ba vào image có thể khiến mỗi lần thay cấu hình phải phát hành lại, vô tình lộ thông tin xác thực hoặc mất dữ liệu khi thay container.

Bài này thuộc chương **Container hóa** của học phần **PYTHON_APPLICATION_DEVELOPMENT**. Cách phân tách dưới đây áp dụng cho công cụ dòng lệnh, dịch vụ web WSGI/ASGI và tác vụ nền. Trọng tâm là thiết kế hợp đồng cấu hình và đọc bằng chứng an toàn trước khi triển khai, không phải vận hành hạ tầng thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại một đầu vào là cấu hình công khai, tham chiếu secret hay trạng thái bền vững.
- Phân biệt nội suy biến của Compose với môi trường mà tiến trình Python nhận được.
- Đặt điều kiện dừng khi thiếu cấu hình bắt buộc, thiếu tham chiếu secret đã duyệt hoặc thiếu bằng chứng về vùng lưu trữ.
- Đối chiếu dữ liệu tổng hợp trước và sau một lần thay thế phiên bản ứng dụng giả định.
- Lập biên bản kiểm tra chỉ gồm nhãn và cờ hiện diện, không chứa giá trị secret.

**Ranh giới thực hành**

**Toàn bộ tình huống là tổng hợp, thuộc phạm vi bài học và hoạt động ngoại tuyến.** Không cần cài Docker, không chạy Python hay container, không build image, không phát hành, không kết nối cơ sở dữ liệu hoặc nhà cung cấp secret. Các đoạn mã dùng để đọc và suy luận. Không thay dữ liệu mẫu bằng dữ liệu của hệ thống thật.

Không mở tệp xác thực, không đọc biến môi trường của máy, không tìm secret trong thư mục hoặc lịch sử, không gắn vùng lưu trữ thật. Bài không cung cấp đường dẫn đến tệp nhạy cảm, giá trị token, mật khẩu hay khóa mẫu. Tham chiếu secret chỉ có tên định danh tổng hợp và cờ `present`.

Nếu thiếu bất kỳ bằng chứng đầu vào bắt buộc nào, kết quả là **STOP**: giữ nguyên dữ liệu, ghi nhận nhãn điều kiện chưa đạt và chờ đúng bằng chứng được cấp. Không tự dò tìm thông tin thay thế hoặc tạo vùng dữ liệu trống để làm cho kiểm tra vượt qua.

## 1. Ba hợp đồng, ba trách nhiệm

Xét ứng dụng giả định `lesson-ledger`: một web API Python nhận yêu cầu, một worker xử lý công việc và một kho dữ liệu lưu bản ghi học tập. Không thành phần nào trong tình huống này là dịch vụ đang chạy.

| Loại | Ví dụ công khai trong bài | Hợp đồng cần xác định | Không nên làm |
|---|---|---|---|
| Cấu hình công khai | Chế độ `lesson`, mức log `INFO`, số worker `2` | Tên trường, kiểu, miền giá trị, nguồn và chính sách ghi đè | Coi mọi chuỗi đều hợp lệ hoặc để mặc định che lỗi |
| Tham chiếu secret | Nhà cung cấp tổng hợp đã duyệt, mã tham chiếu, `present: true` | Dịch vụ nào cần tham chiếu nào; thiếu thì dừng | Đưa nội dung secret vào image, mã nguồn hay báo cáo |
| Dữ liệu bền vững | Hai bản ghi hàng hóa giả định | Chủ sở hữu, định danh vùng lưu trữ, chính sách giữ lại, bằng chứng đối chiếu | Coi tuổi thọ container là tuổi thọ dữ liệu |
| Dữ liệu tạm | Bộ đệm có thể tái tạo | Có thể bỏ và tạo lại bằng cách nào | Đặt dữ liệu duy nhất vào khu vực chỉ dành cho dữ liệu tạm |

“Công khai” ở đây có nghĩa là được phép xuất hiện trong bài và bản rà soát cấu hình, không có nghĩa mọi tên máy, URL hay mã khách hàng đều công khai. Một chuỗi kết nối có thông tin xác thực phải được xử lý như secret; không đưa nguyên chuỗi vào nhóm cấu hình công khai rồi chỉ che vài ký tự.

Mô hình trách nhiệm:

```text
Image ứng dụng       -> mã Python + phụ thuộc + mặc định không nhạy cảm
Cấu hình công khai   -> hợp đồng tham số theo từng môi trường
Nhà cung cấp đã duyệt -> tham chiếu secret được cấp riêng cho từng dịch vụ
Kho dữ liệu          -> dữ liệu có vòng đời độc lập với phiên bản ứng dụng
```

Đây là sơ đồ thiết kế, không phải cấu hình triển khai. Việc tách biệt giúp cùng một bản ứng dụng được đánh giá với nhiều bộ cấu hình mà không phải sao chép secret hoặc dữ liệu vào image.

Luồng quyết định dưới đây chỉ mô tả việc đọc hồ sơ tổng hợp. Nhánh đạt cuối cùng không phải quyền khởi chạy ứng dụng:

```mermaid
flowchart TD
    A["Hồ sơ tổng hợp đúng phạm vi và chủ sở hữu"] --> B{"Schema và kiểu đầu vào đạt?"}
    B -->|Đạt| C{"Cấu hình công khai đúng hợp đồng?"}
    C -->|Đạt| D{"Cặp tham chiếu được duyệt và present là True?"}
    D -->|Đạt| E{"Vùng lưu trữ đúng định danh và có chính sách giữ?"}
    E -->|Đạt| F{"Bảng trước và sau đủ bằng chứng về kho và schema?"}
    F -->|Đạt| G{"Mã bản ghi và từng giá trị không đổi?"}
    G -->|Đạt| H["Ghi biên bản đạt rà soát tổng hợp ngoại tuyến"]
    B -->|Sai hoặc thiếu| X["STOP: giữ dữ liệu và ghi nhãn điều kiện chưa đạt"]
    C -->|Sai hoặc thiếu| X
    D -->|Sai hoặc thiếu| X
    E -->|Sai hoặc thiếu| X
    F -->|Sai hoặc thiếu| X
    G -->|Sai hoặc thiếu| X
```

Điều kiện phạm vi và chủ sở hữu ở điểm vào cũng bắt buộc: nếu không đạt thì chuyển thẳng sang STOP, không đánh giá tiếp các bằng chứng ngoài phạm vi.

## 2. Cấu hình công khai: khai báo rõ, kiểm tra sớm

### 2.1. Thiết lập hợp đồng trước khi truyền tham số

Trong tình huống này, nhóm sở hữu ứng dụng chọn hợp đồng sau:

| Trường | Dạng đầu vào | Giá trị chấp nhận trong bài | Khi thiếu hoặc sai |
|---|---|---|---|
| `APP_MODE` | Chuỗi | `lesson` | Dừng |
| `LOG_LEVEL` | Chuỗi | `INFO`, `WARNING`, `ERROR` | Dừng |
| `WORKER_COUNT` | Chuỗi số thập phân | `1`, `2`, `3`, `4` | Dừng |
| `DEBUG` | Chuỗi boolean | Cú pháp `true` hoặc `false`; chính sách bài chỉ cho `false` | Dừng |

Giới hạn bốn worker là **chính sách giả định của bài học**, không phải giới hạn của Python, WSGI, ASGI hoặc Docker. Phân biệt kiểm tra cú pháp với chính sách: `DEBUG="true"` có cú pháp hợp lệ nhưng không phù hợp chính sách của tình huống này.

Không dùng phép chuyển đổi độ đúng của một chuỗi để phân tích cờ boolean. Trong Python, chuỗi không rỗng như `"false"` vẫn có giá trị đúng khi kiểm tra truth value. Hãy so sánh với tập chuỗi được cho phép rồi chuyển đổi rõ ràng. Xem [quy tắc truth value của Python 3.11](https://docs.python.org/3.11/library/stdtypes.html#truth-value-testing).

### 2.2. Nội suy và môi trường tiến trình là hai bước khác nhau

Trong Compose, nội suy thay biểu thức bằng giá trị khi xử lý mô hình cấu hình. Một biến chỉ có trong `.env` không tự trở thành biến môi trường của tiến trình ứng dụng. Cần có khai báo truyền vào dịch vụ. Tài liệu [nội suy của Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) cũng quy định dạng `${VAR:?thông_báo}` yêu cầu biến tồn tại và không rỗng.

Đoạn sau **chỉ là trích đoạn để đọc cú pháp cấu hình công khai**, không phải tệp Compose đầy đủ và không dùng để chạy:

```yaml
services:
  web:
    environment:
      APP_MODE: "lesson"
      LOG_LEVEL: "INFO"
      WORKER_COUNT: "${LESSON_WORKER_COUNT:?Missing public setting}"
      DEBUG: "false"
```

Nếu đầu vào công khai tổng hợp `LESSON_WORKER_COUNT` là chuỗi `"2"`, trường được truyền cho ứng dụng là `WORKER_COUNT` với chuỗi `"2"`. Nếu thiếu hoặc rỗng, biểu thức yêu cầu dừng thay vì âm thầm dùng một giá trị khác. Biểu thức này không kiểm tra miền `1` đến `4`; hợp đồng Python vẫn phải kiểm tra phần đó.

Ở trường hợp đơn giản **không có nội suy và không có ghi đè từ dòng lệnh**, `environment` của dịch vụ ưu tiên hơn `env_file`, rồi mới đến mặc định `ENV` trong image. Có thêm nguồn nội suy hoặc ghi đè thì phải xét toàn bộ quy tắc, không áp dụng một thứ tự rút gọn cho mọi trường hợp. Xem [thứ tự ưu tiên biến môi trường của Compose](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/).

Quy trình rà soát của bài chỉ ghi nguồn dự kiến cho từng khóa công khai; không lấy môi trường thật của máy để chứng minh. Cũng không xuất toàn bộ cấu hình đã giải quyết hoặc toàn bộ môi trường ra màn hình vì chưa biết chúng có chứa thông tin nhạy cảm hay không.

## 3. Secret: giữ nội dung ngoài bài kiểm tra

Secret là dữ liệu cần bảo vệ; tham chiếu secret là cách chỉ ra tài nguyên cần dùng mà không sao chép nội dung của nó. Tên tham chiếu cũng có thể nhạy cảm trong thực tế, vì vậy ở đây chỉ dùng nhãn tổng hợp do bài học sở hữu.

Hồ sơ giả định chỉ chứa:

```yaml
secret_reference:
  provider: "approved-provider-demo"
  reference: "db-access-demo"
  present: true
```

Đây là **schema học tập tự định nghĩa**, không phải các khóa được Docker Compose nhận trực tiếp và không phải cấu hình tích hợp với một sản phẩm secret manager. `approved-provider-demo` là nhãn nhà cung cấp trong danh mục ngoại tuyến của bài, không trỏ đến dịch vụ thật. Cặp nhà cung cấp và mã tham chiếu phải khớp danh mục được duyệt; không chỉ kiểm tra rằng tên của nó không rỗng.

Ý nghĩa của `present` được giới hạn chặt:

- `true`: bằng chứng tổng hợp của bài đánh dấu tham chiếu có mặt.
- `false`, thiếu trường hoặc sai kiểu: chưa đáp ứng tiền điều kiện, phải dừng.
- Không trường hợp nào cho biết giá trị secret là gì, còn hạn hay đã xác thực thành công.

Trong Compose, việc khai báo secret ở cấp cao nhất không tự cấp quyền cho mọi dịch vụ; dịch vụ cần được cấp quyền tường minh. Đây là điểm quan trọng khi tách web, worker và công cụ bảo trì. Xem [Compose secrets reference](https://docs.docker.com/reference/compose-file/secrets/). Không suy ra rằng một tham chiếu tổng hợp trong bài đã tạo ra quyền truy cập thật.

Bảng phân quyền dự kiến cũng chỉ là thiết kế:

| Thành phần giả định | Nhu cầu | Quyết định thiết kế |
|---|---|---|
| Web API có truy vấn dữ liệu | Tham chiếu phục vụ truy cập kho dữ liệu | Chỉ tham chiếu được phê duyệt cho vai trò này |
| Worker có ghi dữ liệu | Tham chiếu theo vai trò worker | Không mặc nhiên kế thừa mọi quyền của web |
| Bộ dựng tài liệu ngoại tuyến | Không cần dữ liệu vận hành | Không nhận tham chiếu secret |

Docker lưu ý nguy cơ thông tin nhạy cảm trong biến môi trường bị lộ qua chẩn đoán hoặc log. Cơ chế secrets cung cấp cách cấp riêng thay vì đưa nội dung vào nhóm biến công khai. Quy ước tên biến kết thúc bằng `_FILE` chỉ được một số image hỗ trợ, không phải tính năng tự động cho mọi chương trình Python. Xem [hướng dẫn secrets của Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/).

Trong phạm vi bài, không đọc tệp secret, không gọi API của nhà cung cấp, không kiểm tra token bằng yêu cầu mạng. Nếu thiếu tham chiếu đã duyệt, không chuyển sang tìm biến môi trường, thư mục cá nhân hay thông tin của tài khoản khác. Mọi báo cáo chỉ có mã kết quả và cờ hiện diện cần thiết; không in đối tượng cấu hình hoặc nội dung lỗi đầu vào nguyên vẹn.

## 4. Volume: xác định vòng đời dữ liệu, không chỉ tên tài nguyên

Theo [vòng đời volume của Docker Engine](https://docs.docker.com/engine/storage/volumes/#a-volumes-lifecycle), dữ liệu trong volume nằm ngoài vòng đời của một container; lớp ghi của container bị mất khi container bị xóa. Vì vậy, thay container và xóa vùng dữ liệu là hai quyết định khác nhau.

Trong bài, dùng duy nhất định danh logic `lesson-volume-a`. Nó không phải đường dẫn trên máy, không phải mount đã tồn tại và không cấp quyền đọc bất kỳ ổ đĩa nào. Không có ví dụ gắn thư mục máy chủ hay đường dẫn tới dữ liệu thật.

Hợp đồng vùng lưu trữ cần trả lời:

1. **Ai sở hữu?** Nhóm tổng hợp `lesson-team`, không phải một nhóm không xác định.
2. **Dùng đúng vùng nào?** Định danh logic phải giữ ổn định qua lần thay ứng dụng giả định.
3. **Có bằng chứng hiện diện không?** Thiếu bằng chứng thì dừng, không tự tạo kho trống.
4. **Chính sách khi thay ứng dụng là gì?** Giữ nguyên dữ liệu và vùng lưu trữ.
5. **Dữ liệu có còn đúng không?** So sánh mã bản ghi, số lượng, giá trị và phiên bản schema.
6. **Khôi phục dựa vào đâu?** Cần kế hoạch sao lưu, bản sao độc lập và kiểm tra khôi phục riêng; bản đối chiếu trong bài chưa đáp ứng việc này.

Trong Compose, `external: true` của một volume nghĩa là tài nguyên được quản lý ngoài vòng đời ứng dụng; Compose không tạo mới và báo lỗi nếu thiếu. Tùy chọn `name` chỉ rõ tên tài nguyên tra cứu, không phải cơ chế bảo vệ khỏi mọi thao tác xóa. Đây là hai thuộc tính cần phân biệt khi đọc [Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/). Bài không đưa cấu hình mount có thể chạy.

Một volume bền vững **không đồng nghĩa** một bản sao lưu. Đây là suy luận thiết kế: nếu chỉ có một bản dữ liệu thì xóa nhầm, ghi sai hoặc hỏng hạ tầng vẫn có thể phá hỏng bản duy nhất. Không được kết luận “an toàn khi nâng cấp” chỉ vì đã đặt tên volume.

Với cơ sở dữ liệu, quyền ghi đồng thời và nâng cấp schema còn phụ thuộc hệ quản trị dữ liệu. Không cho nhiều worker ghi trực tiếp các tệp dữ liệu chỉ vì chúng cùng nhìn thấy một volume. Khi chưa có bằng chứng tương thích hoặc quy trình migration được duyệt, dừng ở bước rà soát, giữ nguyên kho cũ và không thử sửa nội dung để phù hợp phiên bản mới.

## 5. Sản phẩm mẫu: bộ rà soát lesson-ledger ngoại tuyến

**Kịch bản đầu-cuối:** Nhóm tổng hợp `lesson-team` cần đánh giá hồ sơ thay phiên bản `web-a` bằng `web-b`, trong khi vẫn dùng vùng logic `lesson-volume-a`. Đầu vào đầy đủ là `PLAN` và bảng trước/sau dưới đây; đọc tiếp bộ kiểm tra ở mục 6, đối chiếu dữ liệu ở mục 7 rồi lập mẫu biên bản cuối bài. Sản phẩm đầu ra là nhãn kiểm tra cố định cùng biên bản kết luận giới hạn trong phạm vi tổng hợp, không phải image, container hay kết quả xác thực dịch vụ.

Hồ sơ dưới đây do tác giả bài học tạo mới, chỉ chứa nhãn, số lượng hàng hóa giả định và cờ boolean. Phạm vi `synthetic-offline-v1` và chủ sở hữu `lesson-team` là các điều kiện bắt buộc, không phải bằng chứng về bất kỳ hệ thống vận hành nào.

```python
PLAN = {
    "scope": "synthetic-offline-v1",
    "owner": "lesson-team",
    "public": {
        "APP_MODE": "lesson",
        "LOG_LEVEL": "INFO",
        "WORKER_COUNT": "2",
        "DEBUG": "false",
    },
    "secret_reference": {
        "provider": "approved-provider-demo",
        "reference": "db-access-demo",
        "present": True,
    },
    "storage": {
        "logical_id": "lesson-volume-a",
        "owner": "lesson-team",
        "present": True,
        "preserve": True,
    },
}
```

Danh mục phê duyệt ngoại tuyến của tình huống chỉ có đúng một cặp: `approved-provider-demo` và `db-access-demo`. Không có cơ chế tự đăng ký nhà cung cấp hoặc tự thêm cặp mới khi kiểm tra thất bại.

Bằng chứng dữ liệu đi kèm:

| Thuộc tính | Trước lần thay giả định | Sau lần thay giả định |
|---|---|---|
| Chủ sở hữu | `lesson-team` | `lesson-team` |
| Định danh phiên bản chạy | `web-a` | `web-b` |
| Định danh vùng lưu trữ | `lesson-volume-a` | `lesson-volume-a` |
| Phiên bản schema | `1` | `1` |
| Số bản ghi | `2` | `2` |
| Bản ghi `item-a` | Số lượng `3` | Số lượng `3` |
| Bản ghi `item-b` | Số lượng `5` | Số lượng `5` |
| Tổng số lượng | `8` | `8` |

`web-a` và `web-b` chỉ là nhãn hai phiên bản chạy trong bảng, không phải container đã được tạo. Tổng `3 + 5 = 8` giúp phát hiện một số lỗi, nhưng không thay thế đối chiếu từng bản ghi. Hai tập dữ liệu khác nhau vẫn có thể có cùng tổng.

**Kết luận được phép:** bằng chứng tổng hợp mô tả một lần thay phiên bản ứng dụng mà định danh vùng lưu trữ và hai bản ghi giữ nguyên.

**Kết luận không được phép:** Docker đã chạy thành công; secret thật có hiệu lực; dữ liệu thật đã bền vững; có bản sao lưu dùng được; hoặc mọi lần nâng cấp tương lai đều an toàn.

**Phân tích lựa chọn thiết kế:**

1. Tách ba nhóm `public`, `secret_reference` và `storage` để mỗi loại có schema và điều kiện đạt riêng; cấu hình công khai hợp lệ không che được tham chiếu chưa được duyệt.
2. Chỉ nhận cặp tham chiếu trong danh mục ngoại tuyến và cờ hiện diện boolean; nhờ đó bài đánh giá tiền điều kiện mà không cần đọc hoặc sao chép nội dung secret.
3. Đối chiếu cả định danh kho, schema và từng mã bản ghi vì tên phiên bản chạy được phép đổi nhưng dữ liệu không được tự đổi. Tổng số lượng chỉ là phép kiểm bổ sung, không phải bằng chứng duy nhất.
4. Trả nhãn lỗi cố định và không sửa đối tượng đầu vào để biên bản không chứa giá trị bị từ chối, đồng thời hồ sơ ban đầu vẫn được giữ nguyên khi phải dừng.

**Nhánh ngoại lệ của sản phẩm:** Nếu chỉ đổi `secret_reference.present` thành `False`, mã ở mục 6 trả `STOP_SECRET_ABSENT`; không có kết luận đạt dù bảng dữ liệu còn nguyên. Nếu `PLAN` đạt nhưng thiếu bảng sau thay thế, chỉ ghi “chưa đủ bằng chứng” và giữ hồ sơ cũ. Cả hai nhánh đều không tự tìm secret, tạo kho hoặc tương tác với hệ thống thật.

## 6. Đọc bộ kiểm tra Python theo nguyên tắc fail closed

Đoạn mã sau dành cho Python 3.11, chỉ xử lý các đối tượng tổng hợp trong bộ nhớ. Nó không có thao tác hệ thống tệp, biến môi trường, tiến trình con, Docker hoặc mạng. Không cần chạy mã để hoàn thành bài học.

Bộ kiểm tra trả về nhãn cố định; không đưa giá trị đầu vào vào thông báo lỗi. Nó cũng từ chối các trường ngoài schema, tránh chấp nhận ngầm một trường chứa nội dung secret.

```python
APPROVED_REFERENCES = {
    ("approved-provider-demo", "db-access-demo"),
}


def check_plan(plan):
    required = {"scope", "owner", "public", "secret_reference", "storage"}
    if type(plan) is not dict or set(plan) != required:
        return ("STOP_PLAN_SCHEMA",)
    if (plan["scope"] != "synthetic-offline-v1"
            or plan["owner"] != "lesson-team"):
        return ("STOP_EVIDENCE_SCOPE",)

    public = plan["public"]
    public_keys = {"APP_MODE", "LOG_LEVEL", "WORKER_COUNT", "DEBUG"}
    if type(public) is not dict or set(public) != public_keys:
        return ("STOP_PUBLIC_SCHEMA",)
    if any(type(value) is not str for value in public.values()):
        return ("STOP_PUBLIC_TYPE",)
    if public["APP_MODE"] != "lesson":
        return ("STOP_PUBLIC_MODE",)
    if public["LOG_LEVEL"] not in {"INFO", "WARNING", "ERROR"}:
        return ("STOP_LOG_LEVEL",)
    if public["WORKER_COUNT"] not in {"1", "2", "3", "4"}:
        return ("STOP_WORKER_COUNT",)
    if public["DEBUG"] not in {"true", "false"}:
        return ("STOP_DEBUG_FORMAT",)
    debug_enabled = public["DEBUG"] == "true"
    if debug_enabled:
        return ("STOP_DEBUG_POLICY",)

    ref = plan["secret_reference"]
    if type(ref) is not dict or set(ref) != {"provider", "reference", "present"}:
        return ("STOP_SECRET_SCHEMA",)
    if type(ref["provider"]) is not str or type(ref["reference"]) is not str:
        return ("STOP_SECRET_REFERENCE",)
    pair = (ref["provider"], ref["reference"])
    if pair not in APPROVED_REFERENCES:
        return ("STOP_SECRET_REFERENCE",)
    if ref["present"] is not True:
        return ("STOP_SECRET_ABSENT",)

    storage = plan["storage"]
    storage_keys = {"logical_id", "owner", "present", "preserve"}
    if type(storage) is not dict or set(storage) != storage_keys:
        return ("STOP_STORAGE_SCHEMA",)
    if storage["logical_id"] != "lesson-volume-a":
        return ("STOP_STORAGE_ID",)
    if storage["owner"] != "lesson-team":
        return ("STOP_STORAGE_OWNER",)
    if storage["present"] is not True:
        return ("STOP_STORAGE_ABSENT",)
    if storage["preserve"] is not True:
        return ("STOP_PRESERVE_POLICY",)

    return ("READY_SYNTHETIC_REVIEW_ONLY",)


# Chỉ minh họa đầu ra nhãn cố định, không xuất PLAN hoặc các nhánh của nó.
for result_code in check_plan(PLAN):
    print(result_code)
```

Đọc từ trên xuống cho thấy:

- Bộ kiểm tra dừng ở lỗi đầu tiên. Sau khi sửa đúng bằng chứng tổng hợp, cần rà soát lại toàn bộ, không coi các nhánh chưa đi tới là đã đạt.
- `present` phải là boolean `True`. Chuỗi `"true"`, số `1`, `False` hoặc trường bị thiếu đều không được chấp nhận như bằng chứng hợp lệ.
- Không có giá trị dự phòng cho tham chiếu secret hoặc định danh lưu trữ. Không có hàm tạo volume, cấp quyền hay ghi dữ liệu.
- Hàm chỉ đọc các cấu trúc đầu vào, không sửa chúng. Nhãn thành công chỉ cho phép tiếp tục **rà soát tổng hợp**, không cho phép triển khai thật.
- Đoạn mã chưa kiểm tra bảng dữ liệu trước/sau. Đó là một lớp bằng chứng khác cần đối chiếu riêng, không được suy ra từ `check_plan`.

Với `PLAN` đã cho, nhãn dự kiến khi đọc mã là:

```text
READY_SYNTHETIC_REVIEW_ONLY
```

Đây là đầu ra suy luận từ mã và dữ liệu trong bài, **không phải log của một lần chạy**.

## 7. Đối chiếu độ bền vững mà không chạm dữ liệu thật

Thực hiện bằng cách đọc bảng ở mục 5 theo thứ tự:

1. Kiểm tra phạm vi tổng hợp và cùng chủ sở hữu. Không đối chiếu các bộ dữ liệu không được phép truy cập.
2. Xác nhận nhãn phiên bản chạy đổi từ `web-a` sang `web-b`; nếu không đổi thì bảng chưa mô tả việc thay phiên bản chạy.
3. Xác nhận định danh vùng lưu trữ vẫn là `lesson-volume-a`, không chỉ giống tên ứng dụng.
4. So sánh schema `1` với `1`; trường hợp schema đổi cần bằng chứng migration riêng.
5. So sánh tập mã bản ghi: vẫn là `item-a` và `item-b`, mỗi mã đúng một lần.
6. So sánh từng số lượng: `3` và `5`; sau đó mới kiểm tra tổng `8` như phép kiểm bổ sung.
7. Ghi kết quả là “đạt đối chiếu tổng hợp”, không ghi “đã kiểm thử triển khai”.

Nếu sai định danh volume nhưng các bản ghi trông giống nhau, không được kết luận cùng kho dữ liệu. Nếu đúng định danh nhưng bản ghi mất, không được kết luận dữ liệu được bảo toàn. Nếu không có bằng chứng sau thay thế, trạng thái là **chưa đủ bằng chứng**, không phải thành công.

Khi có sai khác, lựa chọn an toàn trong tình huống này là giữ nguyên hồ sơ ban đầu, ghi nhãn sai khác và dừng. Không sửa bảng “sau” để khớp bảng “trước”, không khởi tạo lại kho, không xóa tài nguyên và không sao chép dữ liệu vào một nơi mới chưa được phê duyệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Diễn giải `bool("false")` là cờ tắt | Chuỗi không rỗng có truth value đúng; ứng dụng có thể đi vào nhánh debug trái chính sách | Sai: chuyển trực tiếp chuỗi sang `bool`. Đúng: kiểm tra tập `{"true", "false"}`, so sánh với `"true"` rồi áp dụng chính sách chỉ cho tắt debug |
| Coi khóa có trong `.env` là chắc chắn đã tới tiến trình Python | Nhầm nguồn nội suy với khai báo truyền môi trường; tiến trình có thể thiếu khóa bắt buộc | Đối chiếu tên đầu vào nội suy và trường `environment` dự kiến bằng tài liệu tổng hợp; sau đó kiểm tra schema đầu vào, không đọc môi trường máy thật |
| Chấp nhận mọi nhà cung cấp khi thấy `present: True` | Cờ hiện diện không chứng minh cặp tham chiếu được phê duyệt; một nhãn ngoài danh mục có thể lọt qua | Kiểm tra cả cặp `provider` và `reference` trước cờ hiện diện; không khớp thì `STOP_SECRET_REFERENCE`, không thử lấy nội dung để kiểm tra |
| Tạo một vùng trống để chữa `storage.present: False` | Biến thiếu bằng chứng thành một kho khác, làm mất cơ sở chứng minh dữ liệu cũ còn nguyên | Ghi `STOP_STORAGE_ABSENT`, giữ nguyên hồ sơ và dữ liệu; chờ bằng chứng đúng kho được cấp, không tạo hoặc gắn vùng thay thế |
| Chỉ so tổng `8` rồi đánh dấu bảo toàn | Hai giá trị `3, 5` có thể bị đổi thành `4, 4` mà tổng không đổi; mất tính toàn vẹn từng bản ghi | So tập mã duy nhất và từng giá trị trước, rồi mới dùng số bản ghi và tổng làm phép kiểm bổ sung |
| Ghi “triển khai thành công” từ nhãn `READY_SYNTHETIC_REVIEW_ONLY` | Nhãn chỉ phản ánh các nhánh kiểm tra `PLAN`; chưa kiểm tra bảng dữ liệu, dịch vụ thật hay khôi phục | Ghi riêng kết quả kế hoạch và kết quả đối chiếu trước/sau; biên bản chỉ kết luận đạt rà soát tổng hợp khi đủ cả hai, không suy rộng sang vận hành |

## Bài thực hành

Mỗi ca dưới đây **độc lập**, bắt đầu từ `PLAN` và bảng dữ liệu ban đầu. Chỉ thay đúng điều được nêu; không cộng dồn thay đổi và không thực hiện trên hệ thống thật.

Với mỗi ca, đầu ra cần có nhãn cố định nếu bộ kiểm tra trả nhãn, hoặc quyết định đối chiếu nếu ca nằm ngoài hàm; kèm một câu giải thích và hành động giữ nguyên dữ liệu khi chưa đạt. Giải bằng đọc mã và bảng, không thực thi.

### Đề bài

1. Bỏ trường `DEBUG` khỏi nhóm `public`. Bộ kiểm tra trả nhãn nào? Có được dùng một mặc định tự chọn không?
2. Đổi `DEBUG` thành chuỗi `"true"`. Đây là lỗi cú pháp hay lỗi chính sách?
3. Giữ nguyên mã tham chiếu nhưng `present` là `False`. Báo cáo có được chứa nội dung secret để giải thích không?
4. Đổi nhà cung cấp thành nhãn tổng hợp `unapproved-provider-demo`, vẫn giữ `present: True`. Chỉ có cờ hiện diện có đủ không?
5. Đổi `storage.present` thành `False`. Có được tự tạo kho trống và chép hai bản ghi vào để tiếp tục không?
6. Ở bảng “sau”, giữ nguyên volume nhưng đổi số lượng `item-a` thành `4` và `item-b` thành `4`. Tổng vẫn là `8`; kết luận thế nào?
7. Ở bảng “sau”, giữ nguyên hai bản ghi nhưng đổi định danh vùng lưu trữ thành `lesson-volume-b`. Có chứng minh được tính liên tục của cùng kho không?
8. Tất cả kiểm tra `PLAN` đạt nhưng không có bảng “sau”. Đã đủ chứng minh dữ liệu bền vững chưa?

<details>
<summary>Đáp án gợi ý cho 8 bài thực hành</summary>

### Tự đối chiếu

| Ca | Kết quả | Giải thích |
|---|---|---|
| 1 | `STOP_PUBLIC_SCHEMA` | Thiếu khóa bắt buộc; không tự thêm mặc định |
| 2 | `STOP_DEBUG_POLICY` | Chuỗi có cú pháp đúng nhưng trái chính sách bài |
| 3 | `STOP_SECRET_ABSENT` | Chỉ báo vắng mặt; không đọc hoặc in secret |
| 4 | `STOP_SECRET_REFERENCE` | Cặp tham chiếu không thuộc danh mục đã duyệt |
| 5 | `STOP_STORAGE_ABSENT` | Dừng và bảo toàn dữ liệu, không khởi tạo thay thế |
| 6 | Không đạt đối chiếu dữ liệu | Hai giá trị đổi dù số bản ghi và tổng không đổi |
| 7 | Không đạt đối chiếu định danh | Bản ghi giống nhau không chứng minh cùng kho |
| 8 | Chưa đủ bằng chứng | Cổng kiểm tra kế hoạch không thay thế bằng chứng dữ liệu |

Trong cả tám ca, không có căn cứ để thay đổi dữ liệu: chỉ ghi kết quả tương ứng và giữ nguyên hồ sơ ban đầu. Các ca 6–8 không có nhãn trả về riêng từ `check_plan`, vì hàm đó không đọc bảng dữ liệu; không tự gán thêm mã lỗi như thể chúng đã có trong mã nguồn.

</details>

## Câu hỏi tự kiểm tra

1. `LOG_LEVEL`, cặp `provider`/`reference` và số lượng của `item-a` thuộc ba nhóm hợp đồng nào? Vì sao không gom tất cả vào image?
2. Vì sao biểu thức nội suy yêu cầu giá trị không rỗng vẫn chưa chứng minh `WORKER_COUNT` nằm trong miền cho phép?
3. Cờ hiện diện của một tham chiếu đã duyệt có chứng minh secret còn hạn và ứng dụng đã được xác thực không?
4. Vì sao dữ liệu có vòng đời độc lập với container vẫn cần kế hoạch sao lưu và kiểm tra khôi phục?
5. Khi bộ kiểm tra trả lỗi đầu tiên ở nhóm công khai, có thể coi các nhánh secret và storage là đạt không? Giải thích thứ tự kiểm tra.

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. `LOG_LEVEL` là cấu hình công khai; cặp nhãn thuộc tham chiếu secret; số lượng của `item-a` là dữ liệu cần giữ bền vững. Ba loại có vòng đời khác nhau nên gom vào image sẽ buộc phát hành lại khi đổi cấu hình, có nguy cơ lộ secret hoặc làm dữ liệu phụ thuộc phiên bản ứng dụng.
2. Không rỗng chỉ là một tiền điều kiện ở bước nội suy. Chuỗi `"9"` vẫn không rỗng nhưng trái miền `{"1", "2", "3", "4"}` của bài, nên kiểm tra hợp đồng Python vẫn cần thiết.
3. Không. Cờ chỉ mô tả sự hiện diện trong bằng chứng tổng hợp; bài không đọc giá trị, kiểm tra hạn hay gọi dịch vụ để xác thực, nên không được suy ra các kết quả đó.
4. Vòng đời độc lập chỉ tách dữ liệu khỏi lần thay container. Bản duy nhất vẫn có thể bị xóa nhầm hoặc ghi sai; cần bản sao độc lập và bằng chứng khôi phục riêng mới đánh giá được khả năng phục hồi.
5. Không. Hàm trả ngay tại lỗi đầu tiên nên các nhánh sau có thể chưa được đánh giá. Sau khi có bằng chứng sửa đúng điều kiện đầu tiên, phải đọc lại toàn bộ chuỗi kiểm tra, không đánh dấu đạt các nhánh chưa đi tới.

</details>

## Mẫu biên bản an toàn

Một biên bản đủ dùng cho tình huống ban đầu có thể là:

```text
Phạm vi: synthetic-offline-v1
Chủ sở hữu dữ liệu tổng hợp: lesson-team
Hợp đồng cấu hình công khai: đạt
Tham chiếu thuộc danh mục được duyệt: có
Tham chiếu hiện diện trong bằng chứng tổng hợp: có
Vùng lưu trữ logic hiện diện trong bằng chứng tổng hợp: có
Chính sách giữ dữ liệu: có
Đối chiếu định danh vùng lưu trữ: đạt
Đối chiếu schema và từng bản ghi: đạt
Kết luận: đạt rà soát tổng hợp ngoại tuyến
Triển khai, xác thực dịch vụ và khôi phục thực tế: chưa thực hiện
```

Biên bản không cần chứa giá trị đầu vào không hợp lệ, tên tài khoản thật, đường dẫn lưu secret hoặc bản chụp cấu hình đầy đủ. Khi một điều kiện chưa đạt, thay kết luận bằng “dừng” và mã lỗi cố định; không ghi thêm nội dung nhạy cảm để giải thích cho mã lỗi.

## Checklist nghiệm thu

- [ ] Xác nhận mọi dữ kiện thuộc `synthetic-offline-v1` và chủ sở hữu tổng hợp `lesson-team`; không dùng dữ liệu hệ thống thật.
- [ ] Đối chiếu đủ bốn khóa công khai, đúng kiểu chuỗi, miền giá trị và chính sách `DEBUG` chỉ cho `"false"`.
- [ ] Phân biệt nguồn nội suy và khai báo `environment` dự kiến; không dùng sự có mặt trong `.env` làm bằng chứng tiến trình đã nhận khóa.
- [ ] Chỉ chấp nhận cặp tham chiếu trong danh mục đã duyệt và `present` là boolean `True`; hồ sơ không chứa giá trị secret hoặc trường ngoài schema.
- [ ] Kiểm tra đúng định danh, chủ sở hữu, cờ hiện diện và chính sách giữ dữ liệu của vùng logic; thiếu bằng chứng thì dừng, không tạo kho trống.
- [ ] Có đủ bảng trước/sau mô tả đổi nhãn phiên bản chạy nhưng giữ định danh vùng lưu trữ; không chỉ so tên ứng dụng.
- [ ] Xác nhận schema không đổi; nếu thay schema mà thiếu bằng chứng migration được duyệt thì giữ kho cũ và dừng rà soát.
- [ ] Đối chiếu tập mã bản ghi không trùng, từng số lượng, số bản ghi và tổng; không coi tổng bằng nhau là đủ.
- [ ] Rà lại mọi nhánh sau khi điều kiện lỗi đầu tiên được giải quyết; không tự đánh dấu đạt các nhánh chưa được đánh giá.
- [ ] Ghi biên bản chỉ bằng nhãn và cờ cần thiết, phân biệt đạt kế hoạch với đạt đối chiếu; không nhận là đã chạy, triển khai, xác thực hay khôi phục thực tế.
- [ ] Khi bất kỳ điều kiện nào thiếu hoặc sai, giữ nguyên dữ liệu và hồ sơ; không tìm credentials, đọc môi trường thật, gắn vùng lưu trữ hay gọi dịch vụ để vượt kiểm tra.

## Tổng kết

Cấu hình công khai phải có hợp đồng và nguồn rõ ràng. Secret chỉ được biểu diễn trong bài bằng tham chiếu tổng hợp đã duyệt và cờ hiện diện, không bằng nội dung. Dữ liệu bền vững cần định danh kho ổn định, chủ sở hữu rõ ràng và bằng chứng giữ nguyên từng bản ghi qua lần thay ứng dụng giả định.

Điểm quyết định không phải “có thể khởi động hay không”, mà là **đã đủ bằng chứng để tiếp tục trong đúng phạm vi được phép hay chưa**. Thiếu bằng chứng thì dừng; giữ nguyên dữ liệu và không tìm cách vượt điều kiện bằng cách lấy thêm thông tin xác thực, tạo tài nguyên hoặc tương tác với dịch vụ thật.

## Tài liệu tham khảo

- [Python 3.11: Truth Value Testing](https://docs.python.org/3.11/library/stdtypes.html#truth-value-testing): Tra quy tắc độ đúng của chuỗi để phân biệt kiểm tra truth value với phân tích cờ boolean.
- [Docker Compose: Interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): Tra cách nội suy biến và biểu thức bắt buộc biến tồn tại, không rỗng.
- [Docker Compose: Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): Tra thứ tự ưu tiên khi nhiều nguồn cùng định nghĩa biến môi trường.
- [Docker Compose: Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/): Tra nguyên tắc cấp secret cho từng dịch vụ, tách khỏi cấu hình công khai; không dùng để lấy secret trong bài.
- [Docker Engine: Volumes](https://docs.docker.com/engine/storage/volumes/#a-volumes-lifecycle): Tra vòng đời dữ liệu volume so với vòng đời container và lớp ghi của container.
- [Docker Compose: Volumes reference](https://docs.docker.com/reference/compose-file/volumes/): Tra ý nghĩa của `external` và `name`, không nhầm tên vùng lưu trữ với chính sách chống xóa.
