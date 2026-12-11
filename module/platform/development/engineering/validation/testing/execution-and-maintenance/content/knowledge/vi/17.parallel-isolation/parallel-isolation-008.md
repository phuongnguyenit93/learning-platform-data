# Đảo thứ tự chạy để phát hiện dependency giữa các test

Một test suite đáng tin cậy phải cho cùng kết quả khi thứ tự thu thập hoặc thực thi test thay đổi, miễn là từng test được chạy trong cùng điều kiện đầu vào. Nếu một test chỉ thành công sau khi test khác đã tạo dữ liệu, khởi tạo biến toàn cục hoặc làm sạch tài nguyên, suite đang chứa **dependency ngầm theo thứ tự chạy**. Dependency này thường bị che khuất khi mọi lần chạy đều dùng thứ tự mặc định.

Đảo thứ tự chạy là kỹ thuật chủ động thay đổi thứ tự test để tìm ra các giả định ngầm đó. Kỹ thuật này giúp kiểm tra tính độc lập của test, chất lượng cô lập dữ liệu và khả năng tái lập kết quả trong quá trình vận hành suite. Nó đặc biệt hữu ích trước khi bật chạy song song hoặc khi một lỗi chỉ xuất hiện trên CI.

## 1. Dependency giữa các test là gì?

Một test có dependency theo thứ tự khi kết quả của nó phụ thuộc vào việc một test khác đã chạy trước đó. Dependency có thể nằm trong bộ nhớ của tiến trình, dữ liệu lưu bền, cấu hình môi trường hoặc tài nguyên bên ngoài.

Ví dụ sau dùng một danh sách ở phạm vi module. Test thêm sản phẩm làm thay đổi danh sách dùng chung; test kiểm tra giỏ hàng rỗng chỉ đúng khi được chạy trước test thêm sản phẩm.

```python
# cart_tests.py — ví dụ có lỗi
cart_items = []

def test_add_item():
    cart_items.append("book")
    assert cart_items == ["book"]

def test_cart_starts_empty():
    assert cart_items == []
```

Với thứ tự mặc định `test_cart_starts_empty` rồi `test_add_item`, cả hai test đều có thể xanh. Khi đảo thứ tự, `test_cart_starts_empty` thất bại vì trạng thái còn sót lại từ test trước. Lỗi nằm ở việc hai test dùng chung trạng thái có thể thay đổi, chứ không nằm ở thuật toán đảo thứ tự.

Cách sửa là tạo trạng thái mới cho từng test:

```python
import pytest

@pytest.fixture
def cart_items():
    return []

def test_add_item(cart_items):
    cart_items.append("book")
    assert cart_items == ["book"]

def test_cart_starts_empty(cart_items):
    assert cart_items == []
```

Fixture có phạm vi mặc định là `function`, vì vậy mỗi test nhận một danh sách mới. Với dữ liệu hoặc tài nguyên lưu bền, cần áp dụng cùng nguyên tắc bằng transaction rollback, namespace riêng hoặc bước dọn dẹp đáng tin cậy.

## 2. Những nguồn gây phụ thuộc thứ tự thường gặp

| Nguồn trạng thái dùng chung | Biểu hiện khi đảo thứ tự | Hướng xử lý |
| --- | --- | --- |
| Biến toàn cục, singleton, static field hoặc cache trong tiến trình | Test đọc thấy giá trị do test trước để lại | Khởi tạo trạng thái theo từng test; cung cấp API reset rõ ràng khi không thể tạo mới |
| Bản ghi trong database hoặc dữ liệu seed dùng chung | Test tìm thấy bản ghi trùng, dữ liệu đã bị cập nhật hoặc thiếu dữ liệu ban đầu | Dùng transaction rollback, khóa dữ liệu riêng theo test hoặc fixture tạo và xóa dữ liệu |
| File, thư mục, object storage hoặc hàng đợi | Test đọc file cũ, nhận message cũ hoặc ghi đè đầu ra của test khác | Dùng thư mục tạm và tên tài nguyên duy nhất; xóa tài nguyên sau test |
| Biến môi trường, cấu hình process hoặc working directory | Test nhận cấu hình của test trước | Lưu giá trị ban đầu, thiết lập trong setup và khôi phục trong teardown |
| Server, port, tài khoản hoặc dịch vụ dùng chung | Test phụ thuộc vào dịch vụ đã được khởi động hoặc dữ liệu đã đăng nhập | Tạo tài nguyên theo test, cấp phát port động và đóng kết nối sau khi dùng |
| Đồng hồ, số ngẫu nhiên hoặc dữ liệu phụ thuộc thời điểm | Kết quả thay đổi theo thời gian hoặc trạng thái bộ sinh số ngẫu nhiên | Tiêm clock/seed có kiểm soát và ghi lại giá trị đầu vào |
| Thứ tự khởi tạo fixture hoặc hook | Test chỉ chạy được sau một hook không được khai báo rõ | Khai báo dependency trong fixture hoặc setup tường minh; tránh dựa vào thứ tự tình cờ |

