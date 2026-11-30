# Kiểm thử đơn vị, tích hợp, toàn hệ thống và kiểm thử chấp nhận

## 1. Vì sao cần nhiều mức kiểm thử?

Trong phát triển phần mềm, **kiểm thử (testing)** là quá trình thực hiện hoặc đánh giá hệ thống nhằm tìm bằng chứng rằng phần mềm đáp ứng các yêu cầu đã đặt ra, đồng thời phát hiện sai sót. Một phép thử thường xác định **đầu vào hoặc điều kiện ban đầu**, **hành động cần thực hiện** và **kết quả mong đợi** (test oracle). Khi kết quả thực tế khác kết quả mong đợi, nhóm phát triển có cơ sở để điều tra lỗi.

Một hàm tính tiền có thể trả kết quả đúng khi chạy riêng, nhưng trang đặt hàng vẫn thất bại do ứng dụng ghi dữ liệu sai, không gọi được dịch vụ thanh toán, hoặc hiểu sai quy tắc nghiệp vụ. Vì thế, kiểm thử cần được thực hiện ở những **mức (test levels)** khác nhau, từ một thành phần nhỏ đến sản phẩm hoàn chỉnh và mục tiêu của người sử dụng.

Bốn mức thường gặp là:

1. **Kiểm thử đơn vị (unit testing):** xác minh hành vi của một đơn vị mã nguồn trong phạm vi được cô lập phù hợp.
2. **Kiểm thử tích hợp (integration testing):** xác minh các thành phần phối hợp và trao đổi dữ liệu với nhau.
3. **Kiểm thử toàn hệ thống (system testing):** xác minh hành vi của hệ thống hoàn chỉnh qua các luồng sử dụng và thuộc tính cần thiết.
4. **Kiểm thử chấp nhận (acceptance testing):** xác định sản phẩm có đáp ứng tiêu chí chấp nhận và nhu cầu sử dụng đã thỏa thuận hay không.

Đây là cách **phân loại theo phạm vi và mục đích kiểm thử**. Nó khác với cách phân loại theo đối tượng kiểm tra (chức năng, hiệu năng, bảo mật, khả dụng), cách thực hiện (thủ công, tự động) hoặc mức độ biết mã nguồn (hộp đen, hộp trắng). Chẳng hạn, ở mức hệ thống có thể kiểm thử cả chức năng đặt hàng lẫn thời gian phản hồi; ở mức chấp nhận có thể dùng kịch bản tự động hoặc để người dùng nghiệp vụ thao tác trực tiếp.

## 2. Một ví dụ xuyên suốt: ứng dụng đặt hàng

Giả sử một ứng dụng bán hàng có quy tắc sau:

- Khách hàng chọn sản phẩm, số lượng và mã giảm giá.
- Với sản phẩm giá **120.000 đồng**, mua **2 sản phẩm** và giảm **10%**, tiền hàng là **216.000 đồng**; ví dụ này chưa tính phí vận chuyển.
- Hệ thống phải kiểm tra tồn kho, lưu đơn hàng và chuyển yêu cầu tới cổng thanh toán.
- Đơn hàng chỉ được xác nhận khi các bước nghiệp vụ cần thiết thành công; nếu thanh toán thất bại, ứng dụng phải xử lý trạng thái đơn phù hợp, tránh xác nhận nhầm hoặc trừ kho không đúng.
- Nhân viên nghiệp vụ chỉ chấp nhận tính năng khi khách hàng có thể đặt hàng đúng quy định và thấy thông báo dễ hiểu.

Ta có thể quan sát cùng một chức năng từ nhiều phạm vi:

| Mức kiểm thử | Câu hỏi trọng tâm | Ví dụ trong ứng dụng đặt hàng |
| --- | --- | --- |
| Đơn vị | Một hàm/lớp có tính đúng không? | Hàm tính tiền trả **216.000 đồng** cho bộ đầu vào đã cho. |
| Tích hợp | Các thành phần có phối hợp đúng không? | Thành phần xử lý đơn ghi đúng tổng tiền vào cơ sở dữ liệu và đọc lại được. |
| Toàn hệ thống | Luồng hoàn chỉnh có hoạt động không? | Khách đặt hàng qua giao diện/API, thanh toán thử nghiệm, nhận trạng thái đơn chính xác. |
| Chấp nhận | Hành vi đó có đúng yêu cầu kinh doanh không? | Chủ sản phẩm xác nhận chính sách giảm giá, cách báo lỗi và điều kiện xác nhận đơn phù hợp tiêu chí đã thỏa thuận. |

