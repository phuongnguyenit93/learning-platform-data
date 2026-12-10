# Xây oracle từ trạng thái và bất biến của mô hình

Trong kiểm thử theo mô hình (*model-based testing*), mô hình mô tả trạng thái, sự kiện, điều kiện và các chuyển đổi mà hệ thống được kỳ vọng tuân theo. Tuy nhiên, tạo được chuỗi hành động từ mô hình vẫn chưa đủ để kết luận hệ thống đúng. Sau khi thực hiện mỗi hành động, nhóm cần một cách xác định kết quả thực tế có phù hợp với quy tắc hay không. Cách xác định đó là **oracle kiểm thử (*test oracle*)**.

Một oracle có thể so sánh trạng thái thực tế với trạng thái mô hình dự đoán, kiểm tra các bất biến phải luôn đúng, hoặc xác minh những thuộc tính về chuỗi sự kiện theo thời gian. Oracle tốt không chỉ kiểm tra một trường `status`; nó xem xét những điều kiện nghiệp vụ phải được bảo toàn, chẳng hạn số dư không âm, không có hai chỗ được cấp cho cùng một chỗ ngồi, hoặc một đơn đã hủy không được tiếp tục giao theo luồng thông thường.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, việc xây oracle từ trạng thái và bất biến giúp chuyển quy tắc nghiệp vụ thành test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng. Bài học này trình bày cách chọn trạng thái quan sát được, xác định bất biến, xây dựng kỳ vọng độc lập, kiểm tra sau từng chuyển đổi và xử lý các tình huống bất đồng bộ.

## 1. Test oracle trong kiểm thử theo mô hình

**Test oracle** là cơ chế hoặc nguồn tri thức dùng để quyết định một kết quả kiểm thử là đúng hay sai. Oracle trả lời câu hỏi: “Với trạng thái ban đầu và chuỗi hành động này, kết quả nào được chấp nhận theo yêu cầu?”

Trong kiểm thử theo mô hình, thường có hai phía:

- **Mô hình tham chiếu:** biểu diễn trừu tượng về hành vi được yêu cầu, gồm trạng thái, sự kiện, điều kiện, chuyển đổi và các quy tắc bất biến.
- **Hệ thống được kiểm thử (SUT):** phần mềm thực tế nhận thao tác và tạo ra phản hồi, trạng thái, dữ liệu hoặc sự kiện.

Sau một hành động, mô hình có thể dự đoán trạng thái tiếp theo hoặc các thuộc tính cần đúng. Oracle so sánh dự đoán đó với những gì quan sát được từ SUT.

```mermaid
flowchart TD
    A["Trạng thái mô hình hiện tại"] --> B["Chọn hành động hợp lệ"]
    B --> C["Mô hình dự đoán trạng thái và bất biến"]
    B --> D["Thực hiện hành động trên SUT"]
    D --> E["Quan sát phản hồi, trạng thái và tác động"]
    C --> F["Test oracle"]
    E --> F
    F --> G{"Kết quả phù hợp?"}
    G -- "Có" --> H["Tiếp tục chuỗi kiểm thử"]
    G -- "Không" --> I["Ghi nhận sai lệch và bằng chứng"]
```

Oracle có thể được xây từ:

- Trạng thái dự kiến sau mỗi chuyển đổi.
- Bất biến phải đúng ở mọi trạng thái hoặc tại những điểm xác định.
- Điều kiện bảo vệ (*guard*) và quy tắc cho phép/từ chối hành động.
- Các quan hệ giữa nhiều đối tượng, chẳng hạn số dư, tồn kho hoặc số chỗ.
- Thuộc tính của chuỗi sự kiện, chẳng hạn không giao hàng trước khi thanh toán được xác nhận.
- Hợp đồng API, tiêu chí chấp nhận, bảng quyết định hoặc kết quả chuẩn đã được phê duyệt.

Một oracle có thể dùng nhiều nguồn. Ví dụ, API xác nhận trạng thái đơn, sổ cái xác nhận giao dịch và event log xác nhận sự kiện đầu ra. Cần ghi rõ nguồn nào có thẩm quyền cho từng thuộc tính.

## 2. Trạng thái mô hình và trạng thái quan sát từ hệ thống

Mô hình thường giữ một biểu diễn đơn giản hơn hệ thống thật. Mô hình có thể chỉ ghi `PENDING`, `CONFIRMED` hoặc `CANCELLED`, trong khi SUT có nhiều bảng, dịch vụ, hàng đợi và cờ xử lý nội bộ.

Vì vậy, cần phân biệt:

- **Trạng thái mô hình:** trạng thái trừu tượng mà quy tắc nghiệp vụ mô tả.
- **Trạng thái SUT:** dữ liệu và trạng thái thực tế của hệ thống.
- **Trạng thái quan sát:** phần thông tin mà test có thể đọc được qua API, giao diện, sự kiện, log hoặc nguồn dữ liệu được phép.
- **Trạng thái suy ra:** kết luận được tính từ nhiều giá trị quan sát, ví dụ một tài khoản được xem là có thể giao dịch khi trạng thái tài khoản đang hoạt động và không bị khóa.

Oracle cần ánh xạ được trạng thái quan sát của SUT sang trạng thái trừu tượng của mô hình. Không nhất thiết so sánh từng trường nội bộ. Chẳng hạn, mô hình chỉ quan tâm đơn đã thanh toán hay chưa; hệ thống có thể lưu nhiều bản ghi giao dịch, nhưng oracle cần xác minh nghĩa vụ thanh toán của đơn đã được đáp ứng đúng một lần.

### Xác định nguồn sự thật

Trước khi viết assertion, xác định thành phần sở hữu trạng thái nghiệp vụ. Giao diện có thể hiển thị dữ liệu cache; API đọc có thể cập nhật chậm; event log có thể ghi nhận thông điệp đã phát nhưng chưa chứng minh bên nhận đã xử lý.