Không phải mọi thứ tự đều có ý nghĩa như nhau. Một kịch bản nghiệp vụ có các bước bắt buộc theo trình tự, chẳng hạn tạo đơn hàng rồi thanh toán, có thể cần thứ tự đó. Khi ấy, các bước nên nằm trong cùng một test tích hợp hoặc một workflow được khai báo rõ. Một test độc lập khác không nên ngầm dựa vào việc workflow đó đã chạy trước.

## 3. Quy trình đảo thứ tự có thể tái lập

### Bước 1: Thiết lập lần chạy chuẩn

Trước khi thay đổi thứ tự, chạy suite trong môi trường sạch với cấu hình hiện tại. Ghi lại commit, phiên bản runtime, dependency, cấu hình, dataset hoặc snapshot, kết quả và thời lượng. Nếu suite đã lỗi ở thứ tự chuẩn, xử lý lỗi nền trước để tránh nhầm lỗi cũ với lỗi do đảo thứ tự.

Xác định phạm vi cần kiểm tra: toàn suite, một package, một lớp test hay một nhóm test có chung tài nguyên. Bắt đầu từ phạm vi nhỏ giúp việc truy nguyên test gây rò rỉ trạng thái dễ hơn; sau đó mở rộng để phát hiện dependency giữa các nhóm.

### Bước 2: Đảo thứ tự trong một tiến trình tuần tự

Chạy test theo thứ tự ngẫu nhiên nhưng vẫn tuần tự. Cách này giúp cô lập vấn đề về trạng thái còn sót lại giữa các test mà chưa đưa thêm biến số từ tranh chấp tài nguyên đồng thời.

Với Python và pytest, có thể dùng plugin `pytest-randomly`:

```bash
python -m pip install pytest-randomly
pytest --randomly-seed=20261211 -vv
```

Thay `20261211` bằng seed của lần kiểm tra. Plugin sắp xếp lại thứ tự test và dùng seed để có thể tái hiện lần chạy. Khi một seed phát hiện lỗi, chạy lại đúng seed đó với cùng commit, dependency và dữ liệu đầu vào:

```bash
pytest --randomly-seed=20261211 -vv
```

Nếu dự án dùng framework khác, chọn cơ chế random order được framework hoặc plugin hỗ trợ. Kiểm tra tài liệu của đúng phiên bản đang dùng để biết phạm vi được đảo (method, class, module hay toàn suite) và cách ghi nhận seed. Không tự viết một bộ xáo trộn làm thay đổi thứ tự mà runner báo cáo không đầy đủ.

### Bước 3: Thử nhiều seed và lưu dấu vết

Một seed chỉ kiểm tra một hoán vị. Chạy nhiều seed để tăng khả năng đưa các test có quan hệ phụ thuộc vào những vị trí khác nhau. Có thể bắt đầu với một số seed cố định trong pull request và mở rộng thành nhiều seed trong lịch chạy ban đêm. Số seed cần cân bằng với thời lượng suite; tăng dần dựa trên thời gian và tỷ lệ phát hiện lỗi thực tế.

Mỗi lần chạy cần lưu ít nhất:

- Commit và nhánh đang kiểm tra.
- Phiên bản framework, runtime, hệ điều hành runner và dependency lockfile.
- Seed, phạm vi random order và thứ tự test thực tế nếu runner cung cấp.
- Cấu hình môi trường, mã phiên bản image/container và định danh snapshot dữ liệu.
- Kết quả từng test, log, stack trace, report và thời điểm chạy.

