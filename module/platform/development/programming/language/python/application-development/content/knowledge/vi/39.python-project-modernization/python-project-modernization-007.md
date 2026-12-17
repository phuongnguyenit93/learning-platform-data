# Chuyển mã cũ sang API được hỗ trợ bằng thay đổi nhỏ, giữ kiểm thử hồi quy cho hành vi công khai

> **Trọng tâm bài học:** chuyển một chỗ gọi Flask đã lỗi thời sang API được hỗ trợ nhưng giữ hợp đồng tải CSV mà người sử dụng quan sát được. **Nguyên tắc cốt lõi:** xác định bằng chứng phiên bản và kiểm thử ở ranh giới công khai trước khi sửa, tách đổi API khỏi đổi nghiệp vụ và không gọi dự đoán từ mã là kết quả kiểm chứng đã chạy.

## Mục tiêu học tập

- Phân biệt API bị khuyến cáo ngừng dùng với API đã bị loại bỏ.
- Tách hợp đồng công khai của ứng dụng khỏi chi tiết triển khai của thư viện.
- Lập một thay đổi chuyển đổi có bằng chứng phiên bản và phạm vi rõ ràng.
- Thiết kế kiểm thử hồi quy phát hiện thay đổi ngoài ý muốn mà không khóa cứng cách cài đặt cũ.
- Nêu chính xác điều đã được chứng minh và điều còn phải xác minh trước khi phát hành.

Một ứng dụng Python có thể vẫn trả kết quả đúng nhưng phụ thuộc vào tham số đã lỗi thời của framework. Khi nâng thư viện, lỗi chỉ xuất hiện ở một đường đi ít dùng, chẳng hạn tải tệp báo cáo. Cách xử lý tốt không phải là viết lại toàn bộ chức năng. Ta xác định API cần thay, mô tả điều người dùng đang nhận được, bổ sung kiểm thử ở ranh giới đó rồi chuyển từng chỗ gọi với phạm vi đủ nhỏ để giải thích và hoàn tác.

Trong chương **Hiện đại hóa dự án Python**, bài này tập trung vào mã do nhóm sở hữu. Đây là một phần của việc xây dựng và phát hành ứng dụng Python: thay cách tích hợp framework nhưng không vô tình đổi giao thức HTTP, nội dung xuất ra hay cách báo lỗi. Cùng tư duy đó còn áp dụng cho công cụ dòng lệnh, lớp truy cập dữ liệu và tác vụ nền; không cần đổi kiến trúc máy chủ chỉ để thay một tham số.

**Giới hạn minh họa:** toàn bộ dữ liệu trong bài là dữ liệu tổng hợp, nằm trong bộ nhớ, không có dữ liệu cá nhân, cơ sở dữ liệu, dịch vụ ngoài hay máy chủ đang chạy. Các đoạn Python và kiểm thử chỉ để đọc, các kết quả đều là **dự đoán từ mã và tài liệu**, không phải nhật ký chạy. Bài này không thực thi mã, kiểm thử hoặc CI, không cài gói và không triển khai ứng dụng.

## 1. Điều cần giữ không phải là từng dòng mã cũ

### Ba khái niệm dễ bị trộn lẫn

**API của thư viện** là giao diện mà mã ứng dụng gọi, ví dụ tên tham số của `flask.send_file`. **API công khai của ứng dụng** là điều bên sử dụng quan sát được, ví dụ URL tải CSV, mã trạng thái và tên tệp tải xuống. **Chi tiết nội bộ** là tên hàm trợ giúp, số lần gọi hàm hay cách tổ chức các module mà bên ngoài không được hứa sẽ giữ nguyên.

Khi đổi API thư viện, mục đích thường là thay loại thứ nhất để giữ loại thứ hai. Không cần giữ nguyên loại thứ ba nếu nó không có người sử dụng hợp lệ phụ thuộc vào.

| Khái niệm | Ý nghĩa trong công việc chuyển đổi | Không được suy ra |
| --- | --- | --- |
| Deprecated | Nhà phát triển thư viện khuyến cáo chuyển đi; API có thể vẫn hoạt động ở phiên bản đó | Không có cảnh báo thì API chắc chắn còn được hỗ trợ |
| Removed | API không còn được cung cấp trong phiên bản đang xét | Đổi tên theo phỏng đoán là đủ để tương thích |
| Public behavior | Đầu vào và kết quả quan sát được mà ứng dụng đã cam kết | Mọi chi tiết tình cờ của framework đều là hợp đồng |
| Regression | Hành vi đã được chấp nhận bị thay đổi ngoài ý muốn | Mọi thay đổi so với chương trình cũ đều là lỗi cần giữ lại |

Một lỗi rò rỉ dữ liệu không trở thành yêu cầu chỉ vì chương trình cũ từng có lỗi đó. Nếu phát hiện hành vi sai hoặc không an toàn, ghi nhận và xử lý bằng thay đổi được phê duyệt riêng, có hợp đồng mới và kiểm thử phù hợp. Không dùng nhãn “hiện đại hóa” để lén đổi nghiệp vụ; cũng không dùng “tương thích” để hợp thức hóa lỗi nguy hiểm.

### Chỉ sửa phần mình sở hữu

Trước khi viết bản vá, phân loại nơi gọi API:

- Mã ứng dụng do nhóm quản lý: có thể sửa trực tiếp và thêm kiểm thử.
- Wrapper do nhóm viết: kiểm tra cả người gọi wrapper lẫn chỗ nó gọi thư viện.
- Mã sinh tự động: sửa nguồn sinh hoặc cấu hình sinh, không chỉ sửa đầu ra sẽ bị ghi đè.
- Gói bên thứ ba hoặc thư mục môi trường ảo: tìm bản phát hành tương thích hoặc phương án thay thế; không sửa lén bản cài đặt để làm lỗi biến mất.

Một kết quả tìm kiếm chỉ cho biết có chuỗi ký tự, chưa chứng minh đó là lời gọi cần sửa. Chuỗi cũ có thể xuất hiện trong tài liệu lịch sử, kiểm thử cảnh báo, tên tham số thuộc wrapper riêng hoặc nhánh hỗ trợ phiên bản khác.

## 2. Chốt phiên bản và đọc đúng bằng chứng

Ví dụ xuyên suốt dùng API Flask. Mốc cũ để đọc mã là **Flask 2.0.3**; đích minh họa là **API của dòng Flask 3.1.x**, với chữ ký được đối chiếu ở tag **3.1.2**. Đây là các mốc học tập, không phải yêu cầu cài hoặc khuyến nghị chọn một bản vá cũ cho sản phẩm mới. Runtime mục tiêu giả định của bài là CPython 3.13; môi trường cũ chỉ là thông tin lưu trữ, không được giả định tương thích với runtime mới.

