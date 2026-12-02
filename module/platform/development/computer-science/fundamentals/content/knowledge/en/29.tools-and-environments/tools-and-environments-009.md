# Môi trường cục bộ, môi trường kiểm thử và sự khác biệt cấu hình

Khi học khoa học máy tính và bắt đầu xây dựng phần mềm, một tình huống rất phổ biến là chương trình chạy đúng trên máy của người viết nhưng thất bại trên máy đồng đội hoặc trong hệ thống kiểm thử tự động. Nguyên nhân có thể nằm ở phiên bản ngôn ngữ, thư viện, biến môi trường, quyền truy cập tệp, dữ liệu ban đầu hoặc một dịch vụ mà chương trình phụ thuộc. Hiểu **môi trường thực thi** và **cấu hình** giúp chúng ta giải thích, tái hiện và phòng tránh những khác biệt đó.

## 1. Môi trường thực thi gồm những gì?

**Môi trường thực thi** là tập hợp các điều kiện mà chương trình cần để hoạt động. Mã nguồn giống nhau chưa đủ bảo đảm kết quả giống nhau nếu các điều kiện này khác nhau.

| Thành phần | Ví dụ | Ảnh hưởng có thể thấy |
| --- | --- | --- |
| Hệ điều hành và phần cứng | Windows/Linux; kiến trúc x86-64/ARM | Cách xử lý đường dẫn, phân biệt chữ hoa và chữ thường, khả năng chạy tệp nhị phân |
| Runtime và công cụ | Python 3.x, JDK, Node.js; trình biên dịch | Cú pháp hỗ trợ, cách xử lý thư viện, lỗi tương thích |
| Thư viện phụ thuộc | Phiên bản gói, driver cơ sở dữ liệu | Hàm đổi hành vi, API không còn tương thích |
| Cấu hình ứng dụng | Địa chỉ dịch vụ, cổng, thời gian chờ, mức ghi log | Chương trình kết nối đến nơi nào và xử lý ra sao |
| Dữ liệu và trạng thái | Cơ sở dữ liệu, tệp tải lên, dữ liệu kiểm thử | Kết quả truy vấn hoặc luồng xử lý khác nhau |
| Dịch vụ bên ngoài | Cơ sở dữ liệu, hàng đợi, API, hệ thống xác thực | Lỗi kết nối, giới hạn tốc độ, độ trễ |
| Quyền và tài nguyên | Quyền đọc/ghi, CPU, RAM, mạng | Truy cập bị từ chối, thiếu bộ nhớ, quá thời gian |

Có thể hình dung:

```text
Kết quả chạy
    = f(mã nguồn, runtime, thư viện, cấu hình,
        dữ liệu, dịch vụ, quyền truy cập và tài nguyên)
```

Biểu thức trên mô tả quan hệ phụ thuộc, không phải công thức để tính ra kết quả. Nó nhắc chúng ta rằng khi hai lần chạy cho kết quả khác nhau, cần so sánh **đầu vào và điều kiện chạy**, thay vì chỉ so sánh mã nguồn.

## 2. Môi trường cục bộ và môi trường kiểm thử khác nhau thế nào?

**Môi trường cục bộ (local development)** là nơi lập trình viên viết, chạy, gỡ lỗi và thử nghiệm nhanh. **Môi trường kiểm thử (test)** là nơi kiểm tra một hành vi có đáp ứng kỳ vọng hay không, thường được tự động hóa. Hai môi trường có thể nằm trên cùng một máy, nhưng vẫn cần được tách biệt về cấu hình và dữ liệu.

| Môi trường | Mục tiêu chính | Dữ liệu thường dùng | Đặc điểm cần chú ý |
| --- | --- | --- | --- |
| **Cục bộ (local)** | Phát triển, quan sát và gỡ lỗi | Dữ liệu giả hoặc dữ liệu phát triển | Công cụ hỗ trợ gỡ lỗi; cho phép thay đổi nhanh |
| **Kiểm thử (test/CI)** | Đánh giá tự động, lặp lại được | Fixture, dữ liệu tạo mới, cơ sở dữ liệu riêng | Cô lập, có thể đặt lại trạng thái, kết quả ổn định |
| **Tiền sản xuất (staging)** | Kiểm tra tích hợp, triển khai gần môi trường thật | Dữ liệu giả lập có cấu trúc phù hợp | Cấu hình và cách triển khai gần sản xuất |
| **Sản xuất (production)** | Phục vụ người dùng thật | Dữ liệu thực | Bảo mật, tính sẵn sàng, giám sát, sao lưu |