Các mức kiểm thử **bổ sung** cho nhau. Một lỗi có thể chỉ xuất hiện khi ghép nhiều thành phần, và một hệ thống chạy đúng về mặt kỹ thuật vẫn có thể chưa đáp ứng nhu cầu thực tế.

## 3. Kiểm thử đơn vị (Unit testing)

### 3.1. Mục tiêu và ranh giới

Đơn vị kiểm thử thường là một hàm, phương thức, lớp hoặc mô-đun nhỏ có hành vi xác định. Kiểm thử đơn vị tập trung vào logic và các trường hợp biên; nó cố gắng hạn chế phụ thuộc vào mạng, đồng hồ hệ thống, hệ thống tệp, cơ sở dữ liệu hoặc dịch vụ bên ngoài để chạy nhanh và cho kết quả ổn định.

Ví dụ, hàm tính tiền chỉ cần giá, số lượng và tỷ lệ giảm giá. Không cần mở trình duyệt, đăng nhập hay gọi cổng thanh toán để kiểm tra phép tính đó.

### 3.2. Ví dụ Python với `unittest`

Để tránh sai số của số thực nhị phân khi biểu diễn tiền, ví dụ dùng `Decimal`:

```python
from decimal import Decimal
import unittest


def tinh_tien_hang(don_gia: Decimal, so_luong: int,
                   ty_le_giam: Decimal) -> Decimal:
    if don_gia < 0:
        raise ValueError("Đơn giá không được âm")
    if so_luong <= 0:
        raise ValueError("Số lượng phải lớn hơn 0")
    if not Decimal("0") <= ty_le_giam <= Decimal("1"):
        raise ValueError("Tỷ lệ giảm phải từ 0 đến 1")

    tong = don_gia * so_luong * (Decimal("1") - ty_le_giam)
    return tong.quantize(Decimal("0.01"))


class TestTinhTienHang(unittest.TestCase):
    def test_giam_muoi_phan_tram(self):
        self.assertEqual(
            tinh_tien_hang(Decimal("120000"), 2, Decimal("0.10")),
            Decimal("216000.00"),
        )

    def test_khong_giam_gia(self):
        self.assertEqual(
            tinh_tien_hang(Decimal("50000"), 1, Decimal("0")),
            Decimal("50000.00"),
        )

    def test_so_luong_khong_hop_le(self):
        with self.assertRaises(ValueError):
            tinh_tien_hang(Decimal("120000"), 0, Decimal("0.10"))

    def test_ty_le_giam_vuot_muc(self):
        with self.assertRaises(ValueError):
            tinh_tien_hang(Decimal("120000"), 2, Decimal("1.1"))


if __name__ == "__main__":
    unittest.main()
```

Mỗi phương thức `test_...` có một tình huống và một kết quả kỳ vọng cụ thể. Có thể lưu ví dụ thành `test_tinh_tien.py` và chạy bằng `python -m unittest test_tinh_tien.py`. Trong hệ thống thật, cách làm tròn và đơn vị tiền tệ phải theo quy định nghiệp vụ; việc dùng hai chữ số thập phân ở đây chỉ phục vụ ví dụ.

### 3.3. Chọn ca kiểm thử hiệu quả

Thay vì chỉ kiểm tra đường đi thành công, hãy nghĩ tới:

- **Phân lớp tương đương:** số lượng hợp lệ (1, 2, 3, ...) và không hợp lệ (0, số âm).
- **Giá trị biên:** tỷ lệ giảm ở `0`, `1` và ngay ngoài khoảng hợp lệ.
- **Đường lỗi:** tham số không hợp lệ phải tạo lỗi có thể kiểm soát.
- **Bất biến (invariant):** với giá và số lượng không âm/hợp lệ, tiền hàng không được âm; với tỷ lệ giảm tăng, tổng tiền không được tăng nếu các yếu tố khác giữ nguyên.