Seed mà thiếu commit hoặc dữ liệu tương ứng có thể không đủ để tái hiện lỗi. Với test phụ thuộc dịch vụ ngoài, cần ghi thêm endpoint/môi trường, phiên bản dịch vụ và định danh dữ liệu kiểm thử phù hợp.

### Bước 4: Phân biệt dependency thứ tự với lỗi đồng thời

Nếu lỗi xuất hiện trong lần chạy ngẫu nhiên tuần tự, nghi ngờ đầu tiên là trạng thái bị rò rỉ giữa các test hoặc setup/teardown không đầy đủ. Nếu chỉ lỗi khi chạy song song, điều tra thêm race condition, tài nguyên dùng chung, giới hạn kết nối và va chạm tên dữ liệu. Một suite có thể chứa cả hai loại vấn đề.

Sau khi kiểm tra tuần tự, mới chạy lại bằng cấu hình song song thường dùng. So sánh kết quả giúp xác định lỗi xuất phát từ thứ tự, từ thực thi đồng thời hay từ sự kết hợp của cả hai.

## 4. Truy nguyên một lỗi do thứ tự

Khi một seed làm suite thất bại, giữ nguyên seed và môi trường trước khi bắt đầu sửa. Thực hiện lần lượt:

1. **Chạy riêng test thất bại trong tiến trình sạch.** Nếu test vẫn lỗi, nguyên nhân có thể nằm trong chính test, cấu hình hoặc dữ liệu đầu vào. Nếu test xanh, có khả năng trạng thái từ test trước đã ảnh hưởng đến nó.
2. **Chạy lại cả suite với đúng seed.** Xác nhận lỗi có tái hiện ổn định không và lưu lại danh sách test đứng trước test lỗi.
3. **Thu hẹp nhóm test đứng trước.** Chạy test lỗi sau từng nhóm nhỏ hoặc thu hẹp dần tiền tố thứ tự để tìm test đầu tiên làm thay đổi trạng thái. Có thể dùng chia đôi nhóm nếu suite đủ lớn và lỗi tái hiện ổn định.
4. **Kiểm tra tài nguyên bị chia sẻ.** So sánh database, file, cache, biến môi trường, hàng đợi và trạng thái dịch vụ trước/sau nhóm nghi vấn.
5. **Xác nhận bản sửa bằng nhiều seed.** Chạy lại seed đã gây lỗi để chứng minh lỗi cũ đã hết, sau đó chạy thêm seed khác để kiểm tra test không chỉ vô tình phù hợp với một thứ tự mới.

Các dấu hiệu thường gặp:

| Quan sát | Khả năng cần kiểm tra |
| --- | --- |
| Test lỗi khi chạy riêng | Assertion, setup, dữ liệu hoặc cấu hình của chính test |
| Test xanh khi chạy riêng nhưng lỗi sau một test cụ thể | Trạng thái dùng chung hoặc teardown của test đứng trước |
| Cùng seed, cùng môi trường nhưng lúc xanh lúc đỏ | Nondeterminism, race condition, thời gian hoặc dịch vụ ngoài |
| Chạy ngẫu nhiên tuần tự xanh nhưng chạy song song đỏ | Tranh chấp tài nguyên hoặc thiếu cô lập giữa worker |
| Lỗi chỉ xuất hiện trên CI | Khác biệt môi trường, thứ tự thu thập, dữ liệu tồn dư hoặc cấu hình runner |

Không nên chỉ chạy lặp test lỗi cho đến khi nó xanh. Cần giữ lại lần chạy lỗi ban đầu và chứng minh điều kiện gây lỗi đã được loại bỏ.

## 5. Sửa dependency tận gốc

Chọn cách sửa theo vòng đời của tài nguyên:

- **Trạng thái trong bộ nhớ:** tạo object mới theo test; dùng fixture phạm vi function; khôi phục global hoặc static state trong teardown nếu không thể thay đổi thiết kế.
- **Database:** tạo dữ liệu riêng với khóa duy nhất cho từng test; dùng transaction và rollback khi phù hợp; tránh phụ thuộc vào thứ tự seed hoặc ID tăng dần cố định.
- **File và thư mục:** dùng thư mục tạm riêng; đặt tên đầu ra theo test; đóng file handle và dọn dữ liệu kể cả khi assertion thất bại.
- **Cấu hình và môi trường:** thiết lập cấu hình ngay trong test/fixture; lưu và phục hồi giá trị cũ; tránh thay đổi cấu hình process mà không có cleanup.
- **Dịch vụ và kết nối:** khởi tạo server hoặc client trong fixture có vòng đời rõ ràng; đóng socket, connection và consumer; dùng port động để tránh va chạm.
- **Thời gian và tính ngẫu nhiên:** tiêm clock và random generator; truyền seed như đầu vào; không phụ thuộc vào thời điểm hệ thống hoặc seed ngầm.