Staging không phải dự án nào cũng có. Một dự án nhỏ có thể chỉ dùng local, test và production; điều quan trọng là xác định rõ mục đích của từng môi trường.

Ví dụ, một ứng dụng ghi chú có thể dùng tệp cơ sở dữ liệu `data/local.db` khi phát triển, cơ sở dữ liệu `:memory:` của SQLite cho mỗi ca kiểm thử, và một cơ sở dữ liệu được quản lý riêng khi chạy thật. Nếu bài kiểm thử vô tình dùng `data/local.db`, nó có thể làm mất dữ liệu phát triển hoặc cho kết quả phụ thuộc vào những gì còn sót lại từ lần chạy trước.

**Phân biệt quan trọng:** kiểm thử trên máy cá nhân không tự động đồng nghĩa với “môi trường local”. Khi tiến trình chạy với cấu hình kiểm thử và tài nguyên kiểm thử riêng, đó là một lần chạy trong môi trường test, dù vẫn dùng cùng chiếc máy.

## 3. Cấu hình là gì và vì sao cần tách khỏi mã nguồn?

**Cấu hình** là các giá trị điều chỉnh cách chương trình hoạt động mà không phải sửa logic cốt lõi. Ví dụ:

- `APP_ENV`: tên môi trường (`local`, `test`, `production`).
- `DB_PATH` hoặc `DATABASE_URL`: vị trí cơ sở dữ liệu cần kết nối.
- `APP_DEBUG`: bật hoặc tắt tính năng hỗ trợ gỡ lỗi.
- `REQUEST_TIMEOUT`: thời gian tối đa chờ phản hồi từ một dịch vụ.

Tránh gắn cứng địa chỉ hoặc thông tin nhạy cảm vào mã nguồn:

```python
# Dễ sai: tất cả môi trường đều bị buộc dùng cùng một nơi lưu trữ.
db_path = "./data/local.db"
```

Thay vào đó, chương trình nhận giá trị từ cấu hình, **kiểm tra tính hợp lệ** rồi mới sử dụng. Biến môi trường là một cách truyền cấu hình phổ biến; hệ điều hành cung cấp chúng cho tiến trình khi chương trình chạy. Các giá trị đọc từ biến môi trường thông thường là chuỗi, nên các kiểu như số nguyên, số thực và boolean cần được chuyển đổi, kiểm tra rõ ràng.

Trong một ứng dụng thực tế, nhiều lớp cấu hình có thể cùng tồn tại: giá trị mặc định an toàn, tệp cấu hình theo dự án, biến môi trường khi triển khai và tham số dòng lệnh. Ứng dụng phải định nghĩa **thứ tự ưu tiên nhất quán** nếu các lớp này cùng đặt một khóa. Không nên đoán thứ tự ưu tiên từ tên công cụ; hãy đọc quy ước của chính ứng dụng.

Tách cấu hình khỏi logic mang lại ba lợi ích: dùng cùng mã nguồn ở nhiều môi trường, dễ kiểm tra khác biệt giữa các lần chạy và giảm nguy cơ đưa thông tin nhạy cảm vào kho mã.

## 4. Ví dụ Python: chọn cấu hình cục bộ hoặc kiểm thử

Xét ứng dụng nhỏ sử dụng SQLite. Ví dụ sau chỉ cần thư viện chuẩn Python, nhằm minh họa cách **tập trung cấu hình, xác thực giá trị và bảo vệ môi trường kiểm thử**. Ta tạo tệp `config.py`:

```python
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Config:
    env: str
    db_path: str
    debug: bool


def load_config(source=None):
    # Truyền dict khi test giúp kiểm thử không phụ thuộc biến môi trường của máy.
    values = os.environ if source is None else source
    env = values.get("APP_ENV", "local").strip().lower()

    if env not in {"local", "test", "production"}:
        raise ValueError(f"APP_ENV không hợp lệ: {env}")

    debug_text = values.get("APP_DEBUG", "false").strip().lower()
    if debug_text not in {"true", "false"}:
        raise ValueError("APP_DEBUG phải là 'true' hoặc 'false'")
    debug = debug_text == "true"

    default_path = ":memory:" if env == "test" else "./data/local.db"
    db_path = values.get("DB_PATH", default_path)

    # Chính sách riêng cho ví dụ: test chỉ dùng SQLite trong bộ nhớ.
    if env == "test" and db_path != ":memory:":
        raise ValueError("Test phải dùng DB_PATH=:memory:")

    if env == "production":
        if not values.get("DB_PATH"):
            raise ValueError("Production phải khai báo DB_PATH")
        if debug:
            raise ValueError("Không bật APP_DEBUG trên production")

    return Config(env=env, db_path=db_path, debug=debug)
```

Một số kết quả có thể dự đoán được:

| Đầu vào cấu hình | Kết quả của `load_config` |
| --- | --- |
| Không truyền biến nào | `env="local"`, `db_path="./data/local.db"`, `debug=False` |
| `APP_ENV=test` | `env="test"`, `db_path=":memory:"` |
| `APP_ENV=test` và `DB_PATH=./data/local.db` | Báo lỗi để tránh ghi nhầm dữ liệu local |
| `APP_ENV=production`, thiếu `DB_PATH` | Báo lỗi ngay khi nạp cấu hình |
| `APP_ENV=production`, `DB_PATH` hợp lệ, `APP_DEBUG=true` | Báo lỗi để ngăn bật chế độ gỡ lỗi |

Trong ví dụ này, `Config` bất biến (`frozen=True`), nên phần còn lại của chương trình có thể dùng một bộ cấu hình đã được kiểm tra mà không vô tình thay đổi các thuộc tính của nó. `:memory:` là tên đặc biệt của SQLite, tạo cơ sở dữ liệu trong bộ nhớ **cho từng kết nối**; nếu đóng kết nối rồi mở kết nối mới, dữ liệu của kết nối cũ không tự tồn tại ở kết nối mới.

Để kiểm tra hành vi cấu hình, tạo tệp `tests/test_config.py`:

```python
import unittest
from config import load_config


class ConfigTests(unittest.TestCase):
    def test_environment_test_uses_memory_database(self):
        cfg = load_config({"APP_ENV": "test"})
        self.assertEqual(cfg.env, "test")
        self.assertEqual(cfg.db_path, ":memory:")
        self.assertFalse(cfg.debug)

    def test_test_cannot_use_local_database(self):
        with self.assertRaises(ValueError):
            load_config({
                "APP_ENV": "test",
                "DB_PATH": "./data/local.db",
            })

    def test_production_requires_explicit_database(self):
        with self.assertRaises(ValueError):
            load_config({"APP_ENV": "production"})

    def test_production_rejects_debug(self):
        with self.assertRaises(ValueError):
            load_config({
                "APP_ENV": "production",
                "DB_PATH": "./data/prod.db",
                "APP_DEBUG": "true",
            })


if __name__ == "__main__":
    unittest.main()
```

Chạy kiểm thử từ thư mục gốc chứa `config.py` và thư mục `tests`:

```powershell
# PowerShell trên Windows
$env:APP_ENV = "test"
$env:DB_PATH = ":memory:"
python -m unittest discover -s tests -v

# Xóa các biến tạm khỏi phiên PowerShell hiện tại khi xong.
Remove-Item Env:\APP_ENV
Remove-Item Env:\DB_PATH
```

Trên shell kiểu Bash, có thể đặt biến chỉ cho một lệnh:

```bash
APP_ENV=test DB_PATH=:memory: python -m unittest discover -s tests -v
```

Các bài kiểm thử trên kiểm tra **logic nạp cấu hình**, chưa kiểm tra toàn bộ truy vấn SQLite hoặc giao tiếp giữa các dịch vụ. Khi viết kiểm thử tích hợp, cần mở kết nối tới cơ sở dữ liệu thử nghiệm thật sự, tạo dữ liệu đầu vào, kiểm tra kết quả và dọn trạng thái sau ca chạy.