Khi một đơn vị phụ thuộc vào dịch vụ khác, có thể thay dịch vụ đó bằng **test double** như stub hoặc mock để tạo phản hồi có kiểm soát. Ví dụ, giả lập kết quả thanh toán thất bại để kiểm tra logic chuyển trạng thái đơn. Tuy nhiên, một bài chỉ dùng mock **không chứng minh** rằng giao tiếp với dịch vụ thanh toán thật là chính xác; việc đó thuộc trách nhiệm của kiểm thử tích hợp hoặc kiểm thử hợp đồng giao tiếp.

**Ưu điểm:** chạy nhanh, dễ xác định vị trí lỗi, hỗ trợ sửa mã và tái cấu trúc. **Giới hạn:** không tự phát hiện được các lỗi cấu hình, giao thức, truy vấn cơ sở dữ liệu và tương tác giữa nhiều mô-đun.

## 4. Kiểm thử tích hợp (Integration testing)

### 4.1. Mục tiêu và những rủi ro thường gặp

Kiểm thử tích hợp tập trung vào **ranh giới giao tiếp**: cấu trúc dữ liệu, tham số, thứ tự gọi, transaction, định dạng thông điệp, quyền truy cập, cấu hình và cách xử lý lỗi. Những thành phần hoạt động đúng riêng lẻ vẫn có thể thất bại khi kết hợp.

Ví dụ về điểm tích hợp của ứng dụng bán hàng:

1. Lớp xử lý đơn hàng ↔ lớp truy cập cơ sở dữ liệu.
2. API đặt hàng ↔ dịch vụ tồn kho.
3. Dịch vụ thanh toán ↔ cổng thanh toán bên ngoài.
4. Dịch vụ đơn hàng ↔ hàng đợi thông điệp gửi thông báo.

Kiểm thử tích hợp có thể tiến hành từng cặp/từng nhóm thành phần, sau đó mở rộng dần. Với hệ thống phân tán, cần quan tâm cả timeout, retry, idempotency (lặp yêu cầu không tạo tác dụng phụ ngoài ý muốn) và dữ liệu cuối cùng có nhất quán không.

### 4.2. Ví dụ tích hợp với SQLite

Ví dụ sau thực sự thực hiện câu lệnh SQL qua kết nối SQLite, khác với việc chỉ mock lời gọi `INSERT`:

```python
from decimal import Decimal
import sqlite3
import unittest


def luu_don_hang(conn, ma_don: str, tong: Decimal):
    with conn:
        conn.execute(
            "INSERT INTO don_hang (ma_don, tong) VALUES (?, ?)",
            (ma_don, str(tong)),
        )


def doc_tong_tien(conn, ma_don: str):
    row = conn.execute(
        "SELECT tong FROM don_hang WHERE ma_don = ?", (ma_don,)
    ).fetchone()
    return Decimal(row[0]) if row else None


class TestLuuDonHang(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE TABLE don_hang (ma_don TEXT PRIMARY KEY, tong TEXT NOT NULL)"
        )

    def tearDown(self):
        self.conn.close()

    def test_ghi_va_doc_lai(self):
        luu_don_hang(self.conn, "DH001", Decimal("216000.00"))
        self.assertEqual(
            doc_tong_tien(self.conn, "DH001"), Decimal("216000.00")
        )

    def test_khong_cho_trung_ma_don(self):
        luu_don_hang(self.conn, "DH001", Decimal("216000.00"))
        with self.assertRaises(sqlite3.IntegrityError):
            luu_don_hang(self.conn, "DH001", Decimal("100000.00"))


if __name__ == "__main__":
    unittest.main()
```