| Thuộc tính cần xác minh | Nguồn quan sát có thể phù hợp | Câu hỏi cần làm rõ |
|---|---|---|
| Trạng thái đơn hàng | Order API hoặc nguồn dữ liệu được chỉ định | Trạng thái nào là nguồn có thẩm quyền? |
| Số dư tài khoản | Sổ cái hoặc dịch vụ số dư | Số dư được tính từ giao dịch nào và tại thời điểm nào? |
| Số chỗ còn lại | Dịch vụ đặt chỗ hoặc inventory ledger | Chỗ được giữ và chỗ đã xác nhận có được tính riêng không? |
| Sự kiện đã phát | Event log hoặc test probe | Phát sự kiện có đồng nghĩa với xử lý hoàn tất không? |
| Hành động được phép | API nghiệp vụ hoặc hành vi giao diện | Hành động có bị chặn theo đúng trạng thái và quyền không? |

Không nên dùng một nguồn dữ liệu tùy tiện chỉ vì nó dễ truy cập. Nếu nguồn quan sát không phản ánh hợp đồng nghiệp vụ, test có thể báo sai hoặc bỏ sót lỗi.

### Ánh xạ trạng thái thay vì so sánh cấu trúc nội bộ

Giả sử mô hình có ba trạng thái đăng ký:

- `PENDING_PAYMENT`: đang chờ thanh toán.
- `CONFIRMED`: đã xác nhận.
- `CANCELLED`: đã hủy.

SUT có thể biểu diễn bằng `registration.status`, `payment.status`, `cancelled_at` và các bản ghi lịch sử. Oracle có thể ánh xạ:

| Trạng thái mô hình | Điều kiện quan sát trong SUT |
|---|---|
| `PENDING_PAYMENT` | Đăng ký còn hiệu lực chờ thanh toán; chưa có giao dịch được xác nhận |
| `CONFIRMED` | Đăng ký được xác nhận và có bằng chứng thanh toán hợp lệ nếu quy tắc yêu cầu |
| `CANCELLED` | Đăng ký đã hủy; không còn giữ chỗ theo chính sách |

Các điều kiện ánh xạ phải được xác nhận theo hệ thống thực tế. Nếu trạng thái `CONFIRMED` không bắt buộc thanh toán, không được đưa điều kiện thanh toán vào oracle chỉ vì ví dụ khác có quy tắc đó.

## 3. Bất biến là gì?

**Bất biến (*invariant*)** là một điều kiện phải luôn đúng trong phạm vi và thời điểm mà mô hình quy định. Bất biến thường không mô tả một hành động đơn lẻ; nó giới hạn những trạng thái hoặc kết quả mà hệ thống được phép đạt tới.

Ví dụ:

- Số dư tài khoản không được âm nếu sản phẩm không cho phép thấu chi.
- Một chỗ ngồi chỉ được cấp cho tối đa một người tại cùng một buổi.
- Số lượng hàng khả dụng không được âm.
- Tổng số tiền phân bổ cho các dòng thanh toán phải khớp tổng nghĩa vụ đã ghi nhận.
- Một giao dịch đã được xử lý không được tạo tác động tài chính lần thứ hai khi nhận lại cùng sự kiện.
- Đơn đã hủy không được có lệnh giao hàng mới theo luồng thông thường.

Bất biến có thể áp dụng cho:

- Một đối tượng, như số dư hoặc trạng thái tài khoản.
- Một nhóm đối tượng, như số chỗ đã cấp không vượt sức chứa.
- Quan hệ giữa nhiều đối tượng, như tổng dòng hóa đơn bằng tổng hóa đơn.
- Một chuỗi sự kiện, như không có `DeliveryConfirmed` trước `ShipmentCreated`.
- Một khoảng thời gian hoặc điều kiện cuối cùng, như mọi yêu cầu hợp lệ phải được xử lý trong thời hạn quy định.

### Bất biến trạng thái và bất biến chuyển đổi

**Bất biến trạng thái** phải đúng khi đối tượng ở một trạng thái hoặc trong toàn bộ miền trạng thái. Ví dụ, `available_seats >= 0`.

**Bất biến chuyển đổi** giới hạn quan hệ giữa trạng thái trước và sau. Ví dụ, mỗi lần xác nhận một chỗ đặt thành công thì số chỗ khả dụng giảm đúng một; nếu yêu cầu bị từ chối thì số chỗ không thay đổi.

Một bất biến chuyển đổi có thể được viết:

\[
S_{after} = f(S_{before}, event)
\]

Trong đó hàm `f` biểu diễn thay đổi được phép theo quy tắc. Nếu sự kiện không hợp lệ, quy tắc có thể yêu cầu trạng thái nghiệp vụ không đổi, dù audit hoặc bộ đếm vận hành được phép cập nhật.

### Bất biến toàn cục và bất biến theo trạng thái

Một số điều kiện luôn phải đúng, bất kể trạng thái. Ví dụ, định danh giao dịch là duy nhất. Những điều kiện khác chỉ áp dụng ở một số trạng thái. Ví dụ, khi đơn ở `SHIPPED`, phải có mã vận đơn; khi đơn ở `CANCELLED`, không được còn giữ chỗ chưa giải phóng.

Hãy ghi rõ phạm vi của từng bất biến. Nếu nói “số chỗ giữ không âm”, cần xác định đó là số chỗ khả dụng, số chỗ đã giữ hay tổng sức chứa. Nếu nói “đơn hủy không có vận đơn”, cần xác định quy tắc có cho phép vận đơn cũ được lưu để audit hay không.

## 4. Viết bất biến đủ chính xác để kiểm tra

Một bất biến tốt cần có:

1. **Chủ thể:** đối tượng hoặc nhóm đối tượng mà điều kiện áp dụng.
2. **Thuộc tính:** giá trị hoặc quan hệ được kiểm tra.
3. **Phạm vi:** mọi trạng thái, một số trạng thái hay một thời điểm cụ thể.
4. **Điều kiện ngoại lệ:** trường hợp được phép vi phạm nếu có.
5. **Nguồn quan sát:** nơi lấy dữ liệu để đánh giá.
6. **Thời điểm đánh giá:** ngay sau chuyển đổi, sau khi hệ thống hội tụ hay tại cuối chuỗi.

