# Test path, URL, header và multipart

Kiểm thử input cần xác nhận dữ liệu vẫn bị kiểm soát khi đi qua toàn bộ đường xử lý: client tạo request, proxy hoặc web server phân tích request, framework giải mã giá trị, ứng dụng canonicalize và validate, rồi mới dùng dữ liệu cho định tuyến, truy cập tệp hoặc gọi dịch vụ khác. Một unit test gọi trực tiếp hàm validation chỉ kiểm tra được một đoạn của đường đi đó.

Path, URL, header và multipart có quy tắc phân tích riêng. Chúng có thể bị chuẩn hóa hoặc giải mã ở nhiều tầng, vì vậy cùng một dữ liệu có thể có cách biểu diễn khác nhau trước và sau khi request tới ứng dụng. Bộ test tốt phải kiểm tra cả giá trị đầu vào, biểu diễn đã chuẩn hóa và tác động cuối cùng; đồng thời xác định tầng nào chịu trách nhiệm từ chối dữ liệu sai.

## 1. Xây dựng test theo đường đi của dữ liệu

Với mỗi trường input, ghi lại các bước sau:

1. Client gửi giá trị ở dạng nào: path segment, query parameter, header, body hay multipart part?
2. Proxy, gateway, web server và framework có giải mã, gộp, cắt bỏ hoặc chuẩn hóa giá trị không?
3. Ứng dụng canonicalize dữ liệu ra sao và validation được thực hiện trước hay sau bước đó?
4. Giá trị được dùng ở đâu: tạo đường dẫn tệp, điều hướng, truy vấn, định tuyến, lưu trữ hay gọi dịch vụ ngoài?
5. Kết quả an toàn được quan sát bằng gì: status code, response, DOM, tệp được tạo, request đi ra hoặc log?

Tạo test ở đúng ranh giới cần xác minh. Unit test phù hợp với hàm canonicalization hoặc validation thuần. Integration test cần đi qua router, middleware và framework. Test tại ingress hoặc staging cần thiết khi reverse proxy và web server có thể thay đổi request trước khi ứng dụng nhận được.

Một test không nên chỉ khẳng định request bị từ chối. Hãy kiểm tra thêm rằng không có tệp ngoài thư mục cho phép được đọc, không có URL ngoài allowlist được gọi, không có header giả mạo được tin cậy và không có nội dung multipart một phần bị lưu lại sau khi upload thất bại.

## 2. Test path và đường dẫn tệp

Path có thể xuất hiện trong URL route, tham số query, trường JSON hoặc tên tệp upload. Cần phân biệt path dùng để định tuyến với đường dẫn filesystem. Khi ứng dụng chuyển một giá trị do người dùng cung cấp thành đường dẫn tệp, phải xác định thư mục gốc cho phép, chuẩn hóa đường dẫn và kiểm tra kết quả cuối cùng vẫn nằm trong vùng đó.

Các nhóm giá trị nên có trong test matrix:

| Nhóm | Ví dụ dữ liệu kiểm thử | Điều cần xác nhận |
|---|---|---|
| Dot segment | `../private.txt`, `./report.txt` | Không thể thoát khỏi thư mục gốc hoặc truy cập vùng không được phép. |
| Separator | `/`, `\\`, separator trộn lẫn | Cách xử lý nhất quán trên hệ điều hành và tầng proxy được hỗ trợ. |
| Percent encoding | `%2e%2e%2f`, `%2f`, `%5c` | Không có đường vòng do giải mã ở nhiều tầng hoặc xử lý khác nhau giữa proxy và app. |
| Double encoding | `%252e%252e%252f` | Giá trị không bị giải mã lần nữa ở tầng sau theo cách vượt qua kiểm tra. |
| Absolute path | `/etc/example`, `C:\\data\\secret`, UNC path | Đường dẫn tuyệt đối không được dùng để ghi đè thư mục gốc cho phép. |
| Unicode | Ký tự tương đương, dấu kết hợp, ký tự điều khiển | Quy tắc chuẩn hóa được xác định rõ và không tạo hai tên khác nhau trỏ tới cùng tài nguyên. |
| Ký tự đặc biệt | NUL, dấu hai chấm, dấu chấm cuối, khoảng trắng cuối | Giá trị không gây khác biệt bất ngờ giữa parser, filesystem hoặc hệ điều hành. |

