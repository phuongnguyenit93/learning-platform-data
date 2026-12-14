# Phân biệt sai sót của con người (error), khiếm khuyết (defect) và hành vi sai (failure)

Trong một hệ thống đặt hàng, khách hàng thanh toán 747.000 đồng trong khi theo quy tắc đã thống nhất, số tiền phải trả là 750.000 đồng. Một người có thể gọi hiện tượng này là “bug”, người khác gọi là “lỗi tính tiền”, còn nhóm phát triển cần biết chính xác **điều gì đã sai, sai ở đâu và vì sao sai lệch xuất hiện**. Phân biệt **error**, **defect** và **failure** giúp nhóm xác định nguyên nhân, thiết kế phép kiểm thử hiệu quả, báo cáo sự cố rõ ràng và ngăn lỗi tái diễn.

Bài học thuộc chương **Sai sót và khiếm khuyết** của mô-đun nền tảng kiểm thử phần mềm. Trọng tâm là chuỗi hình thành và biểu hiện của lỗi. Từ ví dụ xuyên suốt, người học liên hệ chuỗi này với kiểm thử tĩnh/động, thiết kế test case, dữ liệu và môi trường, báo cáo defect và ưu tiên kiểm thử dựa trên rủi ro.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **error**, **defect** và **failure**, nhận diện đúng đối tượng của từng thuật ngữ.
2. Giải thích vì sao một error có thể tạo defect, nhưng defect không nhất thiết gây failure trong mọi lần chạy.
3. Chỉ ra điều kiện kích hoạt, khả năng lan truyền và các tình huống che khuất biểu hiện sai.
4. Phân tích ví dụ nghiệp vụ từ sai sót của con người đến khuyết tật trong sản phẩm và kết quả thực tế sai.
5. Chọn cách tìm defect bằng review/kiểm thử tĩnh và cách phát hiện failure bằng kiểm thử động.
6. Ghi nhận một failure thành báo cáo lỗi có thể tái hiện, hỗ trợ tìm nguyên nhân, sửa lỗi và kiểm thử hồi quy.

## 2. Ba khái niệm cần phân biệt

### 2.1. Error – sai sót của con người

**Error** là hành động, quyết định hoặc sự bỏ sót của con người dẫn đến kết quả không đúng. Trong phát triển phần mềm, error có thể xuất hiện khi người phân tích yêu cầu, thiết kế giải pháp, lập trình, cấu hình hệ thống, viết tài liệu, chuẩn bị test case hoặc vận hành.

Ví dụ:

- Business Analyst hiểu nhầm rằng giảm giá được tính trên cả phí vận chuyển.
- Lập trình viên đọc nhầm **lớn hơn hoặc bằng** thành **lớn hơn**, làm sai điều kiện biên.
- Người cấu hình nhập nhầm múi giờ hoặc biến môi trường.
- Người kiểm thử xác định sai kết quả mong đợi, khiến test case hợp lệ bị đánh rớt hoặc kết quả sai lại được chấp nhận.

Điểm nhận diện: **chủ thể là con người và hành động/nhận định của họ**. Error có thể xuất phát từ thiếu thông tin, hiểu nhầm, thao tác nhầm, yêu cầu mơ hồ, áp lực thời gian hoặc thiếu bước kiểm tra. Tìm nguyên nhân nhằm cải thiện hệ thống làm việc; không nên dừng ở kết luận “do người làm bất cẩn”.

> Trong ngữ cảnh lập trình, từ **error** còn xuất hiện trong tên thông báo như **SyntaxError**, **HTTP 500 Internal Server Error** hoặc “error log”. Những tên này không nhất thiết mang nghĩa **sai sót của con người** như thuật ngữ error trong nền tảng kiểm thử. Luôn xem xét ngữ cảnh sử dụng.

### 2.2. Defect – khiếm khuyết trong sản phẩm công việc

**Defect** là một điểm không phù hợp hoặc thiếu sót trong một **sản phẩm công việc** (work product), có khả năng khiến sản phẩm không đáp ứng yêu cầu hoặc hoạt động sai khi gặp điều kiện thích hợp. Trong giao tiếp kỹ thuật, defect thường được gọi là **bug** hoặc **fault**; cách dùng cụ thể có thể khác nhau theo tổ chức và tài liệu.

Defect không chỉ nằm trong mã nguồn:

- **Yêu cầu:** đặc tả thiếu quy tắc xử lý mã giảm giá hết hạn hoặc chứa hai quy tắc mâu thuẫn.
- **Thiết kế:** thiếu cơ chế chống ghi trùng giao dịch khi nhận lại thông báo thanh toán.
- **Mã nguồn:** áp dụng phép tính giảm giá cho sai cơ sở tính.
- **Cấu hình:** sử dụng địa chỉ dịch vụ hoặc giá trị timeout không đúng với môi trường triển khai.
- **Test artifact:** test case chứa expected result sai; script tự động kiểm tra nhầm trường dữ liệu.

Điểm nhận diện: **defect tồn tại trong một đầu ra hoặc hiện vật cụ thể** (tài liệu, mã, cấu hình, dữ liệu, script...). Nó có thể được phát hiện bằng review/kiểm thử tĩnh trước khi chạy phần mềm, hoặc được suy ra từ một failure khi kiểm thử động.

Không phải mọi cải tiến mong muốn đều là defect: muốn bổ sung tính năng mới chưa từng được yêu cầu có thể là yêu cầu thay đổi (change request). Phải đối chiếu với yêu cầu, hợp đồng, tiêu chí chất lượng và nhu cầu sử dụng đã thống nhất trước khi kết luận.

### 2.3. Failure – hành vi sai khi hoạt động