Ví dụ chưa đủ rõ: “Tồn kho phải chính xác”. Cần cụ thể hóa:

```text
Đối tượng: SKU và kho đang xét
Phạm vi: sau mỗi giao dịch giữ hàng hoặc giải phóng hàng đã hoàn tất
Bất biến:
  available_quantity >= 0
  available_quantity + reserved_quantity = sellable_quantity
Ngoại lệ: không tính hàng hỏng hoặc hàng bị cách ly vào sellable_quantity
Nguồn quan sát: inventory ledger đã commit
Thời điểm: sau khi giao dịch kho hoàn tất
```

Đây là ví dụ minh họa. Quan hệ giữa `available_quantity`, `reserved_quantity` và `sellable_quantity` phải khớp định nghĩa dữ liệu của sản phẩm; không được áp dụng công thức nếu hệ thống có thêm hàng đang vận chuyển, hàng chờ kiểm định hoặc cách tính khác.

### Tránh bất biến mơ hồ hoặc không thể quan sát

Các câu như “dữ liệu luôn nhất quán”, “không bao giờ có lỗi” hoặc “mọi giao dịch an toàn” không thể được kiểm tra trực tiếp. Hãy chuyển chúng thành điều kiện đo được: không có hai booking cùng chiếm một slot, tổng tiền ghi sổ khớp tổng giao dịch, hoặc mỗi event ID chỉ tạo tối đa một tác động logic.

Nếu bất biến chỉ đúng sau khi hệ thống xử lý bất đồng bộ hoàn tất, phải xác định thời hạn hội tụ và điều kiện nhận biết hoàn tất. Không nên kiểm tra quá sớm rồi kết luận sai, cũng không nên chờ vô hạn.

## 5. Xây oracle từ trạng thái dự kiến

Một cách phổ biến là dùng mô hình như một máy trạng thái hữu hạn (*finite-state machine*). Mỗi test case chuẩn bị trạng thái ban đầu, thực hiện sự kiện và so sánh trạng thái quan sát được với trạng thái mô hình dự đoán.

Quy trình cơ bản:

1. Khởi tạo trạng thái mô hình và trạng thái SUT tương ứng.
2. Chọn một sự kiện được phép theo mô hình.
3. Mô hình tính trạng thái tiếp theo và các tác động được phép.
4. Gửi sự kiện tới SUT.
5. Quan sát SUT tại điểm có thẩm quyền.
6. Ánh xạ trạng thái SUT sang trạng thái trừu tượng.
7. So sánh với dự đoán và kiểm tra các bất biến liên quan.
8. Nếu đạt, đồng bộ trạng thái mô hình để tiếp tục chuỗi; nếu sai, lưu chuỗi thao tác và bằng chứng.

Ví dụ với đăng ký khóa học:

| Bước | Trạng thái mô hình trước | Sự kiện | Trạng thái dự đoán sau |
|---|---|---|---|
| 1 | `NOT_REGISTERED` | `Register` khi còn chỗ và đủ điều kiện | `PENDING_PAYMENT` |
| 2 | `PENDING_PAYMENT` | `PaymentSucceeded` hợp lệ | `CONFIRMED` |
| 3 | `CONFIRMED` | `CompleteCourse` khi đạt yêu cầu | `COMPLETED` |

Sau mỗi bước, oracle kiểm tra trạng thái thực tế. Ngoài ra, có thể kiểm tra bất biến số chỗ: khi đăng ký được tạo, chỗ được giữ đúng một lần; khi xác nhận hoặc hủy, trạng thái giữ chỗ phải tuân theo quy tắc đã định.

### So sánh trạng thái có thể cần so sánh một phần

Mô hình trừu tượng có thể không biết tất cả trường trong SUT. Oracle chỉ nên so sánh những thuộc tính có ý nghĩa với mô hình và hợp đồng. Ví dụ, không cần so sánh `updated_at` đến từng mili giây nếu thời điểm đó không thuộc yêu cầu. Ngược lại, nếu hạn thanh toán phụ thuộc timestamp, độ chính xác và múi giờ có thể là một phần bắt buộc.

So sánh một phần không có nghĩa bỏ qua tùy tiện. Hãy ghi danh sách thuộc tính được kiểm tra và lý do các thuộc tính khác nằm ngoài oracle hiện tại.

## 6. Xây oracle từ bất biến

Oracle dựa trên bất biến kiểm tra các điều kiện phải được giữ qua một hoặc nhiều chuyển đổi. Cách này đặc biệt hữu ích khi khó tính trước toàn bộ trạng thái chi tiết nhưng vẫn biết những điều không được phép xảy ra.

Ví dụ với ví điện tử không cho phép thấu chi:

- Số dư khả dụng không âm.
- Mỗi mã giao dịch chỉ được ghi nhận một lần.
- Tổng số tiền ghi nợ và ghi có của một giao dịch nội bộ phải cân bằng theo quy tắc sổ cái.
- Giao dịch bị từ chối không làm giảm số dư.

Sau mỗi lần nạp tiền, chuyển tiền, thanh toán hoặc hoàn tiền, oracle kiểm tra các điều kiện này. Test có thể sinh nhiều chuỗi thao tác khác nhau; bất biến vẫn là tiêu chuẩn đánh giá chung.

### Bất biến trước và sau thao tác

Một số bất biến phải đúng trước khi thực hiện thao tác, một số chỉ có thể đánh giá sau khi hoàn tất. Ví dụ:

| Thời điểm | Điều kiện |
|---|---|
| Trước chuyển tiền | Tài khoản nguồn tồn tại, đang hoạt động và có đủ số dư theo quy tắc |
| Sau chuyển tiền thành công | Số dư nguồn giảm đúng số tiền; số dư đích tăng đúng số tiền; có một giao dịch được ghi nhận |
| Sau chuyển tiền bị từ chối | Số dư hai tài khoản không thay đổi; không ghi giao dịch thành công |
| Sau mọi lần xử lý | Không có số dư âm nếu thấu chi bị cấm; ID giao dịch không trùng |