Trong dự án có nhiều kết nối hoặc cần quan sát dữ liệu giữa các tiến trình, cơ sở dữ liệu SQLite `:memory:` của ví dụ có thể không phù hợp. Khi ấy có thể dùng tệp tạm hoặc một cơ sở dữ liệu kiểm thử chuyên dụng, nhưng vẫn phải áp dụng cơ chế ngăn truy cập nhầm dữ liệu thật.

## 5. Những khác biệt cấu hình thường gây lỗi

| Hiện tượng | Nguyên nhân có thể | Cách xác minh và xử lý |
| --- | --- | --- |
| “Chạy được trên máy tôi” nhưng thất bại ở CI | Runtime/thư viện khác phiên bản | So phiên bản thực tế; cố định phiên bản và cài từ danh sách phụ thuộc thống nhất |
| Đọc tệp được trên Windows nhưng lỗi ở Linux | Sai chữ hoa/chữ thường, dấu phân cách đường dẫn | Kiểm tra tên tệp thật; dùng API đường dẫn như `pathlib` |
| Chương trình kết nối nhầm cơ sở dữ liệu | `DB_PATH`/`DATABASE_URL` lấy từ môi trường khác | Hiển thị định danh kết nối đã che thông tin nhạy cảm; kiểm tra cấu hình hiệu lực trước khi chạy |
| Bài kiểm thử lúc đậu lúc trượt | Trạng thái dùng chung, giờ hệ thống, mạng, thứ tự chạy | Cô lập dữ liệu; kiểm soát đồng hồ/nguồn ngẫu nhiên; tránh phụ thuộc thứ tự |
| Máy cục bộ chạy nhanh, CI bị hết thời gian | Giới hạn CPU, RAM, mạng hoặc tải hệ thống | Đo thời gian từng bước; dùng timeout hợp lý; loại bỏ các thao tác chờ không cần thiết |
| Một API hoạt động ở local nhưng lỗi ở staging | Địa chỉ, DNS, chứng chỉ, quyền hoặc cấu hình mạng khác | So cấu hình và log; kiểm tra quyền, kết nối và endpoint ở môi trường đích |
| Kết quả ngày giờ hoặc số thập phân khác nhau | Múi giờ, locale, định dạng dữ liệu | Quy định múi giờ lưu trữ (thường UTC), định dạng và quy tắc chuyển đổi khi hiển thị |

Điểm cần nhớ là **khác biệt môi trường là một giả thuyết cần kiểm chứng**. Lỗi giống nhau vẫn có thể do bug trong mã nguồn, dữ liệu không hợp lệ hoặc một điều kiện cạnh tranh, nên không nên mặc định mọi lỗi CI đều do “cấu hình sai”.

## 6. Cô lập và tái lập kiểm thử

Một ca kiểm thử đáng tin cậy cần có kết quả ổn định khi chạy lại với cùng điều kiện. Có ba nguyên tắc cơ bản:

1. **Cô lập tài nguyên:** dùng cơ sở dữ liệu, thư mục tạm, cổng dịch vụ hoặc namespace riêng cho kiểm thử; không trỏ tới dữ liệu phát triển hay dữ liệu sản xuất.
2. **Kiểm soát đầu vào:** chủ động tạo dữ liệu mẫu (fixture/seed), trạng thái ban đầu, thời gian và nguồn ngẫu nhiên nếu chúng tác động đến kết quả.
3. **Dọn dẹp sau chạy:** đóng kết nối, xóa dữ liệu tạm, khôi phục thiết lập bị thay đổi; một bài kiểm thử thất bại cũng cần được dọn trạng thái.

Ví dụ kiểm thử hàm tính tiền nên truyền số lượng và giá cố định. Kiểm thử xử lý ngày đến hạn nên dùng đồng hồ giả hoặc truyền thời điểm vào hàm, thay vì luôn phụ thuộc vào ngày hiện tại. Nếu mỗi lần chạy lại đọc dữ liệu còn sót từ lần trước, kết quả không còn phản ánh riêng logic đang được kiểm tra.