Nếu path nằm trong URL, kiểm tra cả request đã encode và cách route nhận giá trị. Một số proxy từ chối hoặc chuẩn hóa encoded slash trước khi request tới ứng dụng. Test bằng HTTP client trong tiến trình có thể không tái hiện hành vi đó; cần một test tích hợp qua ingress hoặc web server thực tế cho các trường hợp phụ thuộc tầng mạng.

Ví dụ về kiểm tra containment khi ứng dụng cần ánh xạ một tên tương đối vào thư mục gốc:

```python
from pathlib import Path


def resolve_under_root(root: Path, supplied_name: str) -> Path:
    root_real = root.resolve()
    candidate = (root_real / supplied_name).resolve()

    if candidate == root_real or root_real not in candidate.parents:
        raise ValueError("path is outside the permitted directory")

    return candidate
```

Đây là ví dụ kiểm tra containment cho một thư mục đã được cấu hình tin cậy. Ứng dụng vẫn phải áp dụng chính sách riêng cho việc truy cập chính thư mục gốc, tạo tệp mới, quyền filesystem và race condition giữa lúc kiểm tra với lúc mở tệp. Không dùng phép so sánh chuỗi kiểu `candidate.startswith(root)` vì tên thư mục có chung tiền tố không chứng minh quan hệ cha-con. Với thư mục có thể bị người khác thay đổi, cần cân nhắc mở tệp qua API an toàn chống symlink và giữ quyền truy cập phù hợp.

Test có thể dùng `tmp_path` để tạo thư mục gốc và một tệp nằm ngoài thư mục đó:

```python
import os
import pytest


def test_path_stays_inside_root(tmp_path):
    root = tmp_path / "uploads"
    root.mkdir()
    (tmp_path / "private.txt").write_text("private", encoding="utf-8")

    with pytest.raises(ValueError):
        resolve_under_root(root, "../private.txt")


@pytest.mark.parametrize(
    "supplied_name",
    ["../private.txt", "/private.txt"],
)
def test_rejects_paths_outside_root(tmp_path, supplied_name):
    root = tmp_path / "uploads"
    root.mkdir()

    with pytest.raises(ValueError):
        resolve_under_root(root, supplied_name)


@pytest.mark.skipif(os.name != "nt", reason="Windows path semantics")
@pytest.mark.parametrize("supplied_name", [r"..\private.txt", r"C:\private.txt"])
def test_rejects_windows_paths_outside_root(tmp_path, supplied_name):
    root = tmp_path / "uploads"
    root.mkdir()

    with pytest.raises(ValueError):
        resolve_under_root(root, supplied_name)
```

Điều chỉnh các trường hợp tuyệt đối theo hệ điều hành chạy CI. Bổ sung test symlink nếu ứng dụng lưu tệp trong thư mục mà người dùng khác có thể thay đổi; trên môi trường không cho phép tạo symlink, đánh dấu test phù hợp là skipped với lý do rõ ràng. Với endpoint, kiểm tra thêm status code và xác nhận response không tiết lộ nội dung tệp nằm ngoài quyền truy cập.

## 3. Test URL và đích điều hướng

URL cần được parse bằng một parser phù hợp với giao thức, sau đó kiểm tra các thành phần đã chuẩn hóa. Không xác thực URL bằng cách chỉ kiểm tra chuỗi bắt đầu bằng `https://` hoặc chứa tên miền mong muốn. Ví dụ, userinfo, subdomain giả mạo, port khác, dấu chấm cuối tên miền, IDN hoặc URL tương đối có thể khiến đích cuối cùng khác với dự định.

Với URL dùng cho redirect, callback, webhook hoặc tải tài nguyên, xác định chính sách rõ ràng cho:

- Scheme được phép, thường chỉ là `https` cho đích ngoài.
- Hostname hoặc origin được phép; so sánh hostname đã parse, không dùng tìm kiếm chuỗi con.
- Port, userinfo, IPv4/IPv6, IDN và hostname có dấu chấm cuối.
- URL tương đối, protocol-relative URL, fragment và query parameter lặp.
- Redirect từ máy chủ đích; mỗi bước redirect cần chịu chính sách đích tương ứng.
- DNS và địa chỉ mạng nếu server sẽ chủ động truy cập URL do người dùng cung cấp.