Một test case có thể kiểm tra nhiều bất biến cùng lúc. Tuy nhiên, khi một bất biến thất bại, cần ghi rõ điều kiện nào vi phạm để chẩn đoán được nguyên nhân.

### Bất biến quan hệ giữa nhiều đối tượng

Nhiều quy tắc không thể kiểm tra trên một đối tượng đơn lẻ. Ví dụ:

- Tổng số chỗ đã xác nhận và đang giữ không vượt sức chứa.
- Tổng dòng hóa đơn bằng tổng hóa đơn sau giảm giá và thuế.
- Tổng tiền hoàn không vượt số tiền đã thu trừ các khoản đã hoàn.
- Mỗi booking tham chiếu tới đúng một người dùng và một slot hợp lệ.

Oracle cần truy vấn hoặc tính toán trên tập dữ liệu liên quan. Phải xác định snapshot hoặc thời điểm đọc để tránh kết quả tạm thời không nhất quán trong khi transaction chưa hoàn tất.

## 7. Phân biệt bất biến an toàn và thuộc tính tiến triển

Một bất biến thường mô tả điều không được xảy ra. Trong kỹ thuật xác minh mô hình, có thể phân biệt:

- **Thuộc tính an toàn (*safety property*):** một điều xấu không bao giờ được xảy ra. Ví dụ, không có hai người được xác nhận cùng một chỗ; số dư không âm; đơn chưa thanh toán không được giao.
- **Thuộc tính tiến triển (*liveness property*):** một điều tốt cuối cùng phải xảy ra khi các điều kiện cần thiết được thỏa mãn. Ví dụ, yêu cầu hợp lệ cuối cùng được xử lý; thông điệp được retry sẽ hoàn tất hoặc đi tới trạng thái lỗi cuối trong giới hạn quy định.

Hai loại thuộc tính cần oracle khác nhau. Safety thường có thể kiểm tra sau mỗi bước hoặc trên mọi trạng thái đã quan sát. Liveness cần một giới hạn thời gian hoặc một điều kiện kết thúc để biết khi nào phải kết luận thất bại.

Ví dụ:

```text
Safety:
  Không có hai booking CONFIRMED cùng chiếm một seat_id trong cùng session.

Liveness:
  Mọi booking hợp lệ được tiếp nhận phải đạt CONFIRMED hoặc một trạng thái lỗi cuối
  trong thời hạn xử lý được công bố.
```

Nếu chỉ kiểm tra safety, hệ thống có thể không tạo booking trùng nhưng lại để yêu cầu hợp lệ treo vô thời hạn. Nếu chỉ kiểm tra liveness, hệ thống có thể xử lý nhanh nhưng xác nhận hai người cho cùng một chỗ. Cần cả hai khi nghiệp vụ yêu cầu.

## 8. Ví dụ đầy đủ: đặt chỗ có sức chứa giới hạn

Giả sử một buổi học có sức chứa tối đa (C) chỗ. Người học có thể gửi yêu cầu giữ chỗ, xác nhận sau thanh toán hoặc hủy. Quy tắc giả định:

- Chỉ tài khoản đủ điều kiện mới được giữ chỗ.
- Số chỗ khả dụng không được âm.
- Một người học không có hai booking đang hoạt động cho cùng buổi học.
- Tổng booking đang giữ và đã xác nhận không vượt sức chứa.
- Hủy booking giải phóng đúng một chỗ.
- Gửi lại cùng yêu cầu với cùng idempotency key không tạo booking thứ hai.

Các quy tắc này là giả định để minh họa. Hệ thống thực tế có thể có waitlist, thời hạn giữ chỗ, giới hạn số buổi hoặc trạng thái chờ thanh toán; các điều kiện đó phải được thêm vào mô hình khi thuộc yêu cầu.

### Trạng thái và sự kiện

Trạng thái booking:

- `NONE`: chưa có booking.
- `HELD`: đã giữ chỗ, đang chờ xác nhận.
- `CONFIRMED`: đã xác nhận.
- `CANCELLED`: đã hủy.

Sự kiện:

- `Reserve`: yêu cầu giữ chỗ.
- `Confirm`: xác nhận booking.
- `Cancel`: hủy booking.
- `Expire`: hết hạn giữ chỗ nếu chính sách có thời hạn.

### Bất biến

Với sức chứa `C`, số booking đang giữ là `H` và số booking đã xác nhận là `F`:

\[
H \geq 0, \qquad F \geq 0, \qquad H + F \leq C
\]

Ngoài ra:

- Mỗi `learner_id` có tối đa một booking `HELD` hoặc `CONFIRMED` cho một buổi học.
- Một booking `CANCELLED` không được chiếm chỗ.
- Một yêu cầu lặp có cùng idempotency key không tăng `H + F`.

### Oracle sau các chuyển đổi

| Trạng thái trước | Sự kiện | Điều kiện | Trạng thái dự đoán | Bất biến cần kiểm tra |
|---|---|---|---|---|
| `NONE` | `Reserve` | Còn chỗ, người học đủ điều kiện | `HELD` | `H + F` tăng đúng 1 và không vượt `C` |
| `HELD` | `Confirm` | Thanh toán hoặc điều kiện xác nhận hợp lệ | `CONFIRMED` | Tổng số chỗ chiếm dụng không đổi |
| `HELD` | `Cancel` | Booking còn hiệu lực | `CANCELLED` | `H` giảm đúng 1 |
| `CONFIRMED` | `Cancel` | Chính sách cho phép hủy | `CANCELLED` | `F` giảm đúng 1 |
| `NONE` | `Reserve` | Đã hết chỗ | `NONE` hoặc trạng thái từ chối theo hợp đồng | `H + F` không đổi và không vượt `C` |
| `CANCELLED` | `Reserve` lặp cùng idempotency key cũ | Cùng yêu cầu đã xử lý trước đó | Không tạo booking mới | Không tăng số chỗ chiếm dụng |