Điểm cần biết về lịch sử API:

- `download_name` thay cho `attachment_filename` từ Flask 2.0.
- Giai đoạn dùng được tên cũ được kéo dài; tên cũ thực sự bị bỏ ở Flask 2.2.0.

Đối chiếu [chữ ký tại tag Flask 2.0.3](https://github.com/pallets/flask/blob/2.0.3/src/flask/helpers.py) với [changelog Flask 2.1.0 và 2.2.0](https://flask.palletsprojects.com/en/stable/changes/#version-2-2-0). Điều này cũng minh họa vì sao không nên lấy riêng câu dự báo trong một cảnh báo cũ làm bằng chứng cho ngày loại bỏ thực tế.

Để tránh suy luận quá mức, lập bảng kiểm chứng trước khi sửa:

| Câu hỏi | Bằng chứng cần có | Kết luận giới hạn cho bài này |
| --- | --- | --- |
| Tên tham số mới có tồn tại ở đích không? | Chữ ký API hoặc mã nguồn gắn tag | Có `download_name` ở tag Flask 3.1.2 |
| Có thể sửa mã trước khi nâng thư viện không? | Chữ ký ở nền cũ | Flask 2.0.3 đã nhận tên mới |
| Chương trình cũ có chạy nguyên vẹn trên đích không? | Các chỗ gọi và chữ ký đích | Nhánh còn truyền tên cũ có rủi ro lỗi khi được gọi |
| Cả dự án có nâng được không? | Runtime, extension, phụ thuộc bắc cầu, cấu hình, kiểm thử | Chưa đủ bằng chứng chỉ từ một hàm |
| Đã giữ hành vi HTTP ngoài ứng dụng chưa? | Kiểm thử ứng dụng và môi trường triển khai | Bài đọc này chưa xác minh điều đó |

[Chữ ký `send_file` tại tag Flask 3.1.2](https://github.com/pallets/flask/blob/3.1.2/src/flask/helpers.py) dùng `download_name`, không nhận `attachment_filename`. Đây là bằng chứng cho thay đổi chỗ gọi, không phải chứng nhận tương thích toàn bộ dự án.

Trong công việc thật, còn phải ghi phiên bản Python, Flask, Werkzeug, extension liên quan và cách khóa phụ thuộc của dự án. Không chỉ nâng một gói rồi để phần còn lại được giải quyết ngẫu nhiên. Nếu chưa có bộ phiên bản nền có thể tái lập, ghi rõ thiếu bằng chứng nền thay vì tuyên bố “trước và sau tương đương”.

## 3. Đặc tả một hợp đồng nhỏ trước khi chạm vào mã

Giả sử nhóm sở hữu một ứng dụng xuất danh mục thử nghiệm. Nó có đúng một chức năng đang xét:

```text
GET /exports/catalog.csv
GET /exports/catalog.csv?set=all
GET /exports/catalog.csv?set=empty
```

Bộ dữ liệu `all` có một mặt hàng giả lập: mã `A1`, nhãn `Trà`. Bộ `empty` không có mặt hàng. Đây không phải tính năng đọc tệp theo tên người dùng; query chỉ chọn một khóa trong tập cố định.

Hợp đồng đã được chấp nhận cho các yêu cầu GET thông thường, không kèm header điều kiện hoặc Range:

| Ca | Đầu vào | Kết quả phải giữ |
| --- | --- | --- |
| C1 | Không có query `set` | Tương đương `set=all` |
| C2 | `set=all` | 200; body là UTF-8 của `sku,label\nA1,Trà\n` |
| C3 | `set=empty` | 200; body là `b"sku,label\n"`, vẫn có dòng tiêu đề |
| C4 | `set=missing` | 400; đối tượng JSON bằng `{"error": "unknown_set"}` |
| C5 | `set=` | Cùng lỗi 400 như C4, không được tự đổi thành mặc định |
| C6 | Hai lần tải `all` liên tiếp | Cả hai body đều đầy đủ, không dùng chung con trỏ stream |
| C7 | Mọi lần tải CSV thành công | MIME type `text/csv`; disposition là `attachment`; tên tải xuống `catalog.csv` |

Việc giữ `\n` ở cuối mỗi dòng và không thêm BOM là một phần của hợp đồng fixture này. Ta so sánh bytes cho CSV vì encoding và xuống dòng có thể ảnh hưởng chương trình đọc tệp. Ngược lại, với JSON lỗi, thứ tự khóa hoặc khoảng trắng không phải điều khách hàng đã được hứa; so sánh đối tượng đã giải mã phù hợp hơn.

Không tự nhận bảng trên bao phủ toàn bộ HTTP. HEAD, Range, cache, xác thực, phân quyền, tên tệp Unicode và middleware không thuộc fixture tối giản. Nếu ứng dụng thực có hợp đồng ở các mặt đó, phải bổ sung ca tương ứng trước khi kết luận tương thích. “Không nằm trong ví dụ” không có nghĩa là “được phép bỏ trong sản phẩm”.

## 4. Mã nền: một chỗ gọi đã lỗi thời trong chức năng đúng

Đoạn dưới mô tả nội dung giả định của `catalog_app.py` ở nền cũ. Không tạo hoặc chạy tệp này trong bài. Để giữ ví dụ tự chứa, dữ liệu nằm ngay trong factory và mỗi yêu cầu tạo stream riêng.

```python
from io import BytesIO

from flask import Flask, jsonify, request, send_file


def create_app():
    app = Flask(__name__)
    datasets = {
        "all": "sku,label\nA1,Trà\n".encode("utf-8"),
        "empty": b"sku,label\n",
    }

    @app.get("/exports/catalog.csv")
    def export_catalog():
        selection = request.args.get("set", "all")
        if selection not in datasets:
            return jsonify(error="unknown_set"), 400

        return send_file(
            BytesIO(datasets[selection]),
            mimetype="text/csv",
            as_attachment=True,
            attachment_filename="catalog.csv",  # API cũ
        )

    return app
```

Trong mã này, nhánh lỗi xảy ra trước lời gọi `send_file`. Bởi vậy một kiểm thử chỉ gửi `set=missing` có thể không nhận ra vấn đề ở tham số cũ. Tương tự, một kiểm tra chỉ import module không nhất thiết chạm vào đường đi tải CSV.

`BytesIO` là stream nhị phân trong bộ nhớ theo [tài liệu Python 3.13 về `io`](https://docs.python.org/3.13/library/io.html#io.BytesIO). Fixture không đọc hay ghi tệp hệ điều hành. Việc tạo mới stream trong từng yêu cầu còn làm trạng thái đọc không bị dùng lại giữa hai lần tải.

## 5. Giữ kiểm thử ở ranh giới công khai

### Kiểm thử đặc tả hành vi hiện hữu

Một **characterization test** ghi lại hành vi đang được chấp nhận trước khi thay cách cài đặt. Nó hữu ích khi tài liệu cũ thiếu, nhưng người viết vẫn phải quyết định hành vi nào là yêu cầu và hành vi nào là lỗi. Với fixture này, bảng C1–C7 là nguồn mong đợi, không phải kết quả được tự động chụp từ mã mới.

Không viết kỳ vọng bằng cách import `datasets` từ ứng dụng rồi so sánh ứng dụng với chính nó. Nếu ai đó xóa dòng tiêu đề trong hằng số dùng chung, cả chương trình và kiểm thử có thể cùng sai mà vẫn trùng nhau. Giá trị mong đợi nên được viết độc lập từ hợp đồng nhỏ đã duyệt.

Flask cung cấp test client để kiểm tra yêu cầu mà không cần chạy máy chủ thật. Ta kiểm tra response thay vì mock `send_file` và đếm lời gọi. Xem [Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/#sending-requests-with-the-test-client).

Đoạn kiểm thử sau chỉ là mã minh họa để đọc. Nó giả định có module `catalog_app` như phần trước, dùng `unittest` và test client. Nó không được thực thi trong bài.

```python
import unittest

from werkzeug.http import parse_options_header

from catalog_app import create_app


class CatalogContractTests(unittest.TestCase):
    def setUp(self):
        app = create_app()
        app.config["TESTING"] = True
        self.client = app.test_client()

    def get_response(self, query_string=None):
        response = self.client.get(
            "/exports/catalog.csv",
            query_string=query_string,
            buffered=True,
        )
        self.addCleanup(response.close)
        return response

    def assert_csv(self, response, expected_body):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "text/csv")
        disposition, options = parse_options_header(
            response.headers.get("Content-Disposition", "")
        )
        self.assertEqual(disposition, "attachment")
        self.assertEqual(options.get("filename"), "catalog.csv")
        self.assertEqual(response.data, expected_body)

    def test_default_and_explicit_all(self):
        expected = "sku,label\nA1,Trà\n".encode("utf-8")
        for query in (None, {"set": "all"}):
            with self.subTest(query=query):
                self.assert_csv(self.get_response(query), expected)

    def test_empty_keeps_header(self):
        response = self.get_response({"set": "empty"})
        self.assert_csv(response, b"sku,label\n")

    def test_invalid_and_blank_are_errors(self):
        for value in ("missing", ""):
            with self.subTest(value=value):
                response = self.get_response({"set": value})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.mimetype, "application/json")
                self.assertEqual(
                    response.get_json(), {"error": "unknown_set"}
                )
                self.assertNotIn("Content-Disposition", response.headers)

    def test_repeated_downloads_have_complete_body(self):
        expected = "sku,label\nA1,Trà\n".encode("utf-8")
        for attempt in range(2):
            with self.subTest(attempt=attempt):
                self.assert_csv(
                    self.get_response({"set": "all"}), expected
                )
```

`parse_options_header` trả phần giá trị chính và các tham số của header; ở đây chỉ dùng tên tệp ASCII đơn giản. Nhờ vậy kiểm thử chú ý đến ý nghĩa `attachment` và `filename`, không khóa vào cách đặt dấu nháy. Tham khảo [API phân tích header của Werkzeug](https://werkzeug.palletsprojects.com/en/stable/http/#werkzeug.http.parse_options_header).

### Các kiểm thử này bảo vệ điều gì?

- `test_default_and_explicit_all` bảo vệ mặc định và encoding có ký tự ngoài ASCII.
- `test_empty_keeps_header` phân biệt “không có mặt hàng” với “không có nội dung tệp”.
- `test_invalid_and_blank_are_errors` bảo vệ đầu vào không hợp lệ và việc không gắn tên tệp cho lỗi JSON.
- `test_repeated_downloads_have_complete_body` có thể phát hiện cách tối ưu hóa sai bằng cách tái sử dụng một stream đã đọc hết.
- `assert_csv` tập trung các quan sát thuộc C7, không quan sát tên hàm nội bộ.

Những kiểm thử này **chưa** chứng minh tải đồng thời an toàn, dùng ít bộ nhớ với tệp lớn, hoặc hành vi trên máy chủ WSGI thực. Chúng là lớp bảo vệ cho hợp đồng đã chọn, không phải giấy chứng nhận cho mọi trường hợp.

## 6. Sản phẩm mẫu: bản vá nhỏ, không đổi tính năng

Vì nền Flask 2.0.3 đã nhận tên mới, có thể thiết kế một thay đổi mã riêng trước bước nâng dòng framework. Phần thay đổi cốt lõi chỉ là:

```diff
         return send_file(
             BytesIO(datasets[selection]),
             mimetype="text/csv",
             as_attachment=True,
-            attachment_filename="catalog.csv",  # API cũ
+            download_name="catalog.csv",
         )
```

Tham số `download_name` chỉ định tên tải xuống; nó không thay vai trò `as_attachment`. Khi dùng stream, dữ liệu phải ở dạng nhị phân và vị trí đọc phải đúng. Đây là các điều kiện cần đối chiếu, không phải lý do để sửa chúng khi chúng đã đúng. Xem [API `send_file` của Flask 3.1.x](https://flask.palletsprojects.com/en/stable/api/#flask.send_file).

Những điều **không** đi kèm bản vá này:

- Không đổi URL thành `/api/v2/exports`.
- Không đổi tên tải thành `catalog-new.csv`.
- Không chuyển CSV sang JSON hoặc thêm cột mới.
- Không bỏ `as_attachment=True` để làm lời gọi ngắn hơn.
- Không thay quy tắc query rỗng hoặc mã lỗi 400.
- Không thêm cơ sở dữ liệu, tác vụ nền, server mới hay cơ chế cache mới.
- Không định dạng lại cả dự án khiến một dòng thay đổi bị chìm trong hàng nghìn dòng khác.

Một bản vá nhỏ không nhất thiết luôn là một dòng. Đơn vị hợp lý là **một ý định có thể giải thích, kiểm chứng và hoàn tác độc lập**. Nếu việc đổi API thật sự đòi hỏi đổi cách quản lý tài nguyên, các dòng đó thuộc cùng ý định và cần kiểm thử tương ứng. Tuy nhiên, “tiện thể dọn dẹp” không phải bằng chứng cho sự cần thiết.

### Ví dụ hoàn chỉnh sau chuyển đổi

Đầu vào của tình huống vẫn là bộ dữ liệu tổng hợp `all` và `empty` ở mục 3; đầu ra là nội dung hoàn chỉnh của `catalog_app.py` sau khi áp dụng đúng bản vá trên. Đây là sản phẩm để đọc đối chiếu với mã nền và bộ kiểm thử mục 5, không phải yêu cầu tạo tệp, cài thư viện hay chạy ứng dụng.

```python
from io import BytesIO

from flask import Flask, jsonify, request, send_file


def create_app():
    app = Flask(__name__)
    datasets = {
        "all": "sku,label\nA1,Trà\n".encode("utf-8"),
        "empty": b"sku,label\n",
    }

    @app.get("/exports/catalog.csv")
    def export_catalog():
        selection = request.args.get("set", "all")
        if selection not in datasets:
            return jsonify(error="unknown_set"), 400

        return send_file(
            BytesIO(datasets[selection]),
            mimetype="text/csv",
            as_attachment=True,
            download_name="catalog.csv",
        )

    return app
```

Luồng đầu-cuối theo hợp đồng: yêu cầu GET không có query chọn `all`, tạo stream chứa UTF-8 của `sku,label\nA1,Trà\n`, rồi trả CSV 200 với disposition `attachment` và tên `catalog.csv`. Hai yêu cầu nối tiếp đều tạo stream mới. Với biên `set=empty`, tệp vẫn có dòng tiêu đề; với ngoại lệ `set=` hoặc `set=missing`, nhánh kiểm tra chọn JSON 400 trước khi tạo response tải tệp. Đây là các kết quả mong đợi từ đặc tả, chưa phải kết quả đã quan sát.

Bốn quyết định thiết kế cần giữ khi review:

1. **Chỉ đổi keyword của Flask:** `download_name` giải quyết đúng API thư viện bị loại bỏ, không kéo theo đổi URL hay dữ liệu nghiệp vụ.
2. **Giữ cờ tải đính kèm riêng:** tên tệp và disposition là hai điều kiện khác nhau của C7; tên đúng không bù cho việc mất `as_attachment=True`.
3. **Tạo stream trong route:** trạng thái đọc thuộc từng yêu cầu, tránh chia sẻ con trỏ giữa các lần tải của C6.
4. **Kiểm tra tập khóa trước khi gửi tệp:** chỉ hai khóa cố định được chấp nhận; phân biệt thiếu query với query rỗng để giữ C1 và C5, không biến đầu vào thành đường dẫn tệp tùy ý.

## 7. Thiết kế chuỗi thay đổi để tách nguyên nhân

Đối với dự án thật, một chuỗi thay đổi dễ xem xét có thể được thiết kế như sau. Bảng mô tả công việc và bằng chứng cần có; không phải báo cáo các bước đã được chạy ở đây.

Sơ đồ biểu diễn các cổng xem xét của chuỗi đó. Nhánh kiểm chứng là điều phải thực hiện trong dự án thật, không phải một bước đã chạy trong bài minh họa tĩnh này.

```mermaid
flowchart TD
    A["Xác định chỗ gọi thuộc mã sở hữu"] --> B["Đối chiếu chữ ký và phiên bản nền, đích"]
    B --> C["Chốt hợp đồng công khai C1–C7"]
    C --> D["Thiết kế kiểm thử response độc lập"]
    D --> E["Đổi keyword, giữ nghiệp vụ và tài nguyên"]
    E --> F["Kiểm chứng hợp đồng trên bộ phiên bản đã khóa"]
    F --> G{"Đủ bằng chứng cho phạm vi chấp nhận?"}
    G -->|Chưa| H["Phân loại sai khác hoặc ghi blocker"]
    H --> C
    G -->|Có| I["Chấp nhận thay đổi với đơn vị hoàn tác tương thích"]
```

| Thay đổi | Nội dung | Điều không được trộn vào | Bằng chứng mong đợi trước khi chấp nhận |
| --- | --- | --- | --- |
| A: khóa hành vi | Thêm kiểm thử C1–C7, không sửa xử lý xuất tệp | Đổi tên tham số, đổi dữ liệu | Các ca phản ánh đúng hợp đồng đã duyệt trên nền có thể tái lập |
| B: chuyển chỗ gọi | Chỉ đổi sang `download_name` | Nâng framework, sửa định dạng CSV | Cùng bộ kiểm thử tiếp tục mô tả cùng đầu ra |
| C: nâng bộ phụ thuộc | Chọn và khóa bộ phiên bản đích tương thích | Đổi nghiệp vụ xuất tệp | Kiểm chứng trên đích, xử lý rõ sai khác do thư viện |
| D: dọn phần chuyển tiếp | Xóa shim không còn cần, cập nhật mô tả kỹ thuật | Xóa kiểm thử hợp đồng còn hiệu lực | Không còn người gọi cần shim; hợp đồng vẫn được bảo vệ |

Ưu điểm của thứ tự này là nếu C gặp lỗi, ta không phải đoán cả việc thay tham số lẫn thay thư viện cùng lúc. Nó không buộc nhóm phải phát hành bốn lần. Các thay đổi có thể thuộc một nhánh làm việc nhưng vẫn giữ đơn vị review và bằng chứng riêng.

Có dự án không có phiên bản giao nhau hỗ trợ cả API cũ và mới. Khi ấy không ép khuôn “sửa trước, nâng sau”. Có thể cần một adapter hẹp hoặc một thay đổi mã và phụ thuộc đi cùng nhau. Khi đó phải công khai lý do không tách được, tăng lớp kiểm chứng ở ranh giới và chuẩn bị hoàn tác cả đơn vị tương thích, thay vì chỉ hoàn tác một nửa.

### Ma trận suy luận trước và sau

| Mã ứng dụng | Nền Flask 2.0.3 lưu trữ | API đích Flask 3.1.x | Diễn giải |
| --- | --- | --- | --- |
| Mã còn tên cũ | Dự kiến nhánh tải vẫn hoạt động, có cảnh báo deprecated | Dự kiến lỗi khi truyền tên không còn trong chữ ký | Không thể dùng nhánh lỗi JSON để đại diện cho nhánh tải |
| Mã đã đổi tên mới | Dự kiến chỗ gọi được chấp nhận | Dự kiến chỗ gọi được chấp nhận | Chấp nhận tham số chưa chứng minh mọi hành vi HTTP |
| Mã mới nhưng bỏ `as_attachment` | Có thể vẫn trả bytes | Có thể vẫn trả bytes | Chỗ gọi hợp lệ nhưng vi phạm C7 |

Không ghi các ô dự đoán này thành PASS. Nếu áp dụng vào một hệ thống thật, chỉ đánh dấu sau khi có quan sát tương ứng, kèm bộ phiên bản và phạm vi kiểm chứng. Không chạy nền cũ không tin cậy trên hệ thống sản xuất chỉ để lấy bằng chứng cho ví dụ học tập.

## 8. Đừng làm bộ kiểm thử “xanh” bằng cách bỏ thứ nó đang bảo vệ

### Mock ở sai ranh giới

Một kiểm thử chỉ xác nhận `send_file` được gọi với `download_name="catalog.csv"` biết rất nhiều về cách triển khai nhưng có thể không biết body đã bị đổi từ CSV sang chuỗi rỗng. Nó hữu ích như kiểm tra nối dây trong một số thiết kế, nhưng không thay được kiểm thử response mà khách hàng nhận.

Ngược lại, mock thư viện quá rộng còn có thể che mất chính lỗi chữ ký: mock chấp nhận mọi keyword trong khi hàm thật không chấp nhận. Chọn ranh giới giả lập dựa trên lý do cụ thể, không dựa vào việc làm kiểm thử dễ vượt qua.

### Cập nhật mong đợi theo mã mới một cách máy móc

Nếu sau bản vá, CSV mất dòng tiêu đề, đổi `expected` thành tệp rỗng không phải sửa kiểm thử. Đó là thay hợp đồng để hợp thức hóa hồi quy. Trước tiên phải trả lời: thay đổi đầu ra có được người sở hữu tính năng yêu cầu không? Nếu không, sửa mã; nếu có, tách thành thay đổi tính năng có mô tả và kiểm thử mới.

### Dập mọi cảnh báo

Không dùng bộ lọc bỏ toàn bộ `DeprecationWarning` để tuyên bố chuyển đổi hoàn tất. Khi có cảnh báo, phân biệt nó đến từ mã mình, wrapper mình viết hay phụ thuộc. Nếu cần miễn trừ tạm thời trong dự án thật, phải giới hạn nguồn, lý do và điều kiện gỡ bỏ. Việc không thấy cảnh báo không tự chứng minh nhánh cần kiểm tra đã được đi qua.

### Khóa vào chi tiết không cần giữ

Chụp nguyên mọi header, mọi khoảng trắng JSON và toàn bộ traceback có thể làm bộ kiểm thử thất bại vì thay đổi không ảnh hưởng khách hàng. Hãy khóa những chi tiết thực sự thuộc hợp đồng. Với fixture này, bytes CSV là quan trọng; thứ tự trình bày đối tượng JSON lỗi thì không. Với một giao thức khác có chữ ký trên bytes, quyết định đó có thể khác và phải được ghi rõ.

## 9. Khi có nhiều chỗ gọi hoặc wrapper cũ

Giả sử dự án có 25 nơi gửi tệp. Không nhất thiết cần 25 pull request, cũng không nên đổi toàn bộ bằng thao tác thay chuỗi không đọc lại. Nhóm các chỗ gọi theo kiểu sử dụng:

1. Stream bytes trong bộ nhớ như fixture.
2. Đường dẫn tệp do ứng dụng kiểm soát.
3. Wrapper có tên tham số riêng được module khác sử dụng.
4. Chức năng có cache, tải từng phần hoặc quyền truy cập riêng.

Chọn một nhóm nhỏ có hợp đồng rõ để chuyển trước. Lập ánh xạ từ mỗi chỗ gọi được sửa tới ca hồi quy liên quan. Nếu các chỗ gọi thật sự đồng nhất, một thay đổi chung có thể hợp lý; nếu khác vòng đời tài nguyên hoặc chính sách lỗi, cần tách để dễ phát hiện nguyên nhân.

### Wrapper không phải lúc nào cũng phải đổi giao diện ngoài

Giả sử nhóm sở hữu hàm công khai `export_csv(payload, attachment_filename)`, được nhiều module nội bộ gọi. Tên tham số đó là giao diện của wrapper, không tự động là tham số gửi trực tiếp cho Flask.

Có thể giữ hợp đồng wrapper ở bước đầu và chỉ ánh xạ bên trong sang `download_name`. Sau đó, nếu muốn đổi luôn giao diện wrapper, làm thành bước riêng: liệt kê người gọi, đặt thời hạn chuyển tiếp và giữ kiểm thử cho cả hợp đồng được phép trong thời gian đó. Không biến một lần đổi framework thành việc phá hàng loạt người gọi không cần thiết.

Không nên xây một “framework tương thích” tổng quát chỉ cho một tên tham số. Với fixture một chỗ gọi, đổi trực tiếp là phương án đơn giản hơn. Adapter chỉ đáng có khi nó giải quyết được ranh giới phiên bản hoặc giao diện mà nhóm thực sự cần hỗ trợ.

### Không bắt `TypeError` để thử mò API

Một cách xử lý kém là gọi API mới, bắt mọi `TypeError`, rồi gọi API cũ. `TypeError` có thể xuất phát từ dữ liệu đầu vào hoặc logic bên trong, không chỉ từ keyword không hợp lệ. Gọi lại có thể che lỗi hoặc lặp tác dụng phụ trong những chức năng khác.

Ưu tiên chốt bộ phiên bản hỗ trợ và dùng đúng API của bộ đó. Nếu có yêu cầu hỗ trợ nhiều phiên bản thực sự, quyết định nhánh ở một điểm rõ ràng dựa trên chính sách tương thích đã tài liệu hóa; không dùng lỗi bất kỳ làm công cụ dò phiên bản trong từng yêu cầu.

## Lỗi thường gặp và cách sửa

Các tình huống dưới đây là giả định để phân tích, không phải lỗi đã quan sát được trong phiên làm việc này.

| Hiện tượng / cách làm sai | Nguyên nhân / hệ quả thực tế | Điều cần kiểm tra trước | Cách sửa cụ thể |
| --- | --- | --- | --- |
| Chỉ nhánh tải lỗi với keyword cũ | API đích đã bỏ keyword; nhánh JSON không gọi `send_file` nên có thể che lỗi | Lời gọi thực và chữ ký của bản Flask đang xét | Trong lời gọi Flask sở hữu được, đổi `attachment_filename` thành `download_name`; giữ kiểm thử response tải CSV |
| 200 nhưng không còn attachment | Bỏ cờ tải xuống làm đổi cách response được trình bày dù bytes còn đúng | Bản vá có bỏ cờ `as_attachment` không | Giữ `as_attachment=True` bên cạnh `download_name`, khôi phục C7, không nới lỏng kỳ vọng |
| Tên tải đúng nhưng bytes sai | Chỉ kiểm tra tên tệp bỏ sót lỗi encoding, BOM, tiêu đề hoặc xuống dòng | Encoding, xuống dòng, vị trí đọc và nguồn dữ liệu | Giữ oracle độc lập, so sánh toàn bộ bytes C2/C3, không chỉ kiểm tra tên tệp |
| Lần tải thứ hai rỗng | Dùng chung stream đã bị tiêu thụ có thể làm lần sau hết dữ liệu hoặc gặp tài nguyên đã đóng | Có dùng chung stream đã bị đọc không | Tạo `BytesIO(datasets[selection])` trong từng yêu cầu như mã mẫu; giữ ca C6 |
| `set=` chuyển thành dữ liệu mặc định | Phép `or` gộp chuỗi rỗng vào trường hợp thiếu query, làm sai C5 | Có thay quy tắc lấy query bằng phép `or` không | Giữ `request.args.get("set", "all")` thay vì `request.args.get("set") or "all"` |
| Kiểm thử mock qua nhưng response thật lỗi | Mock nhận keyword bất kỳ hoặc trả kết quả đặt sẵn, che lỗi chữ ký và body | Mock có cho qua keyword bất kỳ không | Thêm lớp kiểm thử qua test client và các quan sát C1–C7; không lấy số lần gọi mock làm bằng chứng tương đương |
| Bộ cài đích không giải quyết được phụ thuộc | Runtime hoặc extension không tương thích; đổi một tham số không sửa được xung đột bộ phiên bản | Runtime và yêu cầu của các extension | Xác định bộ phiên bản tương thích và cập nhật khóa phụ thuộc ở thay đổi riêng; không sửa dữ liệu CSV để xử lý lỗi môi trường |

Một sửa đổi rất nhỏ cũng có thể phá hành vi. Ví dụ thay `request.args.get("set", "all")` bằng `request.args.get("set") or "all"` sẽ làm giá trị rỗng rơi vào mặc định. Mã nhìn gọn hơn nhưng C5 thay đổi. Vì thế, số dòng ít không thay cho kiểm thử và xem xét ý nghĩa.

## 10. Điều kiện chấp nhận và khả năng hoàn tác

Một bản ghi review ngắn cho thay đổi B nên trả lời được:

```text
Ý định: thay tham số send_file đã lỗi thời trong chức năng xuất CSV.
Phạm vi: một lời gọi thuộc mã ứng dụng; không đổi phụ thuộc ở bước này.
Giữ nguyên: URL, quy tắc chọn dữ liệu, bytes CSV, mã lỗi, tên tải, attachment.
Bằng chứng API: chữ ký Flask 2.0.3 và tag 3.1.2; changelog loại bỏ 2.2.0.
Bằng chứng hành vi: C1–C7 là các ca cần kiểm chứng, chưa chạy trong bài đọc.
Ngoài phạm vi: máy chủ WSGI thực, HEAD, Range, cache và tải đồng thời.
```

Trong công việc thật, điều kiện chấp nhận không chỉ là “không còn chuỗi cũ”. Cần xác nhận các chỗ gọi thuộc phạm vi đã dùng API đích, người gọi hợp lệ vẫn nhận hành vi đã cam kết, không có kiểm thử bị xóa hoặc nới lỏng không lý do, và các điểm chưa kiểm chứng được ghi rõ.

Hoàn tác cũng phải đúng đơn vị tương thích. Trên nền cũ có thể hoàn tác riêng bản vá đổi tham số. Nhưng sau khi đã nâng sang phiên bản loại bỏ tham số cũ, đưa riêng mã cũ trở lại sẽ tái tạo lỗi. Khi đó phương án hoàn tác phải gồm mã và bộ phụ thuộc tương thích đã được chuẩn bị, theo quy trình phát hành của dự án. Không hạ gói tùy tiện hoặc khôi phục dữ liệu khi thay đổi không động tới dữ liệu.

Kiểm thử hợp đồng còn giá trị sau khi bỏ API cũ. Không xóa chúng chỉ vì công việc chuyển đổi đã kết thúc. Có thể xóa shim và kiểm thử dành riêng cho shim khi hết hỗ trợ nền cũ, nhưng C1–C7 vẫn mô tả tính năng người dùng đang cần.

## Bài thực hành

Không cần tạo tệp hoặc thực thi đoạn mã. Dùng fixture và hợp đồng trong bài để trả lời.

### Bài 1 — Đọc đầu vào, xác định đầu ra công khai

Cho năm GET độc lập tới `/exports/catalog.csv`: không có query, `set=all`, `set=empty`, `set=missing` và `set=`. Không có header điều kiện hoặc Range; dữ liệu là đúng hai bộ trong mục 3. Hãy lập bảng năm dòng, mỗi dòng ghi mã C tương ứng, status, body mong đợi ở dạng bytes CSV hoặc đối tượng JSON và việc có/không có header `Content-Disposition`. Với hai ca cùng body, giải thích vì sao vẫn cần giữ cả hai đầu vào.

### Bài 2 — Phân biệt sai khác có ý nghĩa với sai khác hình thức

Xét bốn response giả định độc lập sau, mỗi response chỉ có sai khác được nêu so với hợp đồng C1–C7:

1. `set=all` trả CSV 200, tên tệp và attachment đúng, nhưng body là UTF-8 có BOM đứng trước `sku,label\nA1,Trà\n`.
2. `set=empty` trả CSV 200 với body `b"sku,label\n"`; header có giá trị `attachment; filename=catalog.csv` thay vì `attachment; filename="catalog.csv"`.
3. `set=missing` trả JSON 400, không có header tải tệp; body văn bản là `{ "error" : "unknown_set" }` thay vì chuỗi JSON không có các khoảng trắng đó.
4. `set=empty` trả CSV 200 với đúng header tải tệp nhưng body `b""`.

Đầu ra cần nộp: bảng bốn kết luận đạt/không đạt theo hợp đồng, phép so sánh phù hợp cho từng ca và một câu giải thích. Không coi cả bốn ca là cùng một response, không lấy ảnh chụp nguyên header làm chuẩn.

### Bài 3 — Thiết kế ranh giới wrapper và phạm vi hoàn tác

Một dự án giả định có wrapper công khai do nhóm sở hữu với chữ ký `export_csv(payload, attachment_filename)`. Có 12 module còn truyền keyword `attachment_filename` cho wrapper. `payload` được quy định là bytes, tên tệp là ASCII do ứng dụng cấp; wrapper hiện trả trực tiếp lời gọi sau:

```python
return send_file(
    BytesIO(payload),
    mimetype="text/csv",
    as_attachment=True,
    attachment_filename=attachment_filename,
)
```

Nền giả định Flask 2.0.3 hỗ trợ tên mới; đích là API Flask 3.1.x. Hãy viết một wrapper hoàn chỉnh để đọc, có import cần thiết, giữ nguyên chữ ký công khai và chỉ chuyển lời gọi bên trong. Nêu ba tiêu chí chấp nhận qua ranh giới wrapper và phân biệt đơn vị hoàn tác trước/sau khi nâng phụ thuộc. Không đổi cả 12 người gọi chỉ để khớp tên tham số của Flask.

### Bài 4 — Review một bản vá tổng hợp

Một người đề xuất gộp các sửa đổi sau vào lần nâng Flask:

1. Đổi `attachment_filename` thành `download_name`.
2. Bỏ `as_attachment=True` vì cho rằng tên mới đã đủ.
3. Đổi cách lấy query thành `request.args.get("set") or "all"`.
4. Chuyển `BytesIO(...)` ra ngoài hàm route để tái sử dụng giữa các lần tải.
5. Thay kiểm tra bytes bằng kiểm tra `status_code == 200`.

Hãy:

- Chọn những thay đổi được giữ trong bản vá API tối thiểu.
- Nêu ít nhất một ca C1–C7 có thể phát hiện từng hồi quy còn lại.
- Giải thích vì sao nâng thư viện đích cùng lúc với thay đổi 1 làm việc tìm nguyên nhân khó hơn khi nền đã hỗ trợ tên mới.
- Viết một câu báo cáo trung thực về trạng thái kiểm chứng của bài này.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự phân tích</summary>

**Bài 1.** Bảng dự kiến theo đúng đặc tả:

| GET / query | Ca | Status | Body mong đợi | `Content-Disposition` |
| --- | --- | --- | --- | --- |
| Không có query | C1, đối chiếu C2 | 200 | UTF-8 của `sku,label\nA1,Trà\n` | Có: attachment, tên `catalog.csv` |
| `set=all` | C2 | 200 | UTF-8 của `sku,label\nA1,Trà\n` | Có: attachment, tên `catalog.csv` |
| `set=empty` | C3 | 200 | `b"sku,label\n"` | Có: attachment, tên `catalog.csv` |
| `set=missing` | C4 | 400 | Đối tượng `{"error": "unknown_set"}` | Không có |
| `set=` | C5 | 400 | Đối tượng `{"error": "unknown_set"}` | Không có |

Thiếu query và chọn `all` cần hai ca để khóa riêng mặc định với lựa chọn tường minh. Hai ca lỗi có cùng kết quả nhưng giá trị rỗng đặc biệt dễ bị phép `or` biến thành mặc định; giữ chúng riêng giúp phát hiện hồi quy đó. C7 bổ sung yêu cầu MIME type cho ba dòng CSV; MIME type hai dòng lỗi là `application/json` theo bộ kiểm thử mẫu.

**Bài 2.** Không có quan sát chạy thực tế trong bảng này, chỉ có phán định trên các response giả định:

| Ca giả định | Kết luận | Phép so sánh và lý do |
| --- | --- | --- |
| 1: CSV thêm BOM | Không đạt C2 | So sánh bytes độc lập; hợp đồng không có BOM nên tiền tố thêm vào là thay đổi có ý nghĩa |
| 2: tên ASCII không đặt dấu nháy | Đạt C3/C7 trong phạm vi đã cho | Phân tích header thành disposition và tham số; cả hai cách biểu diễn cho cùng `attachment` và `filename` |
| 3: JSON khác khoảng trắng | Đạt C4 trong phạm vi đã cho | So sánh đối tượng JSON đã giải mã, vì hợp đồng không cố định cách định dạng văn bản JSON |
| 4: tệp rỗng hoàn toàn | Không đạt C3 | So sánh body với `b"sku,label\n"`; không có bản ghi không có nghĩa được bỏ dòng tiêu đề |

**Bài 3.** Wrapper minh họa hoàn chỉnh, chỉ để đọc:

```python
from io import BytesIO

from flask import send_file


def export_csv(payload, attachment_filename):
    return send_file(
        BytesIO(payload),
        mimetype="text/csv",
        as_attachment=True,
        download_name=attachment_filename,
    )
```

Ba tiêu chí chấp nhận là: (1) người gọi dùng keyword `attachment_filename` vẫn được wrapper tiếp nhận; (2) response giữ payload bytes, MIME type, attachment và tên ASCII được truyền vào; (3) hai lần gọi hợp lệ nối tiếp cho cùng payload đều có body đầy đủ vì mỗi lần có stream riêng. Trong ứng dụng thật, các quan sát response phải được xác minh qua ngữ cảnh Flask phù hợp, không chỉ mock hàm đích. Tên keyword của wrapper thuộc hợp đồng riêng nên không buộc đổi theo Flask. Trước khi nâng phụ thuộc, có thể hoàn tác riêng ánh xạ nội bộ trên nền cũ; sau khi nâng sang đích đã bỏ tên cũ, phải hoàn tác cả mã và bộ phụ thuộc tương thích, không khôi phục riêng keyword cũ.

**Bài 4.** Phân loại các đề xuất:

- Giữ thay đổi 1 trong bản vá tối thiểu. Các thay đổi còn lại không cần thiết để dùng tên tham số mới.
- Thay đổi 2 có thể vi phạm C7: disposition không còn là attachment dù body đúng.
- Thay đổi 3 vi phạm C5: query rỗng không còn trả lỗi đã định.
- Thay đổi 4 có rủi ro vi phạm C6 do trạng thái con trỏ hoặc stream đã đóng; tình huống cụ thể còn phụ thuộc cách tiêu thụ response. Không kết luận an toàn chỉ vì yêu cầu đầu tiên có dữ liệu.
- Thay đổi 5 làm mất khả năng phát hiện CSV sai encoding, thiếu tiêu đề hoặc sai nội dung. C2 và C3 cần kiểm tra body, C7 cần kiểm tra các đặc tính tải xuống.
- Khi tách thay đổi mã khỏi nâng phụ thuộc, sai khác phát sinh sau mỗi bước có vùng nguyên nhân nhỏ hơn. Đây là lợi ích về khả năng chẩn đoán, không phải lời bảo đảm không bao giờ có lỗi.
- Một câu báo cáo đúng là: “Đã đối chiếu API theo phiên bản và thiết kế các ca hồi quy C1–C7; chưa thực thi mã hoặc kiểm thử nên chưa có kết quả PASS trên môi trường đích.”

</details>

## Câu hỏi tự kiểm tra

1. `deprecated` và `removed` khác nhau ở khả năng sử dụng API như thế nào? Vì sao không thể chỉ dựa vào việc không thấy cảnh báo?
2. Vì sao một kiểm tra import thành công hoặc nhánh JSON lỗi thành công chưa chứng minh chỗ gọi tải CSV tương thích với Flask đích?
3. Chữ ký đích chấp nhận `download_name` chứng minh được điều gì và chưa chứng minh được điều gì về toàn bộ dự án?
4. Vì sao snapshot tất cả header và mọi khoảng trắng JSON có thể khiến việc hiện đại hóa khó hơn mà không tăng bảo vệ hợp đồng?
5. Nếu không có phiên bản giao nhau nhận cả API cũ và mới, có buộc phải giữ thứ tự “sửa mã trước, nâng thư viện sau” không?
6. Sau khi xóa shim hỗ trợ nền cũ, tại sao không nên xóa luôn các kiểm thử hợp đồng C1–C7?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. **Deprecated** là khuyến cáo chuyển đi, API có thể còn hoạt động ở phiên bản đang xét; **removed** là API đã không còn được cung cấp. Không thấy cảnh báo có thể do nhánh chưa đi qua hoặc bộ lọc cảnh báo, nên phải đối chiếu chữ ký và changelog theo phiên bản.
2. Import chưa gọi route; nhánh lỗi JSON trả về trước `send_file`. Cả hai có thể bỏ qua keyword cũ nên chỉ chứng minh đường đi tương ứng, không đại diện cho đường tải thành công.
3. Nó chứng minh keyword có trong giao diện ở phiên bản được đối chiếu, đủ làm căn cứ đổi chỗ gọi. Nó chưa chứng minh runtime, extension, phụ thuộc bắc cầu, body HTTP hay môi trường máy chủ đều tương thích; những mặt đó cần bằng chứng riêng.
4. Snapshot quá rộng khóa cả cách trình bày không được cam kết, làm thay đổi vô hại gây thất bại và tạo động cơ nới lỏng hàng loạt kỳ vọng. Chọn quan sát theo hợp đồng: bytes CSV chính xác nhưng header theo ý nghĩa và JSON theo đối tượng trong fixture này.
5. Không. Có thể cần adapter hẹp hoặc thay mã kèm bộ phụ thuộc trong một đơn vị tương thích. Phải nêu lý do không tách được, giữ kiểm chứng ở ranh giới và chuẩn bị hoàn tác cả đơn vị để không tạo trạng thái mã và thư viện lệch nhau.
6. Shim là cơ chế chuyển tiếp có thể hết hạn; C1–C7 vẫn mô tả tính năng đang phục vụ người dùng. Xóa lớp bảo vệ đó làm các thay đổi tiếp theo dễ phá hợp đồng dù việc loại bỏ API cũ đã hoàn tất.

</details>

## Checklist trước khi xuất bản

Checklist này là cổng nghiệm thu cho thay đổi trong dự án thật. Bài minh họa tĩnh không đánh dấu thay các mục đòi hỏi thực thi; nếu mới đọc mã, phải ghi rõ chúng còn chờ xác minh.

- [ ] Xác định mọi chỗ gọi được sửa thuộc mã nhóm sở hữu, phân biệt lời gọi Flask với tên tham số wrapper hoặc chuỗi trong tài liệu.
- [ ] Ghi bộ phiên bản Python, Flask, Werkzeug và extension liên quan; liên kết chữ ký nền/đích cùng changelog làm bằng chứng API.
- [ ] Ánh xạ từng quan sát C1–C7 tới kiểm thử hồi quy có giá trị mong đợi độc lập với hằng số nội bộ ứng dụng.
- [ ] Giữ phép so sánh toàn bộ bytes UTF-8 cho `all` và `empty`, gồm tiêu đề, xuống dòng cuối và điều kiện không thêm BOM.
- [ ] Giữ riêng ca thiếu query, query rỗng và khóa không hợp lệ; lỗi vẫn trả JSON 400 và không mang header tải tệp.
- [ ] Kiểm tra attachment và tên `catalog.csv` theo ý nghĩa header, không chỉ dựa vào status 200 hoặc dấu nháy trong chuỗi header.
- [ ] Giữ stream mới cho từng yêu cầu và ca tải lặp lại; không tuyên bố điều đó đủ chứng minh an toàn tải đồng thời.
- [ ] Review diff để chỉ có ý định đổi API; mọi đổi URL, cột CSV, cache hoặc nâng phụ thuộc phải có phạm vi và bằng chứng riêng.
- [ ] Không xóa/nới lỏng kiểm thử hợp đồng để che sai khác; ghi rõ ca đã quan sát, ca chỉ dự đoán và bộ phiên bản tương ứng.
- [ ] Chuẩn bị đơn vị hoàn tác gồm mã và bộ phụ thuộc tương thích khi cần; ghi rõ HEAD, Range, middleware và môi trường WSGI còn ngoài phạm vi nếu chưa kiểm chứng.

## 11. Tóm tắt

Chuyển mã cũ sang API được hỗ trợ là công việc bảo trì có kiểm soát: xác định đúng mã sở hữu, đọc bằng chứng phiên bản, giữ hợp đồng ứng dụng và chia thay đổi theo một ý định rõ ràng. Trong ví dụ, đổi tên một tham số là đủ cho phần tích hợp đang xét; đổi query, định dạng CSV hoặc vòng đời stream là những thay đổi khác.

Kiểm thử hồi quy tốt không giữ mọi chi tiết của chương trình cũ. Nó giữ những gì người sử dụng được hứa, qua ranh giới mà họ sử dụng. Và một bản chuyển đổi đáng tin cậy luôn phân biệt rõ điều suy luận từ tài liệu với điều đã được quan sát trong môi trường thật.

## Tài liệu tham khảo

- [Flask — Changelog 2.2.0](https://flask.palletsprojects.com/en/stable/changes/#version-2-2-0): tra mốc loại bỏ các tên tham số cũ; dùng để phân biệt lịch sử deprecated với removed.
- [Flask — API `send_file`](https://flask.palletsprojects.com/en/stable/api/#flask.send_file): tra vai trò của `download_name`, `as_attachment` và điều kiện gửi đối tượng tệp. Tài liệu stable có thể chuyển phiên bản; khi review bản vá cần đối chiếu thêm tag đích đã ghi trong bài.
- [Flask — Testing Flask Applications](https://flask.palletsprojects.com/en/stable/testing/#sending-requests-with-the-test-client): tra test client, cách gửi query và quan sát response ở ranh giới ứng dụng mà không chạy máy chủ thật.
- [Werkzeug — `parse_options_header`](https://werkzeug.palletsprojects.com/en/stable/http/#werkzeug.http.parse_options_header): tra cách tách giá trị header và các tham số để kiểm tra ý nghĩa disposition/tên tệp.
- [Python 3.13 — `io.BytesIO`](https://docs.python.org/3.13/library/io.html#io.BytesIO): tra stream bytes trong bộ nhớ và trạng thái con trỏ, liên quan đến cách tạo tài nguyên riêng cho từng yêu cầu.