Test matrix nên gồm URL hợp lệ, URL sai cú pháp, scheme ngoài allowlist, host gần giống tên miền thật, subdomain ngoài danh sách, port lạ, thông tin user/password, địa chỉ IP loopback hoặc private khi không được phép, IPv6, ký tự Unicode và dạng percent-encoded. Với ứng dụng gọi URL từ server, kiểm tra thêm địa chỉ IP sau phân giải DNS và sau redirect để tránh dựa hoàn toàn vào hostname ban đầu.

Ví dụ kiểm thử endpoint redirect: test không follow redirect tự động để có thể kiểm tra `Location` trước khi client điều hướng.

```python
import pytest


@pytest.mark.parametrize(
    "target",
    [
        "https://trusted.example.test.attacker.test/",
        "javascript:alert(1)",
        "//attacker.test/path",
        "https://user:pass@trusted.example.test/",
    ],
)
def test_redirect_rejects_unapproved_targets(client, target):
    response = client.post(
        "/redirect",
        json={"next": target},
        follow_redirects=False,
    )

    assert response.status_code in (400, 422)
    assert "location" not in response.headers
```

Tên route và status code ở đây là hợp đồng ví dụ của ứng dụng. Với URL được chấp nhận, assert scheme, hostname, port và origin của `Location` sau khi parse. Nếu URL được chuyển tiếp tới một dịch vụ khác, kiểm tra request outbound bằng mock server hoặc network recorder để chắc chắn ứng dụng thực sự gọi đúng đích. Không để test vô tình gửi request đến địa chỉ Internet hoặc hệ thống thật.

## 4. Test header HTTP

Header có tên không phân biệt chữ hoa chữ thường, có quy tắc về giá trị và có thể xuất hiện nhiều lần. Proxy và framework có thể gộp hoặc diễn giải header lặp khác nhau. Do đó, test cần xác định rõ header nào được phép lặp, header nào phải duy nhất và tầng nào chịu trách nhiệm từ chối giá trị không hợp lệ.

Những trường hợp nên kiểm tra:

| Header hoặc nhóm | Test case | Kỳ vọng |
|---|---|---|
| `Host` | Host không nằm trong danh sách; host có port hoặc dạng viết khác | Request bị từ chối hoặc xử lý theo virtual host đã cấu hình. |
| `X-Forwarded-Host`, `X-Forwarded-Proto`, `Forwarded` | Client tự gửi giá trị giả khi không đi qua proxy tin cậy | Ứng dụng không dùng giá trị đó để tạo redirect, absolute URL hoặc quyết định bảo mật. |
| `Authorization`, `Cookie` | Thiếu, sai định dạng, lặp hoặc quá dài | Xác thực từ chối rõ ràng; bí mật không xuất hiện trong log hoặc response lỗi. |
| `Content-Type` | MIME không hỗ trợ, charset lạ hoặc không khớp body | Parser chỉ nhận định dạng đã công bố; request sai bị từ chối. |
| `X-Request-ID` và header log | Giá trị có ký tự điều khiển hoặc quá dài | Giá trị được validate và không thể tạo dòng log giả. |
| Header lặp | Hai giá trị `Authorization`, `Host` hoặc header nghiệp vụ | Ứng dụng có quy tắc duy nhất; không để proxy và app chọn hai giá trị khác nhau. |

Kiểm thử CR/LF cần thực hiện ở tầng nhận HTTP thực tế. Nhiều HTTP client từ chối ký tự xuống dòng ngay khi dựng request, nên test bằng client đó chỉ chứng minh client chặn dữ liệu, chưa chứng minh proxy hoặc server có chính sách phù hợp. Dùng test harness cấp thấp trong môi trường local hoặc staging để gửi request kiểm thử và xác nhận parser từ chối trước khi ứng dụng xử lý. Không chạy các test framing bất thường trên hệ thống production.

Đối với header lặp, dùng client hỗ trợ danh sách cặp header để xác minh hành vi của server, đồng thời test qua proxy nếu proxy có thể gộp hoặc loại bỏ trường. Với `X-Forwarded-*`, test cả request đi qua proxy tin cậy lẫn request trực tiếp từ client. Chỉ chấp nhận thông tin forward từ peer đã được cấu hình tin cậy; không lấy giá trị do client tự gửi làm bằng chứng về scheme, host hoặc địa chỉ gốc.

## 5. Test multipart và upload tệp

Multipart/form-data là một định dạng có cấu trúc gồm boundary, header của từng part và nội dung. Mỗi part có thể chứa tên trường, filename, content type và dữ liệu nhị phân. Không nên tin `filename` hoặc `Content-Type` do client gửi; chúng là metadata không tin cậy và không xác nhận loại tệp thực tế.