**Failure** là sự kiện mà thành phần hoặc hệ thống **không thực hiện đúng chức năng, hành vi hoặc mức chất lượng được yêu cầu trong điều kiện hoạt động cụ thể**. Dấu hiệu thường là kết quả thực tế khác kết quả mong đợi, mất chức năng, không bảo đảm ràng buộc hoặc không đạt ngưỡng chất lượng.

Ví dụ:

- Hệ thống tính tiền thấp hơn số tiền đúng theo quy tắc nghiệp vụ.
- Đơn hàng được ghi nhận hai lần sau khi khách hàng bấm thanh toán một lần nhưng mạng gửi lại yêu cầu.
- Ứng dụng trả lỗi thay vì xử lý một đầu vào hợp lệ.
- Một người dùng không đủ quyền vẫn đọc được dữ liệu cần bảo vệ.
- Yêu cầu hợp lệ mất 12 giây, vượt ngưỡng phản hồi 2 giây trong điều kiện tải đã xác định.

Điểm nhận diện: **failure là biểu hiện sai khi hệ thống vận hành hoặc được thực thi**; biểu hiện đó có thể quan sát qua giao diện, API, trạng thái dữ liệu, log, phép đo hiệu năng hoặc kết quả bảo mật. Failure **không đồng nghĩa với crash**: chương trình vẫn chạy và trả HTTP 200 nhưng số tiền trả về sai cũng là failure.

Một hệ thống có thể gặp failure do defect trong phần mềm, cấu hình, tích hợp, tương tác giữa nhiều thành phần hoặc yếu tố vận hành. Không được mặc định rằng cứ quan sát được failure là đã biết chính xác defect nằm trong mã nguồn ứng dụng.

### 2.4. So sánh nhanh

| Tiêu chí | Error | Defect | Failure |
|---|---|---|---|
| Bản chất | Sai sót trong hành động, phán đoán hoặc sự bỏ sót của con người | Thiếu sót/điểm không phù hợp trong sản phẩm công việc | Sự kiện hệ thống vận hành sai so với yêu cầu/kỳ vọng được xác định |
| “Ở đâu?” | Trong quá trình con người thực hiện công việc | Trong tài liệu, thiết kế, mã, cấu hình, test artifact... | Trong hành vi, đầu ra hoặc thuộc tính quan sát được khi chạy |
| “Khi nào?” | Có thể xảy ra ở bất kỳ giai đoạn nào | Có thể tồn tại từ khi hiện vật được tạo và trước lúc thực thi | Xuất hiện khi gặp điều kiện kích hoạt lúc vận hành/kiểm thử động |
| Ví dụ thanh toán | Người lập trình hiểu nhầm cơ sở tính giảm giá | Công thức trong mã lấy cả phí vận chuyển để giảm | Thanh toán 747.000đ thay vì 750.000đ |
| Cách phát hiện điển hình | Trao đổi, review quyết định, phân tích nguyên nhân | Review, phân tích tĩnh, kiểm tra tài liệu/mã hoặc truy tìm từ failure | Chạy thử, quan sát, đo lường, giám sát hành vi thực tế |
| Hướng xử lý | Làm rõ hiểu nhầm và nguyên nhân hệ thống | Sửa đầu ra bị khiếm khuyết, review ảnh hưởng | Khống chế tác động, tái hiện, thu thập bằng chứng và tìm nguyên nhân |

Ghi nhớ bằng ba câu hỏi: **Ai đã làm/hiểu sai?** → Error. **Trong sản phẩm công việc có điểm gì sai?** → Defect. **Khi chạy đã xuất hiện hành vi sai nào?** → Failure.

## 3. Mối quan hệ nhân quả: từ error đến failure

Một chuỗi thường gặp:

~~~text
Người thực hiện hiểu nhầm hoặc thao tác sai
                  |
                  v
               ERROR
                  |
       Tạo ra/sót khiếm khuyết
                  v
               DEFECT
                  |
       Gặp điều kiện kích hoạt
                  v
     Trạng thái hoặc kết quả sai
                  |
     Lan truyền tới điểm quan sát
                  v
               FAILURE
~~~

Sơ đồ giúp hình dung một **con đường có thể xảy ra**, không phải định luật “một error luôn tạo một defect và một defect luôn tạo một failure”.

### 3.1. Error không phải lúc nào cũng tạo defect

Ví dụ, lập trình viên ban đầu hiểu nhầm một quy tắc, nhưng được người cùng nhóm chỉ ra trong lúc trao đổi và sửa cách hiểu trước khi tạo mã hoặc tài liệu. Đã có **error trong suy nghĩ/hành động**, nhưng không nhất thiết để lại **defect trong hiện vật cuối cùng**.

Một thay đổi sai bị review phát hiện và sửa trước khi hợp nhất vẫn từng tạo defect trong bản nháp; điều này không có nghĩa defect đã lọt vào bản build phát hành.

### 3.2. Defect có thể tồn tại nhưng chưa gây failure

Một khiếm khuyết có thể **tiềm ẩn** (latent) vì:

- Chưa có dữ liệu hoặc điều kiện khiến nhánh mã bị lỗi chạy tới.
- Chức năng chưa được người dùng sử dụng.
- Nhánh sai có chạy nhưng một cơ chế kiểm soát khác ngăn hậu quả lan tới đầu ra quan sát được.
- Hai sai lệch tình cờ bù trừ cho nhau trong bộ dữ liệu đang xét.
- Mức sai chưa vượt qua ngưỡng chất lượng được quan sát hoặc đo lường.

Ví dụ, công thức giảm giá đặt sai cơ sở tính nhưng với **phí vận chuyển bằng 0**, kết quả vẫn đúng. Defect **vẫn tồn tại**; chỉ là lần chạy này chưa bộc lộ failure.

### 3.3. Điều kiện kích hoạt, trạng thái sai và biểu hiện sai