Ở đây phép thử xác nhận rằng tầng ứng dụng và cơ sở dữ liệu thống nhất về bảng, cột, kiểu dữ liệu quy ước, câu SQL và ràng buộc khóa chính. Tuy nhiên, SQLite `:memory:` **không thay thế hoàn toàn** hệ quản trị cơ sở dữ liệu chạy thực tế: cú pháp SQL, cơ chế transaction, đồng thời truy cập và hành vi kiểu dữ liệu có thể khác. Với rủi ro phụ thuộc cơ sở dữ liệu, nên có thêm kiểm thử dùng cùng loại database và phiên bản gần với môi trường triển khai.

### 4.3. Thiết kế ca kiểm thử tích hợp

Một ca tích hợp tốt cần xác định thành phần nào là **thật**, thành phần nào được giả lập, và giao diện nào đang được xác minh. Các tình huống có giá trị gồm:

- Đúng dữ liệu: ứng dụng ghi tổng tiền và trạng thái, truy vấn đọc lại đúng.
- Sai hợp đồng: đối tác trả thiếu trường bắt buộc hoặc đổi kiểu dữ liệu.
- Lỗi kết nối: database hoặc dịch vụ hết thời gian phản hồi, ứng dụng trả lỗi kiểm soát.
- Gọi trùng: webhook thanh toán được gửi lại, hệ thống không ghi nhận thanh toán hai lần.
- Lỗi giữa quy trình: ghi đơn thành công nhưng cập nhật tồn kho thất bại; hệ thống có biện pháp khôi phục hoặc bù trừ đúng thiết kế.

Nếu phụ thuộc bên ngoài khó kiểm soát, nhóm có thể sử dụng môi trường sandbox hoặc bản thay thế có hợp đồng rõ ràng. Test double giúp điều khiển tình huống hiếm gặp, nhưng vẫn cần một số bài kiểm tra với tương tác thật để phát hiện lỗi tương thích.

## 5. Kiểm thử toàn hệ thống (System testing)

### 5.1. Kiểm tra phần mềm như một sản phẩm hoàn chỉnh

Kiểm thử toàn hệ thống xác minh một hệ thống đã tích hợp đầy đủ có vận hành theo đặc tả hay không. Điểm quan sát thường là **giao diện công khai** như trang web, ứng dụng di động hoặc API; phép thử có thể bao gồm nhiều thành phần bên trong mà người kiểm thử không cần gọi trực tiếp từng hàm.

Một kịch bản đặt hàng xuyên suốt có thể là:

1. Chuẩn bị tài khoản thử nghiệm, sản phẩm còn ít nhất hai đơn vị hàng và mã giảm giá 10%.
2. Đăng nhập, thêm hai sản phẩm giá 120.000 đồng vào giỏ.
3. Áp dụng mã giảm giá và xác nhận tiền hàng hiển thị là 216.000 đồng (phí vận chuyển được kiểm tra riêng theo yêu cầu).
4. Gửi yêu cầu đặt hàng; dùng cổng thanh toán ở chế độ sandbox để hoàn tất thanh toán thử.
5. Xác minh đơn có mã duy nhất, trạng thái đúng, chi tiết tiền hàng đúng và số lượng tồn kho được cập nhật theo quy tắc hệ thống.
6. Truy cập lại lịch sử đơn hàng để chắc chắn trạng thái vẫn được lưu bền vững.

Một ca hệ thống cũng có thể là **ca âm**: thanh toán bị từ chối, người dùng thấy thông báo có thể hiểu được, và đơn không chuyển sang trạng thái đã thanh toán. Đặt tình huống trước và xác định rõ kết quả cần quan sát giúp phép thử có thể lặp lại.

### 5.2. Kiểm thử hệ thống không chỉ là nhấp qua giao diện

Kiểm thử hệ thống có thể bao gồm các thuộc tính **phi chức năng**:

| Thuộc tính | Câu hỏi cần kiểm tra | Ví dụ tiêu chí có thể đo |
| --- | --- | --- |
| Hiệu năng | Hệ thống đáp ứng được tải dự kiến không? | Phần lớn yêu cầu đặt hàng trong kịch bản tải xác định hoàn tất dưới ngưỡng đã thống nhất. |
| Bảo mật | Người dùng có vượt quyền được không? | Tài khoản A không đọc được đơn hàng riêng của B. |
| Khả năng phục hồi | Hệ thống xử lý sự cố thành phần thế nào? | Mất kết nối thanh toán không tạo đơn được xác nhận sai. |
| Khả dụng | Người dùng có hiểu và hoàn thành nhiệm vụ không? | Luồng đặt hàng có thông báo lỗi và chỉ dẫn sửa dữ liệu rõ ràng. |
| Tương thích | Sản phẩm chạy trong môi trường mục tiêu không? | Các trình duyệt, kích thước màn hình và phiên bản được hỗ trợ hoạt động đúng. |