Các nhóm test cần có:

- **Tên tệp:** tên rỗng, tên rất dài, slash, backslash, `..`, ký tự điều khiển, Unicode khó nhìn, phần mở rộng kép và tên dành riêng của hệ điều hành.
- **Nội dung:** tệp rỗng, nội dung không khớp MIME, phần mở rộng không khớp chữ ký tệp, dữ liệu bị cắt cụt và định dạng parser không hỗ trợ.
- **Kích thước và số lượng:** vượt giới hạn byte, quá nhiều part, trường lặp, quá nhiều trường và request gửi chậm.
- **Cấu trúc multipart:** thiếu boundary, boundary không đóng, header part sai định dạng, thiếu `Content-Disposition` hoặc thiếu trường tệp bắt buộc.
- **Trùng tên trường:** nhiều part cùng tên, cùng lúc có field văn bản và file, hoặc nhiều file có thứ tự khác nhau.
- **Vòng đời:** upload thất bại giữa chừng, validation thất bại, người dùng hủy request và cleanup tệp tạm.

Ví dụ test endpoint upload bằng HTTP client có hỗ trợ multipart:

```python
def test_upload_does_not_use_client_filename_as_storage_path(client):
    response = client.post(
        "/uploads",
        files={
            "file": (
                "../../report.txt",
                b"plain text content",
                "image/png",
            )
        },
    )

    assert response.status_code in (200, 201)
    result = response.json()
    assert result["original_filename"] == "report.txt"  # nếu sản phẩm hiển thị tên đã làm sạch
    assert result["storage_id"] != "../../report.txt"
```

Đây là ví dụ hợp đồng; ứng dụng có thể từ chối filename traversal thay vì làm sạch tên để hiển thị. Dù chọn chính sách nào, tên lưu trữ phải do server tạo hoặc ánh xạ an toàn, không dùng trực tiếp filename làm đường dẫn. Test cần xác nhận file chỉ xuất hiện trong vùng lưu trữ cho phép và metadata hiển thị không thể tạo HTML hoặc log injection.

Để kiểm tra MIME spoofing, gửi cùng nội dung với nhiều `Content-Type` và phần mở rộng khác nhau. Xác nhận server kiểm tra định dạng bằng parser hoặc signature phù hợp với loại tệp được hỗ trợ; MIME do client khai báo chỉ là một tín hiệu. Kiểm tra cả tệp có header đúng nhưng cấu trúc bên trong bị hỏng. Với ảnh, tài liệu hoặc archive, giới hạn kích thước giải nén và tài nguyên parser để tránh tệp nhỏ tạo ra lượng xử lý quá lớn.

Các thư viện test multipart thường tạo boundary hợp lệ tự động. Chúng phù hợp cho test chức năng và validation thông thường. Với boundary sai, header part lỗi hoặc body bị cắt cụt, dùng raw request fixture để kiểm tra parser của server; test phải chạy trong môi trường cô lập và xác nhận request thất bại an toàn, không để lại tệp tạm.

## 6. Bảng test case theo bề mặt input

Một ma trận tối thiểu có thể dùng để rà soát phạm vi trước khi viết test tự động:

| Bề mặt | Giá trị hợp lệ | Giá trị biên hoặc sai | Kiểm tra tác động |
|---|---|---|---|
| Path | Tên tương đối trong thư mục cho phép | Dot segment, absolute path, encoded separator, Unicode, symlink | Không đọc/ghi ngoài root; không lộ nội dung tệp khác. |
| URL | HTTPS tới origin được cấu hình | Scheme lạ, host giả mạo, userinfo, IP nội bộ, redirect | Không điều hướng hoặc gửi request tới đích ngoài chính sách. |
| Header | Giá trị theo grammar của header | CR/LF, header lặp, giá trị quá dài, forwarded header giả | Không tin dữ liệu giả; không log injection hoặc diễn giải mâu thuẫn. |
| Multipart | Part hợp lệ, tệp thuộc loại cho phép | Filename traversal, MIME spoofing, file quá lớn, boundary lỗi, part trùng | Không tạo tệp ngoài vùng; giới hạn tài nguyên và cleanup đầy đủ. |