**Không phải kiểm thử nào cũng cần dịch vụ thật:**

- **Unit test:** kiểm tra một thành phần nhỏ; có thể dùng đối tượng giả (mock/stub) cho phụ thuộc bên ngoài.
- **Integration test:** kiểm tra nhiều thành phần giao tiếp; cần tài nguyên kiểm thử có hành vi đủ giống thành phần thật.
- **End-to-end test:** kiểm tra hành trình người dùng trên hệ thống hoàn chỉnh hơn; thường chậm và cần môi trường được chuẩn bị kỹ.

Mock giúp kiểm tra nhanh và chính xác trường hợp cụ thể, nhưng không xác nhận được giao thức kết nối hoặc cấu hình dịch vụ thật. Vì vậy cần phối hợp các cấp kiểm thử tùy theo rủi ro của dự án.

## 7. Làm cho môi trường có thể tái dựng

Tài liệu “cài gói X rồi thử chạy” có thể hoạt động hôm nay nhưng thất bại vài tháng sau khi thư viện cập nhật. Một môi trường dễ tái dựng nên có:

- Phiên bản runtime và công cụ đã xác định.
- Danh sách phụ thuộc cùng phiên bản được khóa hoặc quản lý nhất quán.
- Mẫu cấu hình công khai, chẳng hạn `.env.example`, chỉ chứa tên khóa và giá trị minh họa không nhạy cảm.
- Lệnh thiết lập, kiểm thử và khởi động được mô tả rõ.
- Cách khởi tạo dữ liệu thử và dọn dữ liệu.
- Kiểm tra cấu hình đầu vào trước khi hệ thống bắt đầu phục vụ.

Môi trường ảo của Python, công cụ quản lý phụ thuộc và container có thể giúp giảm khác biệt. Chẳng hạn container thường cố định nhiều thành phần như thư viện và filesystem, nhưng **không bảo đảm mọi máy hoàn toàn giống nhau**: kernel, kiến trúc CPU, mạng, tài nguyên, biến môi trường và dịch vụ ngoài vẫn có thể khác.

Một pipeline CI tốt thường thiết lập môi trường từ cấu hình đã lưu cùng dự án, cài phụ thuộc, chạy kiểm thử và trả kết quả rõ ràng. Việc tạo lại môi trường theo cùng quy trình giảm phụ thuộc vào những thao tác thủ công chỉ có trên máy của một lập trình viên.

## 8. Bảo vệ thông tin và tài nguyên giữa các môi trường

Cấu hình có thể chứa mật khẩu, khóa API hoặc chuỗi kết nối. Cần tách **cấu hình công khai** (ví dụ tên môi trường, mức log mặc định) khỏi **bí mật** (mật khẩu, token). Bí mật nên được cung cấp bằng cơ chế quản lý bí mật hoặc môi trường chạy có kiểm soát; không ghi trực tiếp vào mã nguồn, test fixture công khai hoặc commit lên kho mã.

Các quy tắc thực hành:

- Dùng tài khoản và quyền truy cập riêng cho test; ưu tiên quyền tối thiểu.
- Không sử dụng dữ liệu sản xuất trong kiểm thử thông thường. Nếu bắt buộc cần dữ liệu có hình dạng tương tự, hãy tạo dữ liệu tổng hợp hoặc dữ liệu đã được xử lý theo chính sách bảo vệ thông tin.
- Ngăn cấu hình test kết nối tới địa chỉ/nguồn dữ liệu production, tốt nhất bằng cả kiểm tra trong ứng dụng lẫn phân quyền hạ tầng.
- Không in mật khẩu, token hoặc chuỗi kết nối đầy đủ vào log. Khi chẩn đoán, chỉ ghi thông tin không nhạy cảm như tên môi trường, loại cơ sở dữ liệu và phiên bản ứng dụng.
- Từ chối chạy sớm khi thiếu biến bắt buộc hoặc nhận giá trị nguy hiểm; không âm thầm dùng giá trị mặc định local trong production.

Các quy tắc này cũng làm việc gỡ lỗi dễ hơn, vì một cấu hình sai sẽ tạo lỗi rõ ngay khi khởi động thay vì dẫn đến mất dữ liệu hoặc kết quả khó giải thích.