Các ngưỡng định lượng phải xuất phát từ yêu cầu cụ thể; không nên tự coi một con số minh họa là tiêu chuẩn áp dụng cho mọi hệ thống.

### 5.3. Môi trường và dữ liệu

Kết quả system test chỉ có ý nghĩa khi điều kiện thử được biết rõ: phiên bản ứng dụng, cấu hình, dữ liệu đầu vào, phiên bản database, dịch vụ liên quan và khả năng tái hiện lỗi. Môi trường **staging** càng gần production càng hữu ích, nhưng không nhất thiết trùng hoàn toàn. Tuyệt đối tránh thực hiện thanh toán thật hoặc gửi dữ liệu thử tới người dùng thật ngoài ý muốn.

**Ưu điểm:** phát hiện lỗi luồng tổng thể, phân quyền, cấu hình và hành vi thực tế. **Giới hạn:** chậm hơn, khó tìm nguyên nhân hơn khi nhiều thành phần tham gia; các bài qua giao diện dễ mất ổn định nếu phụ thuộc thời gian hoặc dữ liệu dùng chung.

## 6. Kiểm thử chấp nhận (Acceptance testing)

### 6.1. Ai quyết định tính năng đã đạt?

Kiểm thử chấp nhận trả lời câu hỏi: **sản phẩm có đáp ứng các tiêu chí để được chấp nhận hay không?** Tiêu chí này có thể do khách hàng, chủ sản phẩm (product owner), người dùng nghiệp vụ hoặc bộ phận có thẩm quyền xác định từ trước. Đây là điểm khác biệt về **mục tiêu đánh giá**, không nhất thiết khác về quy mô kỹ thuật: một phép thử chấp nhận cũng có thể chạy qua giao diện toàn hệ thống.

Ví dụ, hệ thống tính tiền đúng theo công thức lập trình nhưng nghiệp vụ thực tế yêu cầu **không cho áp mã giảm giá với một nhóm sản phẩm**. Nếu quy tắc đó chưa được triển khai, các phép thử đơn vị hoặc hệ thống theo đặc tả cũ có thể đều vượt qua, trong khi phép thử chấp nhận theo tiêu chí kinh doanh mới vẫn thất bại.

Các hình thức thường gặp:

- **UAT (User Acceptance Testing):** người dùng hoặc đại diện nghiệp vụ đánh giá các công việc thực tế.
- **Operational acceptance testing:** đánh giá điều kiện vận hành như theo dõi, sao lưu, khôi phục và hỗ trợ triển khai.
- **Alpha/Beta testing:** thử nghiệm với nhóm người dùng được chọn trong những điều kiện và giai đoạn phù hợp.

Không phải tổ chức nào cũng dùng toàn bộ các hình thức trên, và việc có kiểm thử chấp nhận **không tự động bảo đảm** hệ thống không còn lỗi.

### 6.2. Viết tiêu chí rõ ràng theo Given–When–Then

Một tiêu chí chấp nhận tốt phải quan sát và xác minh được. Ví dụ:

```gherkin
Tính năng: Áp dụng giảm giá khi đặt hàng

Kịch bản: Khách hàng được giảm 10% trên tiền hàng
  Cho trước sản phẩm A có giá 120000 đồng và còn 5 sản phẩm
  Và mã SALE10 đang hợp lệ, giảm 10% cho sản phẩm A
  Khi khách hàng mua 2 sản phẩm A và áp dụng mã SALE10
  Thì tiền hàng trước phí vận chuyển là 216000 đồng
  Và màn hình xác nhận hiển thị mã giảm giá đã áp dụng

Kịch bản: Mã giảm giá hết hạn
  Cho trước mã SALE10 đã hết hạn
  Khi khách hàng nhập mã SALE10
  Thì hệ thống báo mã đã hết hạn
  Và tổng tiền không bị giảm bởi mã đó
```