Trạng thái cuối cùng cho một yêu cầu bị từ chối có thể là không tạo booking hoặc một bản ghi yêu cầu bị từ chối. Điều đó phụ thuộc mô hình dữ liệu. Oracle phải xác minh bất biến nghiệp vụ thay vì giả định cấu trúc lưu trữ.

### Test case cụ thể

Giả sử buổi học có sức chứa `C = 2`, ban đầu `H = 0`, `F = 0`.

| ID | Chuỗi thao tác | Kỳ vọng trạng thái | Bất biến sau chuỗi |
|---|---|---|---|
| SEAT-01 | Người học A `Reserve` | A ở `HELD` | `H=1`, `F=0`, tổng bằng 1 |
| SEAT-02 | A `Confirm` | A ở `CONFIRMED` | `H=0`, `F=1`, tổng bằng 1 |
| SEAT-03 | Người học B `Reserve` | B ở `HELD` | `H=1`, `F=1`, tổng bằng 2 |
| SEAT-04 | Người học C `Reserve` | Yêu cầu bị từ chối | `H=1`, `F=1`, tổng vẫn bằng 2 |
| SEAT-05 | B `Cancel` | B ở `CANCELLED` | `H=0`, `F=1`, tổng bằng 1 |
| SEAT-06 | C gửi lại cùng yêu cầu đã từ chối với key mới | Có thể được `HELD` nếu chỗ còn và đủ điều kiện | Tổng tăng đúng 1, không vượt 2 |

Ví dụ này cho thấy oracle không chỉ so sánh trạng thái từng booking. Nó còn kiểm tra quan hệ giữa các booking và sức chứa chung của buổi học.

## 9. Kết hợp trạng thái dự kiến và bất biến

Oracle trạng thái và oracle bất biến bổ trợ nhau.

- Oracle trạng thái phát hiện chuyển đổi sai: mô hình dự đoán `CONFIRMED`, SUT vẫn ở `HELD` hoặc chuyển nhầm sang `CANCELLED`.
- Oracle bất biến phát hiện lỗi tích lũy hoặc tương tác: từng booking có trạng thái hợp lệ nhưng tổng số chỗ bị vượt sức chứa.
- Oracle chuỗi sự kiện phát hiện lỗi về thứ tự: trạng thái cuối có vẻ hợp lệ nhưng `DeliveryConfirmed` đã xảy ra trước `ShipmentCreated`.

Một test case có thể áp dụng cả ba. Không nên chỉ dùng trạng thái cuối vì nhiều lỗi trung gian đã được che lấp khi hệ thống tiếp tục xử lý.

### Kiểm tra sau từng bước và cuối chuỗi

Kiểm tra sau từng bước giúp xác định chính xác chuyển đổi nào làm vi phạm bất biến. Kiểm tra cuối chuỗi giúp xác nhận các điều kiện tích lũy hoặc quan hệ toàn cục.

Ví dụ, trong chuỗi nạp tiền, chuyển tiền, hoàn tiền:

1. Sau mỗi giao dịch, kiểm tra số dư không âm.
2. Sau mỗi chuyển tiền, kiểm tra tổng thay đổi số dư theo quy tắc sổ cái.
3. Sau khi gửi lại cùng event, kiểm tra số giao dịch logic không tăng.
4. Cuối chuỗi, đối chiếu tổng nạp, tổng chi, tổng hoàn và số dư.

Nếu chỉ kiểm tra bước cuối, một lỗi tạm thời có thể được bù trừ bởi giao dịch sau và không còn nhìn thấy. Vì vậy, với bất biến quan trọng, nên kiểm tra tại mọi điểm chuyển đổi có liên quan.

## 10. Tránh oracle tự xác nhận chính mô hình

Một rủi ro lớn trong kiểm thử theo mô hình là mô hình và oracle cùng dùng một logic sai. Khi đó, SUT có thể sai giống mô hình và test vẫn đạt.

Ví dụ, nếu cả mô hình và code kiểm thử cùng dùng công thức `fee = weight * rate` nhưng yêu cầu thực tế quy định làm tròn theo từng dòng trước khi cộng, hai bên có thể cho cùng một kết quả sai. Việc so sánh SUT với mô hình không đảm bảo mô hình là đúng.

Để giảm rủi ro:

- Xây mô hình từ yêu cầu hoặc quy tắc được phê duyệt, không sao chép nguyên logic triển khai.
- Dùng nguồn oracle độc lập cho các phép tính quan trọng, chẳng hạn bảng kết quả chuẩn đã được nghiệp vụ xác nhận.
- Kiểm tra các ví dụ tính toán bằng cách thủ công hoặc bằng một cách triển khai độc lập.
- Dùng bất biến tổng quát bổ sung cho trạng thái dự kiến.
- Rà soát mô hình với người hiểu nghiệp vụ và người kiểm thử khác.
- Lưu phiên bản quy tắc và dữ liệu tham chiếu để biết oracle nào đã được dùng.

Mô hình không cần được viết bằng ngôn ngữ hoặc thư viện khác với SUT, nhưng cần tránh dùng chung chính đoạn logic có nguy cơ chứa lỗi. Sự độc lập về nguồn quy tắc và cách tính quan trọng hơn việc khác ngôn ngữ lập trình.

### Oracle dựa trên ví dụ chuẩn

Với quy tắc phức tạp, có thể chuẩn bị một tập ví dụ đầu vào/đầu ra đã được phê duyệt. Mô hình dùng các quy tắc tổng quát, còn một số test case đối chiếu với bảng chuẩn độc lập. Cách này giúp phát hiện lỗi nếu logic mô hình bị hiểu sai.

### Oracle dạng quan hệ

Khi khó biết chính xác một đầu ra duy nhất, có thể kiểm tra quan hệ giữa nhiều lần chạy. Ví dụ:

- Tăng số lượng đặt hàng không làm tổng tiền trước thuế giảm nếu đơn giá không đổi và không có bậc giảm giá.
- Gửi lại cùng yêu cầu idempotent không tạo thêm tác động.
- Hủy một booking đang giữ giải phóng đúng một chỗ.