## 9. Quy trình điều tra khi local và test cho kết quả khác nhau

Giả sử chức năng tạo ghi chú chạy tốt trên máy cá nhân nhưng bài kiểm thử CI thất bại do “không tìm thấy bảng `notes`”. Có thể điều tra theo thứ tự:

1. **Ghi lại triệu chứng:** lệnh thực thi nào lỗi, thông báo cụ thể, phiên bản ứng dụng và bước đầu tiên thất bại.
2. **So môi trường thực tế:** runtime, thư viện, tên môi trường, đường dẫn cơ sở dữ liệu, quyền truy cập; tránh ghi giá trị bí mật.
3. **Xác minh trạng thái dữ liệu:** CI có thực hiện bước tạo bảng hoặc migration hay chưa? Bài kiểm thử đã kết nối đúng cơ sở dữ liệu chưa?
4. **Tái hiện bằng điều kiện giống CI:** dùng cùng phiên bản, biến cấu hình và lệnh khởi tạo; chạy riêng ca lỗi rồi chạy toàn bộ bộ kiểm thử để phát hiện phụ thuộc thứ tự.
5. **Sửa nguyên nhân:** ví dụ thêm bước khởi tạo schema cho cơ sở dữ liệu thử nghiệm trước khi test; bổ sung kiểm tra cấu hình để phát hiện thiếu bước thiết lập.
6. **Chạy lại và ghi nhận:** xác minh ca lỗi cùng các ca liên quan; cập nhật hướng dẫn nếu quy trình dựng môi trường đã thay đổi.

Nếu bảng `notes` chỉ tồn tại trong cơ sở dữ liệu local do lập trình viên từng tạo thủ công, việc đổi đường dẫn CI sang cơ sở dữ liệu local sẽ che đi lỗi quy trình. Cách sửa bền vững là để môi trường kiểm thử **tự chuẩn bị được dữ liệu và cấu trúc cần thiết**.

## 10. Tự kiểm tra hiểu biết

**Tình huống A.** Hai người chạy cùng commit nhưng một người dùng Python phiên bản khác. Vì sao kết quả có thể khác? Cần so sánh runtime và bộ thư viện thực tế trước khi kết luận mã nguồn sai.

**Tình huống B.** Một test truy cập API công khai và thỉnh thoảng thất bại khi mạng chậm. Bạn sẽ cải thiện gì? Có thể thay API bằng stub có phản hồi xác định trong unit test; giữ kiểm thử tích hợp riêng để kiểm tra kết nối thật, có timeout và thông báo lỗi phù hợp.

**Tình huống C.** Test chạy hai lần: lần đầu đậu, lần hai trượt vì khóa dữ liệu đã tồn tại. Bạn cần kiểm tra tính độc lập của dữ liệu đầu vào, bước dọn dẹp và việc dùng chung tài nguyên giữa các lần chạy.

**Bài thực hành ngắn:** hãy thêm một trường `REQUEST_TIMEOUT` vào ví dụ `Config`, chuyển chuỗi đầu vào thành số nguyên dương và viết hai test: một test chấp nhận giá trị hợp lệ, một test từ chối giá trị bằng 0. Thử chạy test với biến môi trường khác nhau để thấy việc xác thực cấu hình giúp phát hiện lỗi trước khi chương trình làm việc với dịch vụ bên ngoài.

## Kết luận

Cùng mã nguồn có thể tạo ra hành vi khác nhau khi runtime, thư viện, cấu hình, dữ liệu hoặc dịch vụ phụ thuộc khác nhau. Môi trường local phục vụ phát triển và gỡ lỗi nhanh; môi trường test được thiết kế để kiểm tra **độc lập, có thể lặp lại và an toàn**. Cách làm hiệu quả là tách cấu hình khỏi logic, xác thực giá trị ngay khi khởi động, cô lập tài nguyên thử nghiệm và mô tả quy trình tái dựng môi trường. Đây là nền tảng để tiến tới kiểm thử tự động, tích hợp liên tục và vận hành phần mềm đáng tin cậy.