Setup và teardown phải an toàn khi test thất bại giữa chừng. Đặt bước cleanup trong cơ chế `finally`, fixture teardown hoặc hook tương ứng của framework để tài nguyên vẫn được giải phóng khi assertion ném lỗi. Với tài nguyên có chi phí cao, có thể dùng fixture cấp module hoặc session, nhưng phải chứng minh các test không làm thay đổi trạng thái mà test khác dựa vào.

Nếu một test thực sự cần kết quả của bước trước, hãy mô tả chuỗi hành vi trong cùng một test hoặc tạo một fixture/workflow có dependency tường minh. Không dùng marker ép thứ tự cho cả suite để che lỗi cô lập; cách đó khiến kết quả phụ thuộc vào cấu hình runner và làm giảm khả năng chạy song song.

## 6. Đưa kiểm tra đảo thứ tự vào CI/CD

Một quy trình thực tế có thể kết hợp ba lớp:

| Thời điểm | Cách chạy | Mục đích |
| --- | --- | --- |
| Mỗi pull request | Suite chuẩn và một hoặc vài seed cố định | Phản hồi nhanh, có thể tái hiện từ log CI |
| Theo lịch (ví dụ hằng đêm) | Nhiều seed, có thể tăng phạm vi suite | Khám phá thêm hoán vị mà không kéo dài mọi pull request |
| Khi có lỗi | Chạy lại seed và thứ tự đã lưu trên môi trường tương đương | Xác minh nguyên nhân và bản sửa |

Ví dụ lệnh trong job CI có thể nhận seed từ biến cấu hình:

```bash
TEST_ORDER_SEED="${TEST_ORDER_SEED:-20261211}"
pytest --randomly-seed="$TEST_ORDER_SEED" \
  --junitxml="test-results.xml" -vv
```

Job cần in seed ra log và lưu report cùng artifact của lần chạy. Nếu seed được tạo tự động, phải ghi lại giá trị thực tế thay vì chỉ ghi rằng test đã chạy random. Khi retry, giữ nguyên seed và các đầu vào quan trọng; một lần retry với seed mới không phải là tái hiện cùng điều kiện.

Không nên để một lần chạy random thất bại bị tự động retry rồi chỉ báo trạng thái xanh mà không lưu lần lỗi đầu tiên. Retry có thể hữu ích để phân loại lỗi chập chờn, nhưng kết quả đầu tiên vẫn cần được giữ để điều tra. Theo dõi tỷ lệ lỗi theo seed, test, runner và môi trường để nhận ra nhóm test thường xuyên gây nhiễu.

## 7. Tiêu chí hoàn thành

Việc kiểm tra đảo thứ tự có thể xem là đạt khi:

- Suite chạy thành công ở thứ tự chuẩn và qua các seed đại diện trong môi trường được ghi nhận.
- Test có thể chạy độc lập hoặc khai báo rõ workflow cần nhiều bước.
- Dữ liệu, file, cấu hình và tài nguyên dùng chung được khởi tạo, cô lập và dọn dẹp theo vòng đời xác định.
- Lỗi phát hiện được có seed, commit, log và report đủ để tái hiện; bản sửa đã được xác minh bằng seed gây lỗi và các seed khác.
- CI lưu lại bằng chứng của lần chạy thất bại, đồng thời có cách chạy lại với cùng điều kiện.

Đảo thứ tự không chứng minh mọi test hoàn toàn độc lập: số hoán vị có thể rất lớn và một số dependency chỉ xuất hiện với dữ liệu hoặc môi trường đặc biệt. Vì vậy, hãy kết hợp random order với kiểm tra fixture, review tài nguyên dùng chung, chạy song song có kiểm soát và theo dõi lỗi CI. Mục tiêu là làm cho mỗi test có đầu vào, trạng thái và kết quả rõ ràng, để thứ tự chạy không trở thành một điều kiện ẩn của chất lượng kiểm thử.