Đây là oracle quan hệ (*metamorphic oracle* hoặc thuộc tính quan hệ) khi không dễ xác định đầu ra tuyệt đối cho mọi dữ liệu. Quan hệ phải dựa trên quy tắc nghiệp vụ; không áp dụng một quan hệ đơn điệu nếu giảm giá, giới hạn hoặc quy tắc làm tròn có thể làm nó sai.

## 11. Oracle cho sự kiện bất đồng bộ

Trong hệ thống hướng sự kiện, trạng thái mô hình có thể dự đoán kết quả cuối, nhưng SUT cần thời gian để xử lý. Oracle phải phân biệt:

1. Sự kiện đã được gửi.
2. Sự kiện đã được tiếp nhận.
3. Sự kiện đã được xác thực và xử lý.
4. Trạng thái chính đã được cập nhật.
5. Các hệ thống phụ thuộc đã hội tụ.

Một phản hồi `202 Accepted` thường chỉ xác nhận yêu cầu đã được tiếp nhận theo hợp đồng; nó không tự chứng minh chuyển đổi cuối đã hoàn tất. Oracle cần chờ điều kiện quan sát được với timeout xác định.

### Dùng chờ theo điều kiện

Thay vì `sleep` một khoảng cố định rồi đọc trạng thái, hãy polling theo điều kiện có giới hạn. Ví dụ, chờ tối đa 5 giây để `booking.status = CONFIRMED`, đồng thời lưu trạng thái cuối, event ID và log nếu timeout.

Thời hạn 5 giây chỉ là ví dụ. Giá trị thực tế phải dựa trên SLA hoặc tiêu chí kiểm thử đã thống nhất. Nếu hệ thống có trạng thái trung gian như `PROCESSING`, oracle có thể cho phép trạng thái đó trong thời gian chờ nhưng vẫn cần giới hạn để kết luận.

### Bất biến trong thời gian hội tụ

Một số bất biến cần đúng ngay lập tức, ví dụ không được cấp cùng một chỗ cho hai booking. Một số thuộc tính có thể chỉ đúng sau khi các dịch vụ đồng bộ xong, ví dụ bản sao báo cáo cập nhật tổng số booking.

Hãy phân loại:

- **Bất biến tức thời:** phải đúng sau transaction hoặc tại điểm commit.
- **Bất biến sau hội tụ:** phải đúng trong một thời hạn được công bố.
- **Thuộc tính tiến triển:** hệ thống cuối cùng phải đạt trạng thái thành công hoặc trạng thái lỗi cuối.

Không nên trì hoãn kiểm tra một bất biến an toàn chỉ vì hệ thống bất đồng bộ. Nếu cấp chỗ trùng là điều bị cấm, cần kiểm tra trên nguồn có thẩm quyền ngay sau thao tác commit, không đợi báo cáo tổng hợp cập nhật.

## 12. Kiểm tra bất biến với sự kiện lặp và lỗi một phần

Sự kiện có thể được giao nhiều lần, xử lý dở dang hoặc retry sau khi một thành phần lỗi. Oracle cần xác minh các bất biến vẫn đúng qua những lần thử đó.

Ví dụ, với một giao dịch thanh toán:

- Cùng event ID chỉ tạo một giao dịch logic.
- Số tiền đã thu không tăng khi thông điệp được gửi lại.
- Đơn không chuyển qua lại giữa `PAID` và `PENDING_PAYMENT` do event cũ.
- Nếu cập nhật thanh toán thành công nhưng gửi thông báo thất bại, retry thông báo không thu tiền lần nữa.
- Nếu một transaction thất bại giữa chừng, hệ thống rollback hoặc chạy bù theo chính sách mà không để trạng thái lai.

Test nên tạo lỗi ở các điểm có rủi ro: trước commit, sau commit nhưng trước phát event, sau phát event nhưng trước ACK hoặc trong lúc gọi dịch vụ ngoài. Với mỗi điểm, xác định trạng thái có thể quan sát và bất biến phải giữ.

### Bất biến không có tác động trùng

Có thể diễn đạt một quy tắc idempotency như:

```text
Với cùng aggregate_id và idempotency_key:
  số tác động nghiệp vụ đã commit <= 1
  kết quả xử lý lại không tạo thêm giao dịch logic
```

Nếu cùng key nhưng payload khác, hợp đồng có thể yêu cầu từ chối xung đột. Đây là một test condition riêng; không nên coi mọi lần dùng lại key là một bản retry hợp lệ.

## 13. Kiểm thử sinh chuỗi hành động từ mô hình

Khi mô hình có nhiều trạng thái và sự kiện, có thể sinh chuỗi hành động để khám phá đường đi. Mỗi bước cần được kiểm tra bằng oracle trước khi tiếp tục.

Một quy trình điển hình:

1. Tạo mô hình và trạng thái ban đầu.
2. Chọn hành động hợp lệ từ trạng thái hiện tại.
3. Tính trạng thái dự đoán và các bất biến liên quan.
4. Thực hiện hành động trên SUT.
5. Quan sát và đánh giá kết quả.
6. Nếu đạt, cập nhật mô hình và tiếp tục.
7. Nếu sai, lưu chuỗi ngắn nhất có thể tái hiện lỗi.

Việc sinh hành động có thể ngẫu nhiên hoặc theo chiến lược bao phủ. Dù dùng cách nào, dữ liệu phải được kiểm soát và mỗi bước cần có ID để tái hiện.

### Chọn hành động theo mức bao phủ

- Bao phủ trạng thái: ưu tiên hành động đưa mô hình tới trạng thái chưa được thăm.
- Bao phủ chuyển đổi: ưu tiên chuyển đổi chưa được thực thi.
- Bao phủ cặp chuyển đổi: chọn chuỗi hai chuyển đổi liên tiếp chưa được kiểm tra.
- Bao phủ theo rủi ro: ưu tiên chuyển đổi liên quan tiền, quyền, dữ liệu hoặc tài nguyên.