Trong phân tích chi tiết, có thể phân biệt:

1. **Điều kiện kích hoạt (trigger):** đầu vào, trạng thái, thời gian, môi trường hoặc chuỗi tương tác khiến defect phát tác.
2. **Trạng thái nội bộ sai (erroneous state):** một giá trị/trạng thái trung gian đã khác điều đúng, ví dụ biến **discount** mang giá trị 83.000đ thay vì 80.000đ.
3. **Failure:** sai lệch lan đến hành vi hoặc mức dịch vụ phải đáp ứng, ví dụ API trả tổng tiền 747.000đ thay vì 750.000đ.

Nếu biến tính nhầm bị tính lại đúng trước khi trả kết quả, sai lệch nội bộ có thể không trở thành failure tại ranh giới quan sát. Một test có thể kiểm tra trạng thái trung gian; test ở cấp API hoặc giao diện thường cần chọn thêm những điều kiện làm failure bộc lộ ở ranh giới được kiểm tra.

### 3.4. Một–nhiều và nhiều–một

- **Một error → nhiều defect:** hiểu sai cách xử lý múi giờ có thể làm sai đặc tả, mã nguồn và bộ test.
- **Nhiều error → một defect:** yêu cầu mơ hồ không được làm rõ và code review bỏ sót có thể cùng góp phần để một phép tính sai tồn tại.
- **Một defect → nhiều failure:** một lỗi xử lý giá trị rỗng có thể làm trang thanh toán bị lỗi, đơn hàng không được tạo và thông báo trả về không phù hợp.
- **Nhiều defect → một failure:** một yêu cầu tính phí không rõ và một chỗ ánh xạ dữ liệu sai cùng dẫn đến tổng tiền không chính xác.

Vì vậy, một failure quan sát được **không đủ để kết luận nguyên nhân gốc**. Cần có bằng chứng từ tái hiện, phân tích mã/thiết kế, cấu hình, dữ liệu và lịch sử thay đổi.

## 4. Ví dụ xuyên suốt: sai lệch khi áp dụng mã giảm giá

Giả sử sàn thương mại điện tử có mã **SAVE10** hợp lệ với các yêu cầu:

1. Giảm **10% của tiền hàng**, không tính trên phí vận chuyển.
2. Mức giảm tối đa **100.000 đồng**.
3. Tiền sử dụng đơn vị **đồng nguyên**, phần thập phân của khoản giảm được **làm tròn xuống**.
4. Với mã hợp lệ, số phải trả bằng **tiền hàng − tiền giảm + phí vận chuyển**.
5. Không xét các loại thuế/phí khác trong ví dụ để giữ phép tính tập trung.

Công thức mong đợi:

~~~text
giam_gia = min(floor(tien_hang * 10 / 100), 100000)
phai_tra = tien_hang - giam_gia + phi_van_chuyen
~~~

### 4.1. Bước 1: con người mắc error

Một lập trình viên đọc nhanh đặc tả và hiểu nhầm “giảm 10% giá trị đơn hàng” là giảm trên **tiền hàng cộng phí vận chuyển**. Người này đưa ra quyết định tính sai cơ sở giảm giá. Đó là **error**.

Nguyên nhân sâu hơn có thể là ví dụ nghiệp vụ chỉ dùng phí vận chuyển bằng 0, cụm từ “giá trị đơn hàng” mơ hồ hoặc nhóm không review trường hợp có phí. Chưa thể chọn một nguyên nhân nếu chưa điều tra.

### 4.2. Bước 2: mã nguồn chứa defect

Đoạn Python minh họa phép tính bị sai:

~~~python
def tinh_tien_bi_loi(tien_hang: int, phi_van_chuyen: int) -> int:
    # SAI: cộng phí vận chuyển vào cơ sở tính giảm giá.
    giam_gia = min((tien_hang + phi_van_chuyen) * 10 // 100, 100_000)
    return tien_hang - giam_gia + phi_van_chuyen
~~~

Khi quy tắc đã duyệt yêu cầu giảm **chỉ trên tiền hàng**, biểu thức **(tien_hang + phi_van_chuyen)** trong công thức tính giảm là **defect**. Dù chưa chạy chương trình, reviewer hiểu nghiệp vụ vẫn có thể phát hiện defect đó bằng cách đọc và đối chiếu mã với yêu cầu.

### 4.3. Bước 3: chạy với dữ liệu kích hoạt failure

Với tiền hàng 800.000đ và phí vận chuyển 30.000đ:

| Bước | Theo yêu cầu | Theo mã có defect |
|---|---:|---:|
| Cơ sở tính giảm | 800.000đ | 830.000đ |
| Khoản giảm 10% | 80.000đ | 83.000đ |
| Phí vận chuyển cộng sau giảm | 30.000đ | 30.000đ |
| **Số tiền phải trả** | **750.000đ** | **747.000đ** |

**Failure** xảy ra khi ứng dụng thực tế trả hoặc ghi nhận số tiền 747.000đ cho giao dịch này. Sai lệch là **−3.000đ** so với yêu cầu (giảm nhiều hơn mức được phép). Nếu chỉ thấy ảnh chụp màn hình số tiền sai, nhóm mới xác định được **triệu chứng**; phải kiểm tra mã và dữ liệu để xác định defect cụ thể.

### 4.4. Vì sao một số ca thử vẫn pass?

Cùng một defect có thể tạo kết quả đúng ở một số đầu vào:

| Ca thử | Tiền hàng | Phí vận chuyển | Kết quả đúng | Kết quả mã sai | Nhận xét |
|---|---:|---:|---:|---:|---|
| T01 | 800.000đ | 0đ | 720.000đ | 720.000đ | Pass dù mã có defect: phí bằng 0 |
| T02 | 800.000đ | 30.000đ | 750.000đ | 747.000đ | **Fail**: kích hoạt sai cơ sở tính |
| T03 | 1.500.000đ | 30.000đ | 1.430.000đ | 1.430.000đ | Pass dù mã có defect: cả hai đều chạm trần 100.000đ |
| T04 | 999.999đ | 1đ | 900.001đ | 900.000đ | **Fail**: trường hợp sát biên và làm tròn |

Tính T04: **floor(999.999 × 10%) = 99.999đ**, nên tiền đúng là **999.999 − 99.999 + 1 = 900.001đ**. Mã sai lại tính 10% trên 1.000.000đ, giảm 100.000đ và trả 900.000đ.

**Bài học:** chạy nhiều lần với dữ liệu không kích hoạt defect có thể khiến mọi test pass. Cần hiểu **cơ chế sai** và chọn dữ liệu phân biệt được cách tính đúng với cách tính sai, không chỉ tăng số lượng test.

### 4.5. Sửa defect và bổ sung kiểm thử hồi quy

Một cách sửa phép tính minh họa:

~~~python
def tinh_tien_dung(tien_hang: int, phi_van_chuyen: int) -> int:
    # Quy ước: đầu vào không âm, mã SAVE10 đã được xác minh hợp lệ.
    giam_gia = min(tien_hang * 10 // 100, 100_000)
    return tien_hang - giam_gia + phi_van_chuyen


def test_phi_van_chuyen_khong_bi_giam_gia():
    assert tinh_tien_dung(800_000, 30_000) == 750_000


def test_tai_ranh_gioi_va_lam_tron():
    assert tinh_tien_dung(999_999, 1) == 900_001


def test_gioi_han_giam_toi_da():
    assert tinh_tien_dung(1_500_000, 30_000) == 1_430_000


def test_phi_van_chuyen_bang_khong():
    assert tinh_tien_dung(800_000, 0) == 720_000
~~~

Các phép kiểm tra này là **ví dụ unit test của công thức**, chưa thay thế kiểm thử toàn bộ luồng thanh toán, xác minh mã còn hiệu lực, dữ liệu từ dịch vụ vận chuyển, làm tròn ở các thành phần khác hoặc lưu số tiền xuống cơ sở dữ liệu. Cần bảo đảm **kết quả mong đợi được tính độc lập từ yêu cầu**, không sao chép kết quả do chính hàm đang kiểm thử tạo ra.

Sau sửa lỗi, nên chạy lại ca từng thất bại (**confirmation testing/re-testing**) và các ca có thể bị ảnh hưởng (**regression testing**). Hai hoạt động này liên quan nhưng không đồng nhất: kiểm thử xác nhận kiểm tra lỗi đã được sửa, kiểm thử hồi quy kiểm tra thay đổi có làm hỏng hành vi vốn đúng hay không.

## 5. Ví dụ bổ sung: cùng khái niệm, nhiều điểm phát sinh

### 5.1. Đặc tả mơ hồ về thời điểm hết hạn

Giả sử tài liệu yêu cầu ghi “mã hết hạn ngày 31/12” nhưng không nói múi giờ hoặc ranh giới có bao gồm 23:59:59 hay không.

- **Error có thể xảy ra:** người viết yêu cầu bỏ sót quy ước thời gian; người triển khai tự giả định múi giờ.
- **Defect có thể tồn tại:** đặc tả thiếu điều kiện quyết định tính hợp lệ của mã; cấu hình hoặc mã triển khai dùng múi giờ không đúng sau khi yêu cầu được làm rõ.
- **Failure có thể xảy ra:** một khách hàng có mã còn hiệu lực theo quy tắc nghiệp vụ bị từ chối ở thời điểm cụ thể.

Việc đánh giá có phải failure hay không **phụ thuộc quy tắc mong đợi đã được xác nhận**. Nếu chưa chốt quy tắc, hãy ghi rõ **vấn đề yêu cầu cần làm rõ**, không tùy tiện tuyên bố hành vi đang quan sát là bug.

### 5.2. Thanh toán bị xử lý trùng

Một dịch vụ nhận thông báo “đã thanh toán” qua mạng. Vì thông báo có thể được gửi lại, xử lý phải bảo đảm cùng một giao dịch chỉ được ghi nhận một lần.

- **Error:** nhóm thiết kế giả định rằng mỗi thông báo chỉ được gửi một lần.
- **Defect:** thiếu kiểm soát idempotency bằng định danh giao dịch hoặc thiếu bảo vệ cập nhật đồng thời trong thiết kế/triển khai.
- **Trigger:** hai thông báo cùng định danh tới gần như đồng thời, hoặc có retry khi mất phản hồi.
- **Failure:** đơn hàng được ghi nhận thanh toán hai lần hoặc điểm thưởng bị cộng hai lần.

Ca thử tuần tự có thể không lộ ra race condition; cần thêm ca thử **lặp, retry và đồng thời**. Đầu ra chính phải kiểm tra là **trạng thái bền vững** (ví dụ số bản ghi giao dịch, tổng điểm) chứ không chỉ HTTP status của hai yêu cầu.

### 5.3. Lỗi nằm trong test case

Người kiểm thử ghi expected result 747.000đ thay vì 750.000đ trong bộ test của tình huống giảm giá.

- Sai sót khi tính hoặc chép đáp án là **error của người kiểm thử**.
- Expected result sai trong test case là **defect của test artifact**.
- Khi script chạy, test có thể **pass sai** dù sản phẩm trả tiền sai; hoặc **fail sai** khi sản phẩm thực tế đúng.

Kết quả test sai không tự xác định sản phẩm có defect. Phải điều tra cả **test oracle**, dữ liệu, script và môi trường. “Test pass” và “sản phẩm đúng” là hai phát biểu khác nhau.

### 5.4. Lỗi có biểu hiện ở môi trường nhưng nguyên nhân chưa rõ

Trong môi trường kiểm thử, một API trả 503 khi hệ thống phụ thuộc hết kết nối. Đây là một **failure về tính sẵn sàng tại thời điểm quan sát** nếu tình huống nằm trong điều kiện mà dịch vụ phải đáp ứng. Nguyên nhân có thể là cấu hình, giới hạn tài nguyên, hỏng dịch vụ phụ thuộc hoặc cơ chế phục hồi trong ứng dụng. Không nên chỉ nhìn HTTP 503 rồi kết luận “lập trình viên viết sai mã API”.

Ngược lại, nếu nhóm cố tình kiểm thử hệ thống khi ngắt dịch vụ phụ thuộc, **HTTP 503 có thể là hành vi được thiết kế và chấp nhận**; khi đó cần đối chiếu yêu cầu về fallback, retry và thông báo trước khi gán nhãn failure.

## 6. Phát hiện defect sớm và khiến failure có thể quan sát

### 6.1. Kiểm thử tĩnh: tìm defect mà chưa cần chạy phần mềm

**Static testing** đánh giá các sản phẩm công việc mà không cần thực thi chương trình. Chẳng hạn:

- Review đặc tả: thiếu quy tắc làm tròn, yêu cầu trái nhau, thiếu xử lý trường hợp hết hạn.
- Review thiết kế: chưa có xử lý timeout, retry, quyền truy cập hoặc tính nhất quán dữ liệu.
- Review mã: điều kiện ranh giới sai, sử dụng sai biến, thiếu xử lý null hoặc dùng đơn vị tiền tệ không nhất quán.
- Phân tích tĩnh: cảnh báo một số loại khuyết tật cấu trúc, kiểu dữ liệu, đường đi mã hoặc nguy cơ bảo mật.

Khi reviewer tìm thấy biểu thức tính giảm trên cả phí vận chuyển, họ đã tìm được **defect** mà **không cần tạo failure** trên môi trường chạy. Ưu điểm là phát hiện sớm, trước khi lỗi lan sang tích hợp, dữ liệu và người dùng.

Review không bảo đảm tìm ra mọi defect; công cụ phân tích tĩnh cũng có thể đưa ra cảnh báo không phù hợp trong một ngữ cảnh cụ thể. Cần xác nhận bằng yêu cầu và bằng chứng.

### 6.2. Kiểm thử động: chọn điều kiện kích hoạt, xác định oracle

**Dynamic testing** thực thi phần mềm và quan sát kết quả. Một ca thử hiệu quả thường có:

1. **Đối tượng và phiên bản:** thành phần/build hoặc luồng nghiệp vụ nào được kiểm tra.
2. **Tiền điều kiện:** trạng thái dữ liệu, quyền, cấu hình và các dịch vụ liên quan.
3. **Đầu vào và thao tác:** giá trị cụ thể, thứ tự, thời điểm hoặc số lần lặp.
4. **Test oracle:** nguồn đáng tin cậy để xác định kết quả mong đợi.
5. **Kết quả thực tế và bằng chứng:** số liệu, log, response, bản ghi hoặc ảnh chụp.
6. **Điều kiện dọn dẹp:** dữ liệu nào cần khôi phục để ca thử có thể chạy lại.

Với ví dụ giảm giá, một oracle hợp lệ là công thức nghiệp vụ đã duyệt, tính độc lập với code. Ca thử với phí vận chuyển 30.000đ giúp lộ failure, còn ca thử phí 0đ không phân biệt được công thức đúng và sai.

### 6.3. Thiết kế dữ liệu để phân biệt cách triển khai đúng/sai

| Kỹ thuật | Áp dụng cho ví dụ | Defect/failure có thể bộc lộ |
|---|---|---|
| Phân lớp tương đương | Phí bằng 0 và phí dương; mã hợp lệ và hết hạn | Tính giảm nhầm phí, không kiểm tra hiệu lực |
| Giá trị biên | Tiền hàng sát ngưỡng được giảm tối đa; khoản giảm có phần thập phân | Sai toán tử biên, sai thứ tự làm tròn |
| Bảng quyết định | Kết hợp hiệu lực mã, trần giảm và phí vận chuyển | Thiếu nhánh nghiệp vụ, xử lý không đầy đủ tổ hợp điều kiện |
| Chuyển trạng thái | Mã chưa áp dụng → áp dụng → bị gỡ/hết hiệu lực | Cập nhật tổng tiền sai hoặc áp dụng hai lần |
| Kiểm thử tích hợp | UI/API ↔ dịch vụ giá ↔ đơn hàng ↔ thanh toán | Các thành phần hiểu khác nhau về khoản giảm hoặc số tiền |
| Kiểm thử đồng thời/retry | Gửi hai yêu cầu áp mã/ghi giao dịch | Lỗi tranh chấp dữ liệu, tính lặp thiếu an toàn |
| Kiểm thử phi chức năng | Đặt tải, cấu hình lỗi mạng, thay đổi quyền | Vi phạm mục tiêu hiệu năng, độ tin cậy và bảo mật |

Không có phương pháp nào tự chứng minh phần mềm không có defect. Chọn kỹ thuật dựa trên **rủi ro, cấu trúc logic, dữ liệu thực tế và hậu quả khi hệ thống sai**.

### 6.4. Phân biệt failure, kết quả fail và defect report

- **Failure:** hành vi sai của đối tượng kiểm thử trong điều kiện cụ thể.
- **Test failed:** phép kiểm thử báo không đạt. Nguyên nhân **có thể** là failure sản phẩm, nhưng cũng có thể là expected result sai, dữ liệu lỗi, script hỏng hoặc môi trường không phù hợp.
- **Defect report:** hồ sơ ghi lại vấn đề, bằng chứng và thông tin để nhóm phân loại, tái hiện, phân tích và xử lý.

Ví dụ, một automated test dừng vì chính test script gọi sai tên hàm có thể được đánh dấu **failed** trong công cụ CI. Điều đó không chứng minh hành vi sản phẩm đang kiểm tra đã failure; phải kiểm tra test artifact và log để phân loại đúng.

## 7. Từ failure quan sát được đến báo cáo defect hữu ích

Khi một phép kiểm thử cho ra kết quả bất thường, mục tiêu đầu tiên là **thu thập sự thật có thể tái hiện**:

1. **Xác nhận oracle:** expected result dựa trên quy tắc hoặc tiêu chí nào? Có người chịu trách nhiệm xác nhận không?
2. **Đóng băng bối cảnh:** phiên bản build, môi trường, cấu hình, thời điểm, dữ liệu và trạng thái trước thao tác.
3. **Tái hiện tối thiểu:** tìm chuỗi bước ngắn nhất tạo cùng sai lệch; ghi rõ tính ổn định của hiện tượng.
4. **Đo chênh lệch:** mô tả expected và actual bằng con số/trạng thái cụ thể; đính kèm bằng chứng phù hợp.
5. **Đánh giá tác động:** ảnh hưởng đến bao nhiêu người, dữ liệu, tiền, bảo mật hoặc tính sẵn sàng? Có cách giảm thiểu tức thời không?
6. **Phân tích nguyên nhân:** đối chiếu mã, thiết kế, yêu cầu, test và môi trường; chưa đủ chứng cứ thì ghi **nghi vấn**, không khẳng định.
7. **Sửa, xác nhận và hồi quy:** lưu liên kết thay đổi, kiểm thử lại failure đã thấy và vùng có nguy cơ bị ảnh hưởng.

### 7.1. Mẫu báo cáo lỗi: tính sai tiền khi có phí vận chuyển

| Trường | Nội dung ví dụ |
|---|---|
| Tiêu đề | SAVE10 giảm cả phí vận chuyển khiến tổng thanh toán thấp hơn quy định |
| Khu vực | API/tính năng tính tổng thanh toán |
| Phiên bản/môi trường | Ghi đúng mã build, môi trường và cấu hình đã thực thi trong dự án |
| Tiền điều kiện | Mã SAVE10 còn hiệu lực; giỏ hàng có tiền hàng 800.000đ; phí vận chuyển 30.000đ; không có ưu đãi khác |
| Bước tái hiện | 1. Tạo giỏ hàng như trên. 2. Áp dụng SAVE10. 3. Mở chi tiết tổng tiền hoặc response tính tiền |
| Expected | Khoản giảm 80.000đ; số phải trả 750.000đ |
| Actual | Khoản giảm 83.000đ; số phải trả 747.000đ |
| Tần suất | Ghi **x/y lần** thực hiện từ kết quả đo thực tế; không suy đoán |
| Bằng chứng | Response đã che dữ liệu nhạy cảm, log liên quan, mã test và dấu thời gian |
| Tác động | Có nguy cơ thất thoát tiền trên đơn hàng hợp lệ có phí vận chuyển dương |
| Trạng thái | Mới ghi nhận; chờ xác minh/phân loại theo quy trình nhóm |

**Không ghi dữ liệu nhạy cảm** như số thẻ, token, mật khẩu hoặc thông tin cá nhân thô vào bug report. Thông tin được chia sẻ cần đủ để điều tra và tuân theo quy định bảo vệ dữ liệu.

Trong báo cáo, nên phân biệt **điều đã quan sát** (“API trả 747.000đ”) và **giả thuyết nguyên nhân** (“có thể đã tính giảm trên cả phí vận chuyển”). Nếu chưa đọc mã hoặc chưa thu được bằng chứng, không ghi giả thuyết thành kết luận.

### 7.2. Severity, priority và rủi ro

**Severity (mức nghiêm trọng)** nói về **hậu quả của defect/failure** đối với hệ thống, dữ liệu, người dùng hoặc doanh nghiệp. **Priority (độ ưu tiên)** nói về **thứ tự cần xử lý** trong bối cảnh vận hành, rủi ro, thời hạn và nguồn lực.

Một lỗi tính tiền sai hàng loạt thường có severity cao và cần ưu tiên xử lý cao. Nhưng hai khái niệm không đồng nhất: lỗi giao diện nhỏ trên trang trình diễn quan trọng sắp diễn ra có thể được ưu tiên sớm dù tác động kỹ thuật không lớn; một lỗi rất nghiêm trọng trong chức năng chưa được triển khai có thể được cô lập trước khi phát hành, với lịch xử lý cụ thể theo chính sách.

Đánh giá rủi ro có thể cân nhắc **khả năng kích hoạt × mức tác động** (theo thang định tính hoặc định lượng phù hợp). Không thể dùng riêng số lần tái hiện thấp để coi lỗi bảo mật, mất dữ liệu hoặc tính tiền sai là vô hại.

## 8. Điều tra nguyên nhân gốc để không lặp lại error

**Sửa defect** xử lý hiện vật đang sai, nhưng **phòng ngừa** cần tìm điều kiện đã cho phép sai sót xuất hiện và lọt qua các điểm kiểm tra. Chẳng hạn, với ví dụ giảm giá:

| Câu hỏi điều tra | Khả năng cần xác minh | Bằng chứng nên tìm |
|---|---|---|
| Vì sao code giảm cả phí vận chuyển? | Lập trình viên hiểu nhầm quy tắc | Trao đổi triển khai, commit, review |
| Vì sao cách hiểu đó không được phát hiện? | Đặc tả mơ hồ hoặc thiếu ví dụ có phí | Yêu cầu và test oracle được duyệt |
| Vì sao test chưa bộc lộ? | Bộ dữ liệu chỉ dùng phí 0 hoặc khoản giảm đã chạm trần | Ma trận test, dữ liệu và báo cáo đã chạy |
| Vì sao thay đổi có thể được phát hành? | Cổng chất lượng không yêu cầu bằng chứng cho rủi ro tính tiền | Điều kiện phát hành, báo cáo kiểm tra, quyết định duyệt |

Đây là **giả thuyết cần xác minh**, không phải kết luận mặc định về trách nhiệm cá nhân. Một cuộc phân tích nguyên nhân gốc (RCA) có thể dùng kỹ thuật **5 Whys**, sơ đồ nguyên nhân–kết quả hoặc phân tích dòng dữ liệu và thay đổi; mục tiêu là tìm những biện pháp khả thi để giảm nguy cơ tái diễn.

Các hành động sau điều tra có thể gồm:

- **Khắc phục hiện tại:** sửa công thức, kiểm tra các khoản đã tính sai, xử lý dữ liệu/giao dịch bị ảnh hưởng theo quy trình.
- **Tăng khả năng phát hiện:** bổ sung test với phí vận chuyển dương, dữ liệu sát trần và kết quả mong đợi tính độc lập.
- **Phòng ngừa tái diễn:** bổ sung ví dụ bắt buộc có/không có phí vận chuyển khi đặc tả ưu đãi; review quy tắc tính tiền trước khi viết mã.
- **Kiểm tra hiệu quả:** theo dõi lỗi tính tiền sau thay đổi và đánh giá liệu các trường hợp tương tự còn bị bỏ sót hay không.

Tránh coi “đã đào tạo lại người lập trình” là hành động đủ nếu yêu cầu vẫn mơ hồ, bộ test vẫn thiếu và quy trình review không thay đổi.

## 9. Rủi ro và giới hạn của kết quả kiểm thử

Một số nhận định cần diễn giải đúng:

| Nhận định | Vì sao có thể sai | Cách đánh giá phù hợp |
|---|---|---|
| “Mọi error đều dẫn đến failure” | Sai sót có thể được sửa trước khi tạo defect; defect có thể chưa bị kích hoạt | Xác định từng mắt xích có bằng chứng |
| “Không có failure nghĩa là không có defect” | Dữ liệu chưa đủ, điều kiện kích hoạt chưa xuất hiện hoặc hậu quả bị che khuất | Bổ sung kiểm thử theo rủi ro, review và giám sát |
| “Test pass là code đúng” | Test có thể bỏ lỡ tình huống hoặc dùng oracle sai | Xem phạm vi, dữ liệu, oracle và rủi ro chưa được kiểm tra |
| “Test failed chắc chắn do sản phẩm” | Test script, môi trường hoặc dữ liệu cũng có thể sai | Phân tích nguồn lỗi trước khi gán defect |
| “Một failure chỉ do một dòng code sai” | Nhiều điều kiện, thành phần hoặc defect có thể cùng gây biểu hiện | Truy vết bằng bằng chứng và phân tích nguyên nhân |
| “Đếm số bug là đủ đánh giá chất lượng” | Số bug phụ thuộc mức độ kiểm thử, kích thước thay đổi và cách ghi nhận | Kết hợp tác động, rủi ro, bao phủ, sự cố lọt sản xuất |
| “Chỉ có lỗi logic mới là defect” | Thiếu bảo mật, timeout, cấu hình sai, tài liệu sai cũng có thể là defect | Đánh giá cả yêu cầu chức năng và phi chức năng |

### 9.1. Dùng failure và defect để ưu tiên thiết kế test

Với một hệ thống thanh toán, có thể lập bảng ngắn:

| Rủi ro chính | Điều kiện cần thử | Bằng chứng mong muốn |
|---|---|---|
| Giảm sai số tiền | Phí > 0, sát trần giảm, làm tròn, mã hết hạn | Tổng tiền và thành phần tiền khớp công thức đã duyệt |
| Ghi nhận giao dịch trùng | Retry, thông báo lặp, yêu cầu đồng thời | Một giao dịch chỉ tạo một kết quả ghi nhận bền vững |
| Mất đơn khi dịch vụ phụ thuộc chập chờn | Timeout, mất kết nối, khôi phục | Hành vi retry/fallback và trạng thái đơn đúng quy định |
| Lộ dữ liệu thanh toán | Người dùng khác, token hết hạn, quyền thiếu | Truy cập bị từ chối phù hợp, dữ liệu nhạy cảm không bị lộ |

**Bao phủ rủi ro** đặt câu hỏi: những nguy cơ có tác động lớn đã có phép kiểm tra đáng tin cậy chưa? Code coverage và số test case là tín hiệu bổ sung, không thay thế câu hỏi này.

### 9.2. Theo dõi một số chỉ báo

- **Defect leakage/escaped defects:** defect chỉ được phát hiện ở giai đoạn muộn hoặc sau phát hành; cần định nghĩa rõ giai đoạn và nguồn dữ liệu khi thống kê.
- **Failure rate:** tỷ lệ sự kiện sai trên tổng số lần yêu cầu/giao dịch hoặc khoảng thời gian phù hợp; luôn đi kèm mẫu số và điều kiện quan sát.
- **Tỷ lệ tái hiện:** mức ổn định khi chạy lại cùng điều kiện; hỗ trợ điều tra nhưng không phản ánh trực tiếp severity.
- **Thời gian phát hiện/khắc phục:** từ khi phát sinh hoặc ghi nhận đến khi được phát hiện/khôi phục; cần thống nhất mốc đo và chú ý các lỗi phát hiện muộn.

Chỉ báo có giá trị khi hỗ trợ quyết định cụ thể. Không nên thưởng/phạt người làm dựa đơn giản trên “ai gây ra nhiều bug” vì dễ làm giảm chất lượng báo cáo, che giấu lỗi và ngăn hợp tác điều tra.

## 10. Thực hành nhận diện error, defect, failure

### Bài 1 – Phân loại tình huống

Đọc từng mô tả và xác định yếu tố chính được nói đến:

1. Người thiết kế đọc nhầm giới hạn tải 1.000 yêu cầu/giây thành 100 yêu cầu/giây.
2. Tài liệu thiết kế cấu hình máy chủ ở mức 100 yêu cầu/giây dù yêu cầu là 1.000.
3. Hệ thống từ chối yêu cầu hợp lệ khi đạt 150 yêu cầu/giây trong môi trường được yêu cầu hỗ trợ 1.000.
4. Reviewer phát hiện tài liệu thiết kế sai trước khi máy chủ được cấu hình.
5. Bộ test hiệu năng có expected throughput là 100 thay vì 1.000.

**Gợi ý đáp án:** (1) error; (2) defect trong tài liệu thiết kế; (3) failure nếu điều kiện đo nằm trong phạm vi yêu cầu; (4) hoạt động phát hiện defect sớm, chưa có bằng chứng failure; (5) defect trong test artifact, có thể do error khi xác định oracle.

### Bài 2 – Tìm điều kiện kích hoạt

Xét hàm **tinh_tien_bi_loi** ở mục 4. Hãy giải thích vì sao kiểm thử với tiền hàng 1.500.000đ và phí 30.000đ vẫn pass; đề xuất **hai cặp dữ liệu khác nhau** giúp nhìn thấy sai lệch.

**Gợi ý:** khi tiền hàng đủ lớn, cả hai công thức đều bị chặn ở trần giảm 100.000đ. Chọn dữ liệu mà phí vận chuyển **dương** và khoản giảm **chưa chạm trần**: chẳng hạn (800.000đ, 30.000đ) hoặc (500.000đ, 20.000đ). Với cặp thứ hai, đúng là **470.000đ**, mã sai là **468.000đ**.

### Bài 3 – Phân tích một defect report thiếu dữ liệu

Một báo cáo chỉ ghi: “Checkout có lỗi. Không thanh toán được. Ưu tiên cao.” Hãy bổ sung thông tin cần thiết để nhóm có thể xác minh failure trước khi tìm defect.

**Hướng giải:** cần phiên bản và môi trường, tài khoản/quyền ở mức đủ tái hiện nhưng không lộ bí mật, tiền điều kiện, giỏ hàng, bước thao tác, expected/actual, HTTP status và thông điệp liên quan, thời điểm, tần suất, bằng chứng, các thay đổi gần đây và mức ảnh hưởng đã xác nhận. Chưa đủ bằng chứng thì ghi “chưa xác định nguyên nhân”, không tự chỉ định dòng code cần sửa.

### Bài 4 – Phân biệt hai câu kết luận

- Nhóm A: “Chạy 200 test đều pass nên hệ thống không có defect.”
- Nhóm B: “Trong 200 test được thực hiện với môi trường và dữ liệu đã ghi nhận, không quan sát được failure; những rủi ro chưa được kiểm tra vẫn cần được đánh giá.”

**Nhận xét:** câu của nhóm B chính xác hơn vì nêu được **phạm vi chứng cứ và giới hạn suy luận**. Nếu có failure hoặc test failed, nhóm còn phải xác định oracle, test và môi trường trước khi kết luận về defect sản phẩm.

## 11. Checklist khi điều tra một hành vi bất thường

- [ ] Có bằng chứng cụ thể cho **actual result**, không chỉ cảm giác “không đúng”.
- [ ] Xác định **expected result** từ yêu cầu, hợp đồng hoặc tiêu chí đã duyệt.
- [ ] Ghi rõ phiên bản, dữ liệu, môi trường, quyền, thời điểm và các điều kiện có thể kích hoạt.
- [ ] Tách biệt **failure sản phẩm**, **test failed** và **defect của test artifact**.
- [ ] Tìm cách tái hiện, chú ý ranh giới, thời gian, thứ tự trạng thái, retry và chạy đồng thời.
- [ ] Chỉ ra defect cụ thể khi có bằng chứng; phân biệt nguyên nhân đã xác nhận với giả thuyết.
- [ ] Đánh giá tác động/ưu tiên theo rủi ro, không chỉ theo số lần tái hiện.
- [ ] Sau sửa, kiểm tra lại ca fail và chạy hồi quy các vùng liên quan.
- [ ] Xem xét error và điều kiện quy trình tạo ra defect để đề xuất biện pháp phòng ngừa tái diễn.

## 12. Tổng kết

**Error** là sai sót của con người khi làm hoặc quyết định điều gì đó; **defect** là khiếm khuyết trong một sản phẩm công việc; **failure** là biểu hiện hệ thống không đáp ứng yêu cầu trong điều kiện hoạt động. Một error **có thể** tạo defect; một defect **có thể** gây failure nếu gặp điều kiện kích hoạt và sai lệch lan đến điểm quan sát. Mối liên hệ này không phải lúc nào cũng một–một hoặc xảy ra trong mọi lần chạy.

Người kiểm thử giỏi không chỉ tìm được một test “đỏ”. Họ biết **điều kiện nào làm sai lệch xuất hiện**, kiểm tra **oracle** có đáng tin cậy không, lưu bằng chứng giúp tìm **defect** và hỗ trợ nhóm điều tra **error/nguyên nhân hệ thống** để tránh lặp lại. Đây là nền tảng để thiết kế test case, chuẩn bị dữ liệu và môi trường, quản lý lỗi và đánh giá mức bao phủ dựa trên rủi ro.