**Given** mô tả điều kiện ban đầu; **When** mô tả hành động; **Then** mô tả kết quả quan sát được. Cú pháp Gherkin tạo cấu trúc rõ ràng để trao đổi giữa nghiệp vụ, kiểm thử và lập trình. Nó chỉ trở thành bài kiểm thử tự động khi có công cụ và các bước thực thi tương ứng; viết Gherkin không tự động chạy phép thử.

Trước khi nghiệm thu, các bên cần thống nhất **đối tượng kiểm thử, dữ liệu thử, tiêu chí đạt/trượt, phạm vi lỗi chấp nhận được và ai là người phê duyệt**. Nếu tiêu chí mơ hồ như “trang đặt hàng phải nhanh”, hãy làm rõ thành điều kiện đo lường và tải cụ thể.

## 7. So sánh bốn mức kiểm thử

| Tiêu chí | Đơn vị | Tích hợp | Toàn hệ thống | Chấp nhận |
| --- | --- | --- | --- | --- |
| Trọng tâm | Logic thành phần | Giao tiếp giữa thành phần | Hành vi sản phẩm đã ghép đầy đủ | Mức đáp ứng kỳ vọng được thỏa thuận |
| Phạm vi thông thường | Hàm, lớp, mô-đun | Hai hoặc nhiều thành phần | Ứng dụng/hệ thống hoàn chỉnh | Kịch bản nghiệp vụ, điều kiện nghiệm thu |
| Phụ thuộc ngoài | Thường được cô lập | Có một số phụ thuộc thật | Gần với triển khai thực | Theo kịch bản nghiệm thu và môi trường lựa chọn |
| Tốc độ thường gặp | Nhanh | Trung bình | Thường chậm hơn | Tùy cách tổ chức/thực hiện |
| Khi thất bại | Thường dễ khoanh vùng | Lần theo giao diện tích hợp | Có thể cần nhiều log/traces | Cần đối chiếu lại tiêu chí và hành vi |
| Người tham gia | Chủ yếu lập trình viên | Lập trình viên, QA | QA, kỹ sư kiểm thử, phát triển | Nghiệp vụ, người dùng đại diện, QA, sản phẩm |

Các đặc điểm trong bảng là xu hướng, **không phải quy tắc tuyệt đối**. Một unit test có thể chạy chậm nếu thiết kế kém; acceptance test hoàn toàn có thể tự động hóa và chạy thường xuyên. Không nên quyết định mức kiểm thử chỉ bằng tên framework hoặc công cụ.

### Từ nhỏ đến lớn: khả năng xác định nguyên nhân và chi phí thực thi

```mermaid
flowchart TB
    U["Đơn vị: logic nhỏ, phản hồi nhanh"]
    I["Tích hợp: hợp đồng và luồng dữ liệu"]
    S["Toàn hệ thống: hành vi xuyên suốt"]
    A["Chấp nhận: tiêu chí nghiệp vụ"]
    U --> I --> S --> A
```

Sơ đồ thể hiện **độ mở rộng phạm vi quan sát**, chứ không ngụ ý mọi dự án phải chạy theo đúng thứ tự tuyến tính hoặc một bài test cấp trên luôn thay thế cấp dưới. Thực tế nhóm có thể viết tiêu chí chấp nhận trước (acceptance test–driven development) rồi triển khai các phép thử đơn vị để dẫn dắt mã nguồn.

## 8. Phối hợp các mức kiểm thử trong quy trình phát triển

Một quy trình tham khảo cho tính năng đặt hàng:

1. **Làm rõ yêu cầu và rủi ro.** Chốt chính sách giá, giảm giá, tồn kho, trạng thái thanh toán; định nghĩa tiêu chí chấp nhận với người phụ trách nghiệp vụ.
2. **Viết và chạy unit test.** Kiểm tra phép tính, quy tắc xác thực, chuyển trạng thái và các tình huống biên mỗi khi sửa mã.
3. **Chạy integration test.** Kiểm tra SQL, API giữa dịch vụ, sự kiện, transaction và hành vi khi thành phần phụ thuộc bị lỗi.
4. **Chạy system test.** Triển khai phiên bản cần thử lên môi trường kiểm thử có kiểm soát; chạy luồng hoàn chỉnh và kiểm tra các yêu cầu phi chức năng quan trọng.
5. **Thực hiện acceptance test.** Đối chiếu kết quả với tiêu chí đã chốt, ghi nhận những điểm chưa đạt; người có trách nhiệm quyết định trạng thái nghiệm thu.
6. **Duy trì regression test.** Khi sửa lỗi hoặc phát triển thêm tính năng, chạy lại các bài liên quan để phát hiện hành vi cũ bị ảnh hưởng.

Trong CI/CD, nhóm thường chạy nhiều bài đơn vị ở mỗi lần thay đổi mã, chạy tích hợp ở các mốc cần thiết và dùng một tập kiểm thử hệ thống/chấp nhận tự động quan trọng trước triển khai. Mô hình **test pyramid** khuyến khích có nhiều phép thử nhỏ, nhanh và ít phép thử toàn trình đắt đỏ hơn; tỷ lệ cụ thể cần dựa vào kiến trúc, rủi ro và chi phí bảo trì, không có con số phù hợp mọi dự án.

### 8.1. Thiết kế bộ kiểm thử theo rủi ro

Không thể kiểm thử mọi tổ hợp đầu vào. Hãy ưu tiên chức năng có ảnh hưởng lớn: tiền, dữ liệu người dùng, phân quyền, an toàn dữ liệu và các điểm tích hợp hay thay đổi. Với mỗi yêu cầu, đặt câu hỏi:

- Sai ở đâu sẽ gây hậu quả nghiêm trọng nhất?
- Có trường hợp biên, điều kiện âm hoặc bước chuyển trạng thái nào dễ bị bỏ sót?
- Cần xác nhận ở mức nào để phát hiện lỗi sớm nhất mà vẫn có bằng chứng đáng tin?
- Có cần một phép thử bổ sung ở mức cao hơn để bao phủ sự tương tác thật không?

Ví dụ, phép tính chiết khấu nên được kiểm tra dày ở mức đơn vị, nhưng tính đúng đắn của toàn bộ thanh toán vẫn cần phép thử tích hợp và toàn trình có kiểm soát.

### 8.2. Tránh bài kiểm thử không ổn định

**Flaky test** là phép thử lúc đạt lúc trượt dù mã ứng dụng và ý định kiểm tra không thay đổi. Các nguyên nhân thường gặp gồm dữ liệu chung bị sửa bởi bài khác, phụ thuộc vào giờ hiện tại, thứ tự chạy, thời gian chờ cố định, mạng không ổn định và kết quả ngẫu nhiên.

Biện pháp thường dùng: cô lập dữ liệu từng ca, chuẩn bị và dọn dữ liệu có kiểm soát, điều khiển thời gian khi cần, gán định danh duy nhất, chờ theo điều kiện thực sự thay vì `sleep` cố định và ghi log/traces để xác định nguyên nhân. **Không nên đơn giản xóa một bài test thất bại lặp lại** trước khi hiểu vấn đề.

### 8.3. Đọc kết quả kiểm thử cho đúng

- **Pass:** điều kiện được kiểm tra đã đạt trong môi trường và bộ dữ liệu đó; không khẳng định toàn bộ phần mềm không còn lỗi.
- **Fail:** có chênh lệch so với kỳ vọng hoặc lỗi thiết lập cần được phân tích; cần phân biệt lỗi sản phẩm với lỗi của chính phép thử/môi trường.
- **Skipped/Blocked:** phép thử chưa được thực hiện hoặc không thể hoàn tất; không được tính như bằng chứng chức năng đã đạt.
- **Code coverage:** tỷ lệ mã được thực thi bởi bài kiểm thử; độ phủ cao không bảo đảm assert đủ tốt, đúng yêu cầu hoặc đã kiểm tra hết trường hợp biên.