Không cần sinh mọi chuỗi có thể. Số chuỗi có thể tăng rất nhanh khi có vòng lặp hoặc nhiều sự kiện. Cần giới hạn độ dài, số lần lặp và chọn tiêu chí bao phủ phù hợp.

### Giữ trạng thái mô hình đồng bộ với SUT

Nếu một hành động bị từ chối hoặc SUT xử lý bất đồng bộ, không được cập nhật mô hình như thể chuyển đổi đã thành công. Chỉ đồng bộ mô hình sau khi oracle xác nhận kết quả theo hợp đồng.

Khi trạng thái SUT không ánh xạ được sang mô hình, hãy dừng chuỗi hoặc đưa vào nhánh xử lý sai lệch. Không tự chọn trạng thái gần giống để tiếp tục, vì điều đó có thể che giấu lỗi đầu tiên và làm các kết quả sau mất ý nghĩa.

## 14. Thiết kế expected result từ trạng thái và bất biến

Expected result nên bao gồm những lớp kỳ vọng cần thiết cho mục tiêu kiểm thử:

- **Trạng thái:** trạng thái trừu tượng dự kiến sau hành động.
- **Phản hồi:** mã kết quả, thông báo hoặc nội dung theo hợp đồng.
- **Dữ liệu:** thuộc tính nghiệp vụ được tạo hoặc cập nhật.
- **Bất biến:** điều kiện phải tiếp tục đúng sau chuyển đổi.
- **Tác động phụ:** event, thông báo, giao dịch hoặc thay đổi tài nguyên.
- **Thời gian:** thời hạn xử lý, mốc hiệu lực hoặc điều kiện hội tụ.

Ví dụ với chuyển tiền:

```text
Tiền điều kiện:
  Tài khoản A có số dư 1.000.000 đồng.
  Tài khoản B có số dư 200.000 đồng.
  Hai tài khoản đang hoạt động.

Hành động:
  Chuyển 300.000 đồng từ A sang B.

Trạng thái / dữ liệu mong đợi:
  A có số dư 700.000 đồng.
  B có số dư 500.000 đồng.
  Giao dịch ở trạng thái đã ghi nhận.

Bất biến:
  Tổng số dư A và B không đổi nếu không có phí.
  Không có giao dịch logic trùng.
  Số dư không âm.
```

Nếu có phí, thuế hoặc tài khoản trung gian, bất biến tổng số dư phải được điều chỉnh theo quy tắc ghi sổ. Không nên áp dụng công thức “tổng không đổi” khi hệ thống có khoản phí được ghi nhận vào tài khoản khác.

### Expected result cho hành động bị từ chối

Khi hành động không hợp lệ, kết quả mong đợi có thể là:

- Phản hồi từ chối theo hợp đồng.
- Trạng thái nghiệp vụ không đổi.
- Các bất biến vẫn đúng.
- Không có tác động phụ bị cấm.
- Có audit hoặc log từ chối nếu yêu cầu quy định.

Không nên viết “không có gì thay đổi” nếu audit log hoặc bộ đếm retry được phép thay đổi. Hãy nêu rõ các thuộc tính nghiệp vụ phải giữ nguyên và dấu vết vận hành có thể được tạo.

## 15. Quản lý oracle, dữ liệu và độ độc lập

Oracle cần ổn định, có thể giải thích và có thể tái hiện. Một số thực hành hữu ích:

- Lưu phiên bản mô hình và phiên bản quy tắc nghiệp vụ.
- Gắn ID bất biến với yêu cầu nguồn.
- Lưu dữ liệu đầu vào, trạng thái ban đầu và chuỗi hành động.
- Ghi rõ nguồn quan sát và thời điểm đọc.
- Dùng fixture hoặc clock kiểm soát được cho trạng thái phụ thuộc thời gian.
- Không dùng dữ liệu thực nhạy cảm nếu không cần thiết.
- Tách logic oracle khỏi code triển khai có nguy cơ chứa cùng lỗi.
- Ghi lại mọi giả định và ngoại lệ được chấp nhận.

Nếu oracle dựa vào một bảng kết quả chuẩn, bảng đó cần có nguồn và người phê duyệt. Nếu oracle dựa vào mô hình tính toán, cần có test riêng cho chính mô hình và ví dụ đối chiếu độc lập.

### Xử lý sai lệch giữa mô hình và SUT

Khi oracle phát hiện sai lệch, không nên lập tức kết luận SUT sai. Có thể xảy ra:

1. SUT vi phạm yêu cầu.
2. Mô hình diễn giải sai yêu cầu.
3. Dữ liệu tiền điều kiện không đúng.
4. Điểm quan sát chưa phải nguồn có thẩm quyền hoặc chưa hội tụ.
5. Môi trường hoặc phụ thuộc ngoài trả kết quả khác dự kiến.
6. Oracle có lỗi trong cách ánh xạ hoặc tính toán.

Hãy lưu bằng chứng, kiểm tra trạng thái trước, đối chiếu quy tắc nguồn và xác minh oracle độc lập. Nếu mô hình sai, cập nhật mô hình theo quyết định được phê duyệt và chạy lại các test liên quan; không chỉnh expected result chỉ để test đạt.

## 16. Sai lầm thường gặp

- **Chỉ so sánh trường trạng thái:** bỏ sót bất biến về tiền, tài nguyên hoặc quan hệ giữa nhiều đối tượng.
- **Định nghĩa bất biến quá chung:** không thể chuyển thành điều kiện kiểm tra.
- **Không xác định phạm vi bất biến:** kiểm tra ở thời điểm chưa commit hoặc trên bản sao chưa hội tụ.
- **Dùng mô hình và oracle có cùng lỗi:** test đạt dù mô hình sai.
- **So sánh toàn bộ cấu trúc nội bộ:** test dễ hỏng do thay đổi triển khai không ảnh hưởng hành vi.
- **Không kiểm tra sau từng chuyển đổi:** lỗi trung gian bị che lấp bởi hành động sau.
- **Nhầm safety với liveness:** kiểm tra không xảy ra điều xấu nhưng không xác nhận hệ thống tiến tới kết quả cần thiết.
- **Chờ bất đồng bộ không có timeout:** test có thể treo hoặc bỏ qua độ trễ vượt SLA.
- **Đánh giá bất biến trên dữ liệu chưa nhất quán:** tạo kết quả sai do đọc giữa transaction.
- **Bỏ qua sự kiện lặp và lỗi một phần:** có thể phát sinh tác động trùng hoặc trạng thái lai.
- **Không lưu chuỗi hành động:** lỗi từ model-based testing khó tái hiện.
- **Tự sửa oracle khi test thất bại:** che giấu sai lệch thay vì điều tra nguyên nhân.