Với từng test case, ghi rõ tầng dự kiến từ chối. Ví dụ, encoded slash có thể bị proxy từ chối trước khi app chạy; MIME không hỗ trợ có thể bị ứng dụng trả `415`; file vượt giới hạn có thể bị gateway trả `413`. Không bắt mọi tầng phải trả cùng một status code nếu kiến trúc đã xác định rõ ranh giới trách nhiệm. Quan trọng là request không tiếp tục gây tác động ngoài chính sách.

## 7. Kiểm tra log, response và side effect

Test input không hoàn chỉnh nếu chỉ kiểm tra status code. Sau request, hãy kiểm tra:

- Response không trả stack trace, đường dẫn nội bộ, nội dung tệp riêng tư hoặc giá trị header nhạy cảm.
- Log không ghi token, cookie, toàn bộ multipart body hoặc filename chưa được làm sạch; ký tự điều khiển không thể tạo dòng log giả.
- Không có file tạm, file đích hoặc object storage object bị bỏ lại sau khi request thất bại.
- Không có outbound request ngoài allowlist khi URL không hợp lệ hoặc redirect không được phép.
- Không có record nghiệp vụ được tạo một phần khi validation thất bại giữa chừng.
- Audit log có mã tham chiếu và kết quả cần thiết để điều tra, nhưng không sao chép dữ liệu nhạy cảm.

Đặt thư mục tạm và mock service riêng cho mỗi test. Dọn tài nguyên bằng fixture teardown hoặc cơ chế tương đương, kể cả khi assertion thất bại. Không dùng dữ liệu khách hàng thật trong fixture; dùng giá trị tổng hợp và tệp kiểm thử vô hại.

## 8. Chọn công cụ và tầng chạy test

Không có một HTTP client duy nhất có thể kiểm tra mọi tầng. Test client của framework thuận tiện cho logic route và validation. HTTP client qua cổng staging xác nhận reverse proxy, TLS termination và web server. Raw request harness cần thiết cho header hoặc multipart malformed mà thư viện cấp cao tự động sửa hoặc từ chối. Browser automation phù hợp với form upload và luồng UI, nhưng không thay thế kiểm thử parser ở tầng server.

Nên chia bộ test thành các nhóm:

1. **Unit:** canonicalization path, URL policy, header validation và filename policy.
2. **Integration:** request đi qua router, middleware, upload handler và storage adapter.
3. **Ingress:** request thực qua proxy/web server để kiểm tra normalization, header trust và giới hạn body.
4. **Browser:** thao tác form, upload, hiển thị lỗi và kiểm tra không rò rỉ dữ liệu trong UI.

Đặt test malformed request và test giới hạn tài nguyên vào job CI cô lập, có timeout và giới hạn CPU/disk. Không để một test upload lớn hoặc parser lỗi làm cạn tài nguyên runner. Khi test phụ thuộc hệ điều hành, browser engine hoặc cấu hình proxy, gắn nhãn và chạy trên môi trường tương ứng thay vì âm thầm bỏ qua.

## 9. Checklist trước khi hoàn tất kiểm thử input

- [ ] Đã xác định dữ liệu đi qua client, proxy, web server, framework và application parser.
- [ ] Path được test với dot segment, separator, encoding, absolute path, Unicode và symlink khi phù hợp.
- [ ] URL được test theo scheme, host/origin, port, userinfo, IP, redirect và DNS khi server truy cập URL.
- [ ] Header được test với giá trị sai, header lặp, forwarded header giả, giới hạn kích thước và ký tự điều khiển ở tầng nhận thực tế.
- [ ] Multipart được test với filename, MIME spoofing, boundary, part lặp, kích thước, số lượng và cleanup.
- [ ] Test xác nhận side effect không xảy ra khi input bị từ chối.
- [ ] Response, log và audit không làm lộ payload, credential hoặc đường dẫn nội bộ.
- [ ] Test qua ingress được dùng cho các hành vi có thể bị proxy chuẩn hóa trước khi app nhận request.
- [ ] Fixture dùng dữ liệu tổng hợp, tài nguyên được cô lập và cleanup cả khi test thất bại.

Path, URL, header và multipart đều có parser và quy tắc chuẩn hóa riêng. Kiểm thử hiệu quả phải xác minh giá trị sau khi parse, chính sách áp dụng ở đúng tầng và tác động cuối cùng của request. Khi các lớp test này được kết hợp, lỗi do khác biệt giữa client, proxy, framework và ứng dụng sẽ dễ được phát hiện trước khi dữ liệu không tin cậy đi tới tài nguyên nhạy cảm.