Một báo cáo lỗi hữu ích nên có phiên bản, môi trường, dữ liệu đầu vào, các bước tái hiện, kết quả kỳ vọng, kết quả thực tế và log hoặc hình ảnh phù hợp. Khi sửa xong, bổ sung một ca hồi quy tại mức nhỏ nhất có thể bắt đúng lỗi, rồi chạy các mức cao hơn cần thiết để đảm bảo tương tác.

## 9. Những nhầm lẫn cần tránh

**“Unit test đã xanh thì hệ thống chắc chắn đúng.”** Không đúng: phép thử cô lập không đảm bảo tương tác database, giao thức hoặc cấu hình.

**“Integration test chỉ kiểm tra API.”** Không đúng: kết nối cơ sở dữ liệu, hàng đợi, hệ thống tệp, thư viện và trao đổi giữa các mô-đun đều có thể là đối tượng tích hợp.

**“System test và acceptance test luôn là hai luồng kỹ thuật khác nhau.”** Không hẳn: cùng một kịch bản đặt hàng có thể vừa là kiểm thử hệ thống, vừa cung cấp bằng chứng nghiệm thu; điểm khác là **mục tiêu và người quyết định tiêu chí đạt**.

**“Càng nhiều bài giao diện càng tốt.”** Không hẳn: các bài qua giao diện thường tốn chi phí chạy và bảo trì. Hãy kiểm tra logic ở mức thấp khi có thể, rồi bổ sung kịch bản xuyên suốt cho các hành trình rủi ro cao.

**“Độ phủ 100% nghĩa là không còn lỗi.”** Không đúng: độ phủ cho biết phần mã đã được thực thi theo một chỉ số đo, không cho biết bộ dữ liệu và các phép xác nhận có đủ tốt hay không.

## 10. Tự kiểm tra kiến thức

1. Một hàm áp mã giảm giá trả kết quả sai khi số lượng bằng 0. Nên phát hiện trước tiên ở mức nào, vì sao?
2. Lớp lưu đơn hàng hoạt động riêng nhưng lỗi do cột trong database đã đổi tên. Mức kiểm thử nào phù hợp nhất để bắt lỗi sớm?
3. Khách hàng đặt hàng thành công trên trình duyệt nhưng trạng thái đơn không tồn tại sau khi tải lại trang. Hãy mô tả một phép thử toàn hệ thống để tái hiện.
4. Ứng dụng tính tiền đúng công thức đã lập trình, nhưng công thức không đúng chính sách giảm giá được khách hàng phê duyệt. Loại bằng chứng kiểm thử nào giúp phát hiện sự khác biệt?
5. Nếu 100 unit test đều đạt và 3 system test thất bại không ổn định, có nên bỏ 3 bài đó để pipeline xanh không? Bạn sẽ kiểm tra nguyên nhân nào trước?

**Gợi ý:** (1) đơn vị vì lỗi logic đầu vào; (2) tích hợp vì liên quan hợp đồng với database; (3) đặt đơn rồi tải lại hoặc truy vấn lịch sử để đối chiếu trạng thái lưu bền vững; (4) tiêu chí kiểm thử chấp nhận; (5) không, cần điều tra dữ liệu dùng chung, đồng bộ bất đồng bộ, phụ thuộc môi trường và độ ổn định của bài thử.

## 11. Kết luận

Kiểm thử đơn vị giúp xác minh logic nhỏ và phản hồi nhanh; kiểm thử tích hợp kiểm tra giao tiếp và dữ liệu giữa thành phần; kiểm thử toàn hệ thống quan sát hành vi của sản phẩm đã ghép đầy đủ; kiểm thử chấp nhận đánh giá mức đáp ứng các tiêu chí sử dụng và nghiệp vụ. Kết hợp các mức theo **rủi ro, ranh giới kỹ thuật và mục đích đánh giá**, cùng với dữ liệu thử có thể tái hiện và kết quả kỳ vọng rõ ràng, tạo ra bằng chứng chất lượng đáng tin cậy hơn so với phụ thuộc vào một loại phép thử duy nhất.