## 17. Quy trình xây oracle từ trạng thái và bất biến

1. **Xác định mục tiêu và yêu cầu nguồn.** Nêu rõ hành vi hoặc rủi ro cần kiểm chứng.
2. **Xây mô hình trạng thái.** Liệt kê trạng thái, sự kiện, guard và chuyển đổi được phép.
3. **Xác định trạng thái quan sát.** Chọn nguồn sự thật và ánh xạ dữ liệu SUT sang trạng thái mô hình.
4. **Liệt kê bất biến.** Ghi điều kiện an toàn, quan hệ dữ liệu và thuộc tính tiến triển có liên quan.
5. **Làm rõ phạm vi và thời điểm.** Xác định bất biến đúng ngay sau commit hay sau khi hội tụ; ghi timeout nếu bất đồng bộ.
6. **Xây expected result.** Kết hợp trạng thái dự kiến, phản hồi, dữ liệu, tác động phụ và bất biến.
7. **Kiểm tra tính độc lập của oracle.** Đối chiếu mô hình với yêu cầu, ví dụ chuẩn hoặc cách tính độc lập.
8. **Tạo test case và chuỗi hành động.** Chuẩn bị trạng thái ban đầu, thực hiện sự kiện và kiểm tra sau từng bước.
9. **Bổ sung trường hợp âm và lỗi.** Kiểm tra guard sai, sự kiện lặp, retry, lỗi một phần và trạng thái không hợp lệ.
10. **Lưu bằng chứng.** Ghi ID đối tượng, event/correlation ID, trạng thái trước/sau, dữ liệu và nguồn quan sát.
11. **Đánh giá sai lệch.** Phân biệt lỗi SUT, lỗi mô hình, dữ liệu, oracle hoặc môi trường.
12. **Duy trì truy vết.** Cập nhật mô hình, bất biến và test khi quy tắc hoặc hợp đồng thay đổi.

### Mẫu đặc tả bất biến

| Trường | Nội dung cần ghi |
|---|---|
| Invariant ID | Mã ổn định của bất biến |
| Yêu cầu nguồn | Quy tắc hoặc tiêu chí chấp nhận |
| Chủ thể/phạm vi | Đối tượng, nhóm đối tượng hoặc chuỗi sự kiện |
| Điều kiện | Biểu thức có thể kiểm tra |
| Loại | Trạng thái, chuyển đổi, safety hoặc liveness |
| Ngoại lệ | Điều kiện được phép hoặc giới hạn áp dụng |
| Nguồn quan sát | API, ledger, event log hoặc nguồn có thẩm quyền |
| Thời điểm | Trước, sau commit, sau hội tụ hoặc cuối chuỗi |
| Test case | Các ID kiểm tra bất biến |
| Bằng chứng | Dữ liệu và kết quả cần lưu |

### Mẫu oracle cho một chuyển đổi

| Trường | Nội dung cần ghi |
|---|---|
| Model state trước | Trạng thái trừu tượng trước hành động |
| SUT observation trước | Giá trị thực tế xác nhận tiền điều kiện |
| Event/command | Hành động và payload |
| Guard | Điều kiện cho phép chuyển đổi |
| Model state sau | Trạng thái dự đoán |
| Expected response | Phản hồi theo hợp đồng |
| Invariants | Danh sách bất biến phải đúng |
| Side effects | Event, dữ liệu và tác động tài nguyên |
| Observation deadline | Thời hạn để trạng thái xuất hiện |
| Evidence | Snapshot, ID, log và kết quả assertion |

## 18. Tự rà soát trước khi chấp nhận oracle

Trước khi dùng oracle để đánh giá SUT, hãy xác nhận:

- Mô hình được xây từ yêu cầu hoặc quy tắc đã được xác nhận.
- Trạng thái mô hình có ánh xạ rõ sang trạng thái quan sát được.
- Nguồn sự thật được xác định cho từng thuộc tính.
- Bất biến có phạm vi, điều kiện và thời điểm đánh giá cụ thể.
- Các quan hệ giữa nhiều đối tượng được kiểm tra khi cần.
- Safety và liveness được phân biệt.
- Expected result bao gồm trạng thái, dữ liệu, phản hồi và tác động phụ phù hợp.
- Oracle có nguồn độc lập hoặc ví dụ chuẩn để tránh tự xác nhận mô hình sai.
- Xử lý bất đồng bộ có điều kiện hội tụ và timeout rõ ràng.
- Test kiểm tra các bất biến quan trọng sau từng chuyển đổi có liên quan.
- Chuỗi hành động, dữ liệu và bằng chứng đủ để tái hiện lỗi.
- Sai lệch được điều tra thay vì tự sửa kỳ vọng để làm test đạt.

Oracle dựa trên trạng thái cho biết hệ thống đang ở đâu sau một hành động; bất biến cho biết những điều kiện nào không được vi phạm trong suốt quá trình. Kết hợp hai nguồn này với oracle chuỗi sự kiện và thuộc tính tiến triển giúp kiểm thử theo mô hình đánh giá cả chuyển đổi riêng lẻ lẫn tính nhất quán của toàn bộ hành trình. Khi mô hình, nguồn quan sát và bất biến được định nghĩa rõ, test case có thể phát hiện lỗi sâu hơn và cung cấp bằng chứng truy vết đáng tin cậy.
