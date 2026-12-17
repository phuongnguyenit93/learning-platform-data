# Tính lãi, thu phí và chạy nghĩa vụ theo lịch cuối ngày

Cuối ngày nghiệp vụ ngân hàng là thời điểm ngân hàng chốt các giao dịch thuộc ngày làm việc, tính lãi, thu phí, xử lý các khoản đến hạn và cập nhật số dư trước khi mở ngày kế tiếp. Các công việc này phụ thuộc lịch ngày làm việc, giờ cut-off, ngày giá trị, trạng thái giao dịch và điều khoản từng sản phẩm. Nếu xác định sai ngày nghiệp vụ hoặc chạy một nghĩa vụ hai lần, số dư khách hàng, dư nợ, lãi phải thu/phải trả và doanh thu phí đều có thể sai.

**Tính lãi, thu phí và chạy nghĩa vụ cuối ngày là các nghiệp vụ có điều kiện và thời điểm riêng.** Tính lãi tạo ra số lãi phát sinh theo số dư và thời gian; ghi nhận accrual tạo khoản phải thu/phải trả; thu hoặc trả lãi làm phát sinh dòng tiền; thu phí phụ thuộc biểu phí và sự kiện tính phí; chạy nghĩa vụ đến hạn có thể trích nợ, trả gốc/lãi, tất toán tiền gửi hoặc gia hạn. Không gộp tất cả thành một bước “chạy EOD” vì mỗi bước có căn cứ, trạng thái và bút toán khác nhau.

Bài này tập trung vào ngày nghiệp vụ, lịch làm việc, cut-off, tính và ghi nhận lãi, thu phí, thu nợ, đáo hạn, nghĩa vụ định kỳ, batch cuối ngày/mở ngày, giao dịch pending, retry, tải cao và đối soát. Công thức và số liệu là ví dụ minh họa; cách tính thực tế phải theo hợp đồng sản phẩm, biểu phí, chính sách kế toán và quy định hiện hành của ngân hàng.

## 1. Ngày nghiệp vụ và lịch làm việc ngân hàng

### 1.1. Phân biệt các mốc ngày

Một giao dịch có thể có nhiều mốc thời gian. Chúng không thể thay thế cho nhau.

| Mốc | Ý nghĩa | Ảnh hưởng chính |
|---|---|---|
| Transaction date/time | Thời điểm khách hàng hoặc hệ thống khởi tạo giao dịch. | Truy nguyên yêu cầu và thời điểm nhận lệnh. |
| Received/accepted time | Thời điểm ngân hàng nhận hoặc chấp nhận chỉ thị. | Xác định lệnh có vào cut-off và có được tiếp nhận hay không. |
| Posting date | Ngày bút toán được ghi vào sổ. | Xác định kỳ kế toán và sổ ngày. |
| Value date | Ngày hiệu lực tài chính dùng theo điều khoản sản phẩm/giao dịch. | Có thể quyết định ngày bắt đầu/kết thúc tính lãi. |
| Settlement date | Ngày khoản tiền được quyết toán giữa các ngân hàng/đối tác. | Tất toán clearing và xác nhận tiền đã chuyển. |
| Business date | Ngày nghiệp vụ mà hệ thống đang xử lý. | Chọn lịch, cut-off, batch và các nghĩa vụ đến hạn. |
| Calendar date | Ngày dương lịch tại múi giờ xác định. | Cơ sở xác định ngày làm việc/ngày nghỉ. |

Ví dụ: lệnh chuyển tiền được tạo lúc 16:58, cut-off kênh là 17:00, ngân hàng chấp nhận lúc 17:02 do hàng đợi. Không tự kết luận lệnh thuộc ngày hiện tại chỉ dựa trên thời điểm maker nhấn gửi. Phải dùng quy tắc cut-off và thời điểm ngân hàng tiếp nhận/chấp nhận theo hợp đồng dịch vụ.

### 1.2. Ngày nghiệp vụ không nhất thiết đổi lúc 00:00

Một số quy trình chốt ngày sau giờ cut-off, sau khi hoàn tất clearing hoặc sau khi chạy batch cuối ngày. Ngày nghiệp vụ có thể được chuyển sang ngày kế tiếp khi các bước đóng ngày đã đạt điều kiện. Cần phân biệt:

- Ngày dương lịch trên đồng hồ.
- Ngày làm việc của chi nhánh/kênh.
- Ngày nghiệp vụ đang mở trong core banking.
- Ngày giá trị của từng giao dịch.
- Ngày làm việc của hệ thống thanh toán/clearing liên quan.

Không đổi business date chỉ vì đồng hồ đã qua nửa đêm nếu batch EOD chưa hoàn tất hoặc ngân hàng có quy trình cut-off riêng. Ngược lại, không tiếp tục hạch toán vào ngày cũ sau khi ngày đã được đóng và khóa sổ nếu không có quy trình back-value/adjustment được phê duyệt.

### 1.3. Lịch làm việc theo sản phẩm và đồng tiền

Một ngân hàng có thể dùng nhiều lịch:

- Lịch ngày làm việc nội địa.
- Lịch thanh toán liên ngân hàng.
- Lịch ngoại tệ theo quốc gia/đồng tiền.
- Lịch chi nhánh hoặc trung tâm vận hành.
- Lịch ngày làm việc của thị trường tiền tệ.
- Lịch riêng của sản phẩm hoặc hợp đồng.

Ví dụ, ngày nghỉ tại Việt Nam không nhất thiết trùng ngày nghỉ của USD clearing hoặc thị trường nước ngoài. Giao dịch ngoại tệ có thể được nhận hôm nay nhưng settlement vào ngày làm việc tiếp theo của đồng tiền thanh toán.

### 1.4. Ngày đến hạn rơi vào ngày nghỉ

Nếu ngày trả nợ, ngày đáo hạn tiền gửi hoặc ngày thu phí rơi vào ngày nghỉ, xử lý theo điều khoản:

- Chuyển sang ngày làm việc kế tiếp (following).
- Chuyển về ngày làm việc liền trước (preceding).
- Dùng quy tắc modified following nếu ngày kế tiếp vượt sang tháng khác.
- Giữ nguyên ngày giá trị nhưng xử lý thu/chi vào ngày làm việc gần nhất.
- Tính lãi bổ sung hoặc không bổ sung cho khoảng ngày điều chỉnh theo hợp đồng.

Không tự áp dụng một quy tắc chung cho mọi sản phẩm. Cần lưu calendar ID, business-day convention, ngày gốc, ngày điều chỉnh và căn cứ hợp đồng.

### 1.5. Múi giờ và giờ mùa hè

Giao dịch quốc tế có thể dùng múi giờ khác với múi giờ core banking. Lưu timestamp có offset/múi giờ nguồn và timestamp chuẩn để so sánh. Nếu thị trường nước ngoài áp dụng daylight saving time, cut-off quy đổi phải theo lịch có hiệu lực của thị trường đó. Không đổi ngày gốc của thông điệp khi chuyển múi giờ.

## 2. Cut-off và phân loại giao dịch vào ngày nghiệp vụ

### 2.1. Cut-off theo kênh

Mỗi kênh có thể có cut-off khác nhau: quầy, Internet Banking, host-to-host, thanh toán nội bộ, clearing liên ngân hàng, chuyển tiền quốc tế và giao dịch FX. Cần xác định:

- Giờ bắt đầu/ngừng tiếp nhận lệnh.
- Mốc ngân hàng chấp nhận lệnh.
- Mốc cuối để sửa/hủy.
- Mốc chuyển clearing.
- Mốc settlement.
- Mốc tính ngày giá trị.
- Cách xử lý lệnh gửi trước cut-off nhưng được chấp nhận sau cut-off.
- Cách xử lý lệnh được chấp nhận nhưng chưa đủ số dư/phê duyệt.

Lệnh đã được maker tạo nhưng chưa đủ phê duyệt trước cut-off không mặc nhiên được coi là lệnh đã vào ngày đó. Lệnh đã đủ quyền nhưng bị ngân hàng từ chối cũng không được tính là giao dịch thành công.

### 2.2. Ví dụ phân loại cut-off

Giả sử kênh chuyển tiền nội địa có cut-off 17:00:

| Tình huống | Thời điểm | Cách xử lý minh họa |
|---|---|---|
| Lệnh đủ phê duyệt và ngân hàng tiếp nhận lúc 16:55 | Trước cut-off | Có thể vào ngày nghiệp vụ hiện tại nếu điều kiện sản phẩm đạt. |
| Maker tạo lệnh lúc 16:50 nhưng checker duyệt lúc 17:05 | Sau cut-off | Chuyển sang ngày xử lý kế tiếp hoặc theo quy tắc kênh. |
| Lệnh gửi lúc 16:58, ngân hàng tiếp nhận lúc 17:02 | Sau cut-off tại ngân hàng | Áp dụng mốc nhận/chấp nhận được quy định; không tự lấy giờ maker. |
| Lệnh accepted lúc 16:59 nhưng settlement ngày kế tiếp | Trước cut-off, settlement sau | Posting/value date theo sản phẩm; theo dõi clearing qua ngày. |
| Lệnh timeout lúc 16:59, chưa rõ ngân hàng nhận hay chưa | Chưa xác định | Giữ unknown; tra cứu message reference trước khi gửi lại. |

### 2.3. Lệnh pending qua ngày

Lệnh đã được tiếp nhận nhưng chưa ghi sổ/settlement có thể tồn tại qua ngày nghiệp vụ. Cần quyết định theo sản phẩm:

- Giữ hold và tiếp tục xử lý ngày kế tiếp.
- Hủy theo cut-off và giải phóng hold sau khi xác nhận.
- Chuyển trạng thái sang pending next business date.
- Ghi nhận posting/value date theo ngày thực tế được quy định.

Không tự giải phóng hold lúc đóng ngày nếu ngân hàng vẫn có nghĩa vụ thực hiện lệnh. Không giữ hold vô thời hạn nếu lệnh đã bị từ chối/hủy và có xác nhận cuối.

## 3. Các giai đoạn cuối ngày và mở ngày

EOD là chuỗi nghiệp vụ có thứ tự phụ thuộc. Một số bước có thể chạy song song nếu không dùng chung dữ liệu hoặc không phụ thuộc kết quả của nhau; các bước ảnh hưởng số dư phải có điểm kiểm soát trước khi bước tiếp theo sử dụng kết quả.

### 3.1. Trình tự nghiệp vụ điển hình

1. **Chốt tiếp nhận theo cut-off:** xác định lệnh thuộc ngày nào, khóa các thao tác không còn được phép và lưu danh sách pending.
2. **Đối chiếu giao dịch đầu vào:** nhận thông điệp, sao kê intraday, clearing và kết quả từ kênh.
3. **Xác định trạng thái giao dịch:** phân biệt accepted, held, posted, settled, rejected, returned và unknown.
4. **Chốt số dư và ngày giá trị:** tính số dư cuối kỳ theo dữ liệu đã ghi sổ, hold và giao dịch đủ điều kiện.
5. **Tính lãi:** tính lãi tiền gửi, tiền gửi có kỳ hạn, cho vay, thấu chi và các khoản liên quan.
6. **Tính phí:** xác định phí theo sự kiện, kỳ thu, số dư hoặc cam kết.
7. **Chạy nghĩa vụ đến hạn:** thu nợ, đáo hạn tiền gửi, trả lãi, thu phí định kỳ, gia hạn hoặc xử lý không đủ tiền.
8. **Ghi nhận journal:** tạo bút toán chính/phụ, accrual, thu/chi, thuế và phân bổ.
9. **Đối soát GL/subledger/clearing:** kiểm tra cân đối, số dư khách hàng, khoản phải thu/phải trả và các khoản treo.
10. **Đóng ngày:** khóa business date, chốt snapshot, lưu kết quả batch và ngoại lệ.
11. **Mở ngày kế tiếp (BOD):** chuyển ngày nghiệp vụ, khởi tạo số dư đầu ngày, hạn mức/ngày mới, lịch nghĩa vụ và trạng thái tiếp tục.

### 3.2. Điều kiện để chuyển sang bước tiếp theo

Không phải mọi batch phải chờ toàn bộ hệ thống khác. Tuy nhiên, mỗi bước phải có điều kiện hoàn tất rõ ràng. Ví dụ:

- Không tính lãi cuối ngày trước khi biết các giao dịch nào đã ghi sổ và ngày giá trị nào áp dụng.
- Không thu phí giao dịch hai lần khi thông điệp giao dịch bị gửi lại.
- Không chạy thu nợ tự động trước khi xác định số dư khả dụng và hold hợp lệ.
- Không đóng ngày khi còn journal mất cân đối hoặc lỗi kiểm soát nghiêm trọng chưa được xử lý theo quy trình.
- Không mở ngày mới nếu trạng thái business date trước chưa được chốt hoặc chưa có quyết định vận hành được phê duyệt.

### 3.3. BOD và số dư đầu ngày

Khi mở ngày mới:

- Số dư cuối ngày trước được chuyển thành số dư đầu ngày theo quy tắc tài khoản.
- Các hold còn hiệu lực tiếp tục được phản ánh.
- Các khoản pending/clearing chưa hoàn tất được chuyển tiếp với mã tham chiếu.
- Lãi accrual tiếp tục tính theo ngày/giá trị áp dụng.
- Hạn mức ngày và bộ đếm giao dịch được reset theo lịch.
- Nghĩa vụ đến hạn trong ngày được tạo theo lịch sản phẩm.
- Tỷ giá, lãi suất và biểu phí mới chỉ áp dụng từ mốc hiệu lực đã định.

Không reset hold hoặc pending chỉ vì đổi business date. Không dùng biểu phí/lãi suất mới cho kỳ trước nếu không có hiệu lực hồi tố được phê duyệt.

## 4. Tính lãi tiền gửi thanh toán

### 4.1. Cơ sở tính lãi

Lãi tiền gửi thanh toán có thể được tính theo số dư cuối ngày, số dư thấp nhất, số dư bình quân hoặc cách khác theo hợp đồng. Trước khi tính phải xác định:

- Tài khoản/sản phẩm có hưởng lãi không.
- Số dư nào làm cơ sở tính lãi.
- Lãi suất cố định hay bậc thang.
- Day-count basis: 365, 366, 360 hoặc phương pháp khác.
- Ngày bắt đầu và ngày kết thúc tính lãi.
- Có tính lãi ngày nghỉ hay không.
- Ngưỡng số dư tối thiểu.
- Quy tắc làm tròn theo ngày hay cuối kỳ.
- Kỳ trả lãi và tài khoản nhận lãi.
- Điều kiện phong tỏa/hạn chế ảnh hưởng cơ sở tính lãi.

Không mặc định số dư khả dụng là cơ sở tính lãi. Một khoản hold có thể vẫn thuộc số dư tiền gửi được hưởng lãi, tùy hợp đồng; tiền đã chuyển sang tài khoản ký quỹ riêng có thể có lãi suất khác.

### 4.2. Công thức minh họa

Với lãi suất năm cố định và số dư tính lãi không đổi trong khoảng thời gian:

\[
Interest=Principal\times Rate\times\frac{Days}{DayCountBasis}
\]

Ví dụ số dư tính lãi 1.000.000.000 VND, lãi suất 5%/năm, 30 ngày, cơ sở 365:

\[
1.000.000.000\times5\%\times\frac{30}{365}
=4.109.589,04\ \text{VND}
\]

Số tiền thực trả phụ thuộc quy tắc làm tròn, kỳ trả lãi, thuế nếu có và điều kiện sản phẩm.

### 4.3. Số dư thay đổi trong kỳ

Nếu số dư thay đổi mỗi ngày, tính theo từng ngày hoặc từng khoảng số dư:

\[
Interest=\sum_{d=1}^{n} Balance_d\times Rate_d\times\frac{1}{Basis_d}
\]

Ví dụ:

- Ngày 1–10: số dư tính lãi 1 tỷ VND.
- Ngày 11–30: số dư tính lãi 1,5 tỷ VND.
- Lãi suất 5%/năm, cơ sở 365.

\[
Interest=(1.000.000.000\times5\%\times\frac{10}{365})
+(1.500.000.000\times5\%\times\frac{20}{365})
\]

\[
Interest=5.479.452,05\ \text{VND}
\]

Tính theo từng khoảng giúp không áp dụng số dư cuối kỳ cho toàn bộ tháng khi khách đã nộp/rút tiền giữa kỳ.

### 4.4. Lãi suất bậc thang

Nếu lãi suất thay đổi theo bậc số dư, phải xác định cách áp dụng:

- Lãi suất của bậc đạt được áp dụng cho toàn bộ số dư.
- Mỗi phần số dư trong từng bậc dùng lãi suất riêng.
- Lãi suất khác nhau theo loại khách hàng/tài khoản.

Không tự chọn cách tính nếu hợp đồng không nói rõ. Cần lưu bảng bậc, ngày hiệu lực, cách phân đoạn và phiên bản lãi suất.

### 4.5. Accrual và trả lãi

Tính lãi mỗi ngày không có nghĩa mỗi ngày đều ghi Có tiền cho khách. Có thể:

- Tính và ghi nhận lãi phải trả hằng ngày.
- Tổng hợp accrual trong tháng.
- Trả lãi vào ngày cuối tháng/quý hoặc ngày thỏa thuận.
- Ghi Có lãi vào tài khoản tiền gửi hoặc tài khoản khác theo chỉ định.

Bút toán accrual minh họa:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | Lãi phát sinh ngày | |
| Lãi tiền gửi phải trả | | Lãi phát sinh ngày |

Khi trả lãi đã trích trước:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Lãi tiền gửi phải trả | Lãi gross | |
| Tiền gửi khách hàng | | Lãi net |
| Thuế phải nộp (nếu áp dụng) | | Phần thuế |

Không ghi nhận chi phí lãi lần thứ hai khi chỉ chuyển khoản lãi đã accrual sang tài khoản khách.

## 5. Tính lãi tiền gửi có kỳ hạn và xử lý đáo hạn

### 5.1. Thông tin hợp đồng cần dùng

- Số tiền gốc.
- Đồng tiền.
- Ngày gửi/ngày hiệu lực.
- Ngày đáo hạn.
- Lãi suất và phương thức cố định/thả nổi.
- Day-count basis.
- Phương thức trả lãi: cuối kỳ, định kỳ, trả trước.
- Tái tục gốc, gốc và lãi hoặc tất toán.
- Quy tắc rút trước hạn.
- Điều kiện tất toán từng phần.
- Ngày đáo hạn rơi vào ngày nghỉ.
- Tài khoản nhận gốc/lãi.
- Thuế khấu trừ nếu áp dụng.

### 5.2. Tính lãi đáo hạn

Ví dụ tiền gửi có kỳ hạn 2 tỷ VND, lãi suất 6%/năm, 90 ngày, cơ sở 365:

\[
Interest=2.000.000.000\times6\%\times\frac{90}{365}
=29.589.041,10\ \text{VND}
\]

Nếu hợp đồng quy định trả lãi cuối kỳ, ngân hàng ghi nhận accrual theo kỳ và trả khi đáo hạn. Nếu hợp đồng trả lãi định kỳ, cần trừ các khoản đã trả khỏi số lãi còn phải trả khi đáo hạn.

### 5.3. Tái tục tự động

Các phương thức thường gặp:

- Tái tục gốc: gốc chuyển sang kỳ mới, lãi trả vào tài khoản nhận.
- Tái tục gốc và lãi: lãi được cộng vào gốc mới nếu hợp đồng cho phép.
- Không tái tục: chuyển gốc/lãi về tài khoản thanh toán.
- Tái tục theo lãi suất tại ngày tái tục: kỳ mới dùng lãi suất đang có hiệu lực.
- Tái tục có yêu cầu xác nhận: chỉ thực hiện khi khách đã chọn phương thức hợp lệ.

Tái tục là sự kiện hợp đồng mới/kỳ mới theo quy tắc sản phẩm. Phải tạo kỳ hạn mới, ngày hiệu lực, ngày đáo hạn và lãi suất mới; không tạo thêm tiền gửi bên ngoài nếu chỉ tái phân loại nghĩa vụ hiện có.

### 5.4. Tất toán trước hạn

Khi khách rút trước hạn:

- Xác định số ngày thực gửi.
- Áp dụng lãi suất rút trước hạn theo hợp đồng.
- Tính lại lãi gross.
- Xác định lãi đã trả định kỳ hoặc trả trước cần thu hồi/điều chỉnh.
- Tính khoản thuế liên quan nếu áp dụng.
- Ghi nhận phần gốc và lãi phải trả.
- Cập nhật trạng thái khoản tiền gửi và giải phóng hold.

Không dùng lãi suất đáo hạn cho toàn bộ kỳ nếu khách rút trước hạn mà hợp đồng quy định mức khác.

### 5.5. Đáo hạn rơi vào ngày nghỉ

Nếu ngày đáo hạn rơi vào ngày nghỉ, phải xác định quy tắc điều chỉnh ngày và việc tính lãi thêm. Ví dụ hợp đồng chuyển ngày tất toán sang ngày làm việc kế tiếp và tiếp tục tính lãi đến ngày thực trả; hợp đồng khác có thể quy định ngày giá trị không đổi. Không tự cộng thêm lãi hoặc kéo dài kỳ hạn nếu điều khoản không cho phép.

## 6. Tính lãi cho vay và nghĩa vụ thu nợ

### 6.1. Dữ liệu tính lãi khoản vay

- Dư nợ gốc theo từng ngày.
- Lãi suất cố định/thả nổi và ngày reset.
- Day-count basis.
- Ngày giải ngân, ngày trả nợ, ngày đến hạn.
- Số tiền gốc trả từng kỳ.
- Lãi trong hạn, quá hạn và chậm trả.
- Miễn/giảm lãi theo phê duyệt.
- Cơ cấu lại kỳ hạn hoặc thay đổi lịch trả.
- Trạng thái nợ và chính sách dừng dự thu.
- Ngày giá trị của khoản thu.

Lãi phải tính trên dư nợ đủ điều kiện theo hợp đồng. Nếu khách trả gốc giữa kỳ, số dư tính lãi giảm từ ngày hiệu lực tương ứng; không dùng dư nợ đầu kỳ cho toàn bộ kỳ.

### 6.2. Công thức minh họa

\[
LoanInterest=\sum_{d=1}^{n} PrincipalOutstanding_d\times Rate_d\times\frac{1}{Basis_d}
\]

Ví dụ dư nợ 500.000.000 VND không đổi trong 30 ngày, lãi suất 10%/năm, cơ sở 365:

\[
500.000.000\times10\%\times\frac{30}{365}
=4.109.589,04\ \text{VND}
\]

Nếu trong kỳ khách trả gốc 100 triệu vào ngày 16, phải chia kỳ thành hai đoạn theo ngày giá trị của khoản trả gốc. Không tính lãi trên 500 triệu sau ngày dư nợ đã giảm còn 400 triệu.

### 6.3. Ngày đến hạn và ngày nghỉ

Lịch trả nợ có thể điều chỉnh ngày đến hạn nếu rơi vào ngày nghỉ. Phải kiểm tra:

- Ngày đến hạn hợp đồng.
- Ngày làm việc được điều chỉnh.
- Ngày ngân hàng thực hiện trích nợ.
- Ngày giá trị của khoản thu.
- Cách tính lãi trong khoảng điều chỉnh.
- Có phát sinh quá hạn/chậm trả hay không.

Không tự đánh dấu quá hạn chỉ vì ngày lịch đến hạn rơi vào ngày nghỉ khi hợp đồng có quy tắc chuyển ngày. Ngược lại, nếu ngày điều chỉnh đã qua mà khách chưa trả, áp dụng trạng thái quá hạn theo điều khoản.

### 6.4. Phân bổ tiền thu nợ

Một khoản thu có thể gồm gốc, lãi, phí và phạt. Thứ tự phân bổ phải theo hợp đồng và quy định. Ví dụ thứ tự giả định: phí đến hạn, lãi đến hạn, gốc đến hạn, lãi quá hạn và nghĩa vụ khác. Hệ thống cần lưu số tiền thu được, thứ tự phân bổ, phần còn thiếu và dư nợ sau thu.

Không ghi toàn bộ tiền thu vào giảm gốc nếu lãi/phí đã đến hạn phải thu trước theo hợp đồng. Không ghi giảm gốc vượt số dư gốc thực tế.

### 6.5. Trích nợ tự động không đủ tiền

Nếu tài khoản thanh toán không đủ tiền:

- Kiểm tra số dư khả dụng và hold.
- Thực hiện thu một phần hay toàn bộ theo hợp đồng.
- Ghi nhận phần đã thu vào đúng cấu phần.
- Giữ phần còn thiếu trong khoản phải thu/nghĩa vụ đến hạn.
- Xác định grace period và thời điểm chuyển quá hạn.
- Tính lãi quá hạn/chậm trả theo điều khoản.
- Lập lịch thử thu lại nếu sản phẩm cho phép.
- Gửi thông báo theo kênh và lịch đã thỏa thuận.

Không lặp trích nợ liên tục nếu không có quy tắc retry/collection rõ ràng. Mỗi lần thu phải liên kết cùng installment/obligation ID và chỉ ghi nhận số tiền thực thu một lần.

## 7. Lãi thấu chi và hạn mức tín dụng

Lãi thấu chi thường tính trên dư nợ sử dụng thực tế theo ngày, không phải toàn bộ hạn mức được cấp. Cần phân biệt:

- Hạn mức được cấp.
- Hạn mức đã sử dụng.
- Hạn mức còn khả dụng.
- Dư nợ thấu chi tính lãi.
- Lãi phát sinh nhưng chưa thu.
- Lãi đã đến hạn và quá hạn.
- Ngày hiệu lực/hết hiệu lực hạn mức.

Ví dụ tài khoản sử dụng thấu chi 100 triệu trong 10 ngày, lãi suất 12%/năm, cơ sở 365:

\[
Interest=100.000.000\times12\%\times\frac{10}{365}
=328.767,12\ \text{VND}
\]

Nếu dư nợ thay đổi trong ngày, dùng số dư theo cách tính của hợp đồng. Nếu hạn mức bị giảm hoặc hết hiệu lực, phần vượt hạn mức có thể chuyển sang trạng thái cần xử lý; không tự coi phần vượt vẫn được hưởng cùng lãi suất thấu chi.

## 8. Tính và thu phí theo sự kiện hoặc lịch

### 8.1. Nhóm phí thường gặp

| Nhóm phí | Cơ sở tính | Lịch/sự kiện |
|---|---|---|
| Phí quản lý tài khoản | Mức cố định/kỳ hoặc theo gói. | Hằng tháng/quý/năm. |
| Phí giao dịch | Số lượng, số tiền, kênh, ngân hàng nhận. | Mỗi giao dịch thành công/được tiếp nhận theo biểu phí. |
| Phí chuyển tiền | Số tiền, loại chuyển, kênh, OUR/SHA/BEN. | Khi thực hiện giao dịch. |
| Phí duy trì dịch vụ | Gói dịch vụ, số tài khoản hoặc số người dùng. | Định kỳ. |
| Phí quản lý tiền mặt | Số lượng tiền nộp/rút, kiểm đếm, vận chuyển. | Theo lần hoặc kỳ. |
| Phí cam kết L/C/bảo lãnh | Giá trị cam kết, thời hạn, tỷ lệ và mức tối thiểu. | Phát hành, sửa đổi hoặc định kỳ. |
| Phí trả nợ trước hạn | Dư nợ trả trước và điều kiện khoản vay. | Khi tất toán/trả trước. |
| Phí xử lý khoản vay | Loại dịch vụ và hợp đồng tín dụng. | Giải ngân, thay đổi hoặc sự kiện khác. |

### 8.2. Phí định kỳ

Phí định kỳ cần có:

- Fee plan/fee code.
- Tài khoản chịu phí.
- Kỳ tính và ngày thu.
- Cơ sở tính và mức tối thiểu/tối đa.
- Miễn/giảm theo phân khúc.
- Thu trước hay thu sau.
- Thuế áp dụng.
- Quy tắc khi tài khoản đóng/bị phong tỏa/không đủ tiền.
- Cách xử lý khi ngày thu rơi vào ngày nghỉ.

Một phí quản lý tài khoản tháng 100.000 VND chỉ tạo một fee event cho một tài khoản/kỳ theo biểu phí. Batch chạy lại không được tạo khoản phí tháng thứ hai.

### 8.3. Phí theo giao dịch

Phí giao dịch có thể phụ thuộc trạng thái: tạo lệnh, ngân hàng tiếp nhận, ghi Nợ, settlement hoặc giao dịch thành công. Phải xác định đúng sự kiện tính phí. Nếu lệnh bị từ chối trước khi đạt điều kiện tính phí, không thu phí thành công trừ khi biểu phí quy định có phí xử lý thất bại.

### 8.4. Phí theo bậc, tối thiểu và trần

Ví dụ phí chuyển tiền là 0,05% số tiền, tối thiểu 10.000 VND, tối đa 500.000 VND:

\[
Fee=\min(500.000,\max(10.000,Amount\times0,05\%))
\]

Với lệnh 5 triệu, phí tính theo tỷ lệ là 2.500 nên thu tối thiểu 10.000. Với lệnh 2 tỷ, phí tính theo tỷ lệ là 1 triệu nên bị giới hạn ở 500.000. Đây là biểu phí giả định, cần áp dụng đúng phiên bản có hiệu lực tại ngày giao dịch.

### 8.5. Thuế trên phí

Nếu dịch vụ thuộc diện chịu thuế, tách phí trước thuế, thuế và tổng tiền thu. Nếu phí đã gồm thuế, tách net/gross theo phương pháp quy định. Không mặc định mọi dịch vụ ngân hàng đều chịu cùng một thuế suất. Tax code phải gắn với fee code/dịch vụ và ngày hiệu lực.

Ví dụ phí trước thuế 100.000 VND, thuế giả định 10%:

- Phí: 100.000.
- Thuế: 10.000.
- Tổng trích: 110.000.

Nếu tổng giá đã gồm thuế là 110.000, không cộng thêm 10.000 lần nữa.

### 8.6. Miễn, giảm và hoàn phí

Miễn/giảm phải có mã chương trình, căn cứ, người phê duyệt, thời hạn và phạm vi. Nếu đã thu rồi mới duyệt hoàn, tạo fee reversal/refund riêng liên kết fee event gốc; không xóa lịch sử thu. Nếu batch chưa thu thành công, chỉ cập nhật trạng thái miễn/không thu theo căn cứ, tránh tạo bút toán thu rồi đảo không cần thiết.

## 9. Nghĩa vụ đến hạn theo lịch sản phẩm

Cuối ngày có thể chạy nhiều loại nghĩa vụ. Mỗi nghĩa vụ cần có mã duy nhất, ngày đến hạn, điều kiện kích hoạt, tài khoản nguồn/đích, số tiền, thứ tự ưu tiên, trạng thái và quy tắc khi thất bại.

| Nghĩa vụ | Sự kiện kích hoạt | Kết quả cần quản lý |
|---|---|---|
| Thu gốc/lãi khoản vay | Kỳ trả nợ đến hạn. | Số tiền phải thu, phân bổ, phần thiếu, quá hạn. |
| Đáo hạn tiền gửi có kỳ hạn | Đến ngày đáo hạn theo lịch. | Tái tục, trả gốc/lãi hoặc chờ chỉ thị khách. |
| Trả lãi tiền gửi | Đến kỳ trả lãi. | Lãi gross/net, thuế, tài khoản nhận. |
| Thu phí tài khoản | Đến ngày thu định kỳ. | Fee event, miễn/giảm, số dư đủ/thiếu. |
| Thu phí L/C/bảo lãnh | Đến kỳ phí hoặc sự kiện sửa đổi/gia hạn. | Cơ sở tính, giá trị cam kết, phí và thuế. |
| Thu nợ thấu chi | Đến kỳ thu lãi/gốc theo hợp đồng. | Dư nợ, lãi, số tiền thu và hạn mức còn lại. |
| Sweep/cash pooling | Đến giờ sweep và điều kiện số dư đạt. | Số tiền điều chuyển, tài khoản nguồn/đích, trạng thái. |
| Lệnh định kỳ của khách | Đến lịch thanh toán đã đăng ký. | Kiểm tra quyền, số dư, beneficiary và ngày xử lý. |

### 9.1. Thu nợ tự động

Trước khi trích nợ:

- Kiểm tra khoản vay và installment còn hiệu lực.
- Xác định số tiền đến hạn theo lịch mới nhất.
- Kiểm tra tài khoản trích nợ và quyền auto-debit.
- Kiểm tra số dư khả dụng, hold và hạn mức thấu chi được phép.
- Xác định thứ tự phân bổ gốc/lãi/phí.
- Kiểm tra giao dịch thu nợ đã chạy trong ngày chưa.
- Tạo collection event duy nhất.

Sau khi thu:

- Ghi số tiền thực thu.
- Phân bổ từng cấu phần.
- Cập nhật dư nợ, lãi phải thu và phí phải thu.
- Cập nhật trạng thái installment.
- Nếu thiếu tiền, ghi nhận phần chưa thu và lịch xử lý.
- Không chạy lại toàn bộ số tiền ban đầu nếu đã thu một phần.

### 9.2. Đáo hạn tiền gửi

Trước khi đáo hạn:

- Kiểm tra trạng thái khoản tiền gửi.
- Tính gốc và lãi đến ngày hiệu lực.
- Kiểm tra chỉ thị tái tục/tất toán.
- Xác định lãi suất kỳ mới nếu tái tục.
- Kiểm tra tài khoản nhận gốc/lãi.
- Kiểm tra hold, phong tỏa hoặc lệnh tòa án nếu có.
- Tạo maturity event duy nhất.

Sau khi xử lý, cập nhật kỳ cũ đã tất toán/tái tục, kỳ mới (nếu có), bút toán gốc/lãi và thông báo khách hàng. Không tạo hai khoản tiền gửi mới khi batch maturity bị gửi lại.

### 9.3. Thu phí định kỳ

Phải xác định một fee event cho từng đối tượng/kỳ theo fee code. Nếu khách đóng tài khoản trước ngày thu, áp dụng điều kiện chấm dứt phí. Nếu tài khoản thiếu tiền, xác định có ghi nhận phải thu hay bỏ qua/thu lại. Không tự chuyển phí sang kỳ sau nếu hợp đồng không cho phép.

### 9.4. Thứ tự chạy khi nhiều nghĩa vụ cùng ngày

Thứ tự có thể ảnh hưởng số dư khả dụng. Ví dụ tài khoản có 50 triệu, cùng ngày đến hạn thu nợ 40 triệu và thu phí 20 triệu. Nếu thu nợ trước, còn 10 triệu và phí không thu đủ; nếu thu phí trước, thu nợ chỉ còn 30 triệu. Thứ tự phải được quy định trong hợp đồng/chính sách và hiển thị trong kết quả batch.

Không để thứ tự xử lý phụ thuộc thứ tự record ngẫu nhiên trong hàng đợi. Nếu có mức ưu tiên, lưu priority, thời điểm và quy tắc tie-break.

## 10. Bút toán accrual, thu phí và chạy nghĩa vụ

Các bút toán dưới đây dùng tên tài khoản mô tả; mã GL và cách ghi nhận phải theo chart of accounts của ngân hàng.

### 10.1. Accrual lãi tiền gửi

Cuối ngày, lãi tiền gửi phát sinh 100.000 VND:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Chi phí lãi tiền gửi | 100.000 | |
| Lãi tiền gửi phải trả | | 100.000 |

Khi đến kỳ trả lãi:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Lãi tiền gửi phải trả | 100.000 | |
| Tiền gửi thanh toán khách hàng | | 100.000 |

Nếu có thuế khấu trừ, tách phần net và thuế phải nộp theo quy định.

### 10.2. Accrual lãi cho vay

Lãi phải thu trong ngày là 200.000 VND:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Lãi cho vay phải thu | 200.000 | |
| Thu nhập lãi cho vay | | 200.000 |

Khi khách trả lãi đã accrual:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng/tiền thu nợ | 200.000 | |
| Lãi cho vay phải thu | | 200.000 |

Không ghi Có thu nhập lãi lần hai khi thu khoản phải thu đã ghi nhận.

### 10.3. Thu phí tài khoản định kỳ

Phí 100.000 VND trước thuế, VAT giả định 10%:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 110.000 | |
| Thu nhập phí | | 100.000 |
| Thuế phải nộp | | 10.000 |

Nếu không đủ tiền, xử lý theo hợp đồng: có thể ghi phải thu phí hoặc đánh dấu collection failed; không ghi Nợ tiền gửi vượt số dư nếu không có quyền thấu chi.

### 10.4. Thu nợ khoản vay

Đến hạn thu 50 triệu gồm gốc 40 triệu và lãi đã accrual 10 triệu:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng/tiền thu nợ | 50.000.000 | |
| Dư nợ cho vay – gốc | | 40.000.000 |
| Lãi cho vay phải thu | | 10.000.000 |

Nếu chỉ thu được 35 triệu, phân bổ theo waterfall hợp đồng và cập nhật phần còn thiếu; không đánh dấu installment đã tất toán.

### 10.5. Đáo hạn tiền gửi và tái tục

Khi tiền gửi gốc 1 tỷ đáo hạn, khách tái tục gốc và nhận lãi 20 triệu vào tài khoản thanh toán:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Tiền gửi có kỳ hạn – kỳ cũ | 1.000.000.000 | |
| Tiền gửi có kỳ hạn – kỳ mới | | 1.000.000.000 |

Trả lãi:

| Tài khoản ngân hàng | Nợ | Có |
|---|---:|---:|
| Lãi tiền gửi phải trả | 20.000.000 | |
| Tiền gửi thanh toán khách hàng | | 20.000.000 |

Nếu khách tái tục cả gốc và lãi, gốc kỳ mới là 1,02 tỷ nếu điều khoản cho phép cộng lãi vào gốc. Không vừa ghi Có tiền gửi thanh toán 20 triệu vừa cộng 20 triệu vào gốc kỳ mới.

### 10.6. Phí L/C/bảo lãnh đến kỳ

Phí bảo lãnh kỳ này 5 triệu VND, được thu từ tài khoản khách hàng. Ghi nhận phí và thuế theo tax code; nếu đã ghi nhận phải thu trước thì khi thu ghi giảm phải thu, không ghi nhận thu nhập phí lần nữa. Cơ sở tính phải lấy giá trị cam kết còn hiệu lực và số ngày theo hợp đồng.

## 11. Ngày nghỉ, lịch và nghĩa vụ tự động

### 11.1. Lịch sản phẩm phải có phiên bản

Mỗi calendar cần có:

- Calendar ID và tên thị trường/đồng tiền.
- Ngày làm việc/ngày nghỉ.
- Ngày nghỉ bù và ngày nghỉ đặc biệt.
- Giờ cut-off theo kênh.
- Múi giờ.
- Ngày hiệu lực phiên bản.
- Nguồn phê duyệt/cập nhật.
- Quy tắc điều chỉnh ngày đến hạn.

Không sửa lịch cũ làm thay đổi kết quả tính lãi/thu phí đã chạy. Nếu lịch được điều chỉnh do thông báo chính thức, lưu phiên bản và phạm vi áp dụng.

### 11.2. Ngày nghỉ bất thường

Nếu có ngày nghỉ bổ sung hoặc gián đoạn hệ thống thanh toán:

- Đánh giá giao dịch nào bị ảnh hưởng.
- Cập nhật ngày xử lý/settlement theo thông báo.
- Giữ nghĩa vụ đến hạn và trạng thái chưa xử lý.
- Xác định có tính thêm lãi hay phí không theo hợp đồng.
- Thông báo các đơn vị vận hành và khách hàng theo quy trình.
- Chạy bù sau khi lịch/đường thanh toán mở lại.

### 11.3. Ngày cuối tháng/quý/năm

Ngày cuối kỳ có thể có thêm accrual, phân bổ phí, đánh giá lại ngoại tệ, chốt lãi, xử lý khoản đến hạn và khóa sổ kế toán. Cần phân biệt batch hàng ngày với batch cuối kỳ. Không chạy accrual tháng hai lần chỉ vì batch ngày cuối tháng được chạy lại.

## 12. Trạng thái batch và kiểm soát chạy lại

Một batch EOD/BOD phải có mã chạy, ngày nghiệp vụ, phạm vi tài khoản/sản phẩm, phiên bản lịch, tham số lãi/phí, số lượng bản ghi và trạng thái.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Scheduled | Đã lên lịch, chưa chạy. | Chờ đến giờ/điều kiện. |
| Running | Đang xử lý. | Theo dõi tiến độ, không khởi chạy bản sao. |
| Completed | Đã hoàn tất theo phạm vi. | Đối chiếu tổng số và journal. |
| Completed with exceptions | Hoàn tất phần đủ điều kiện, còn ngoại lệ được ghi nhận. | Theo dõi từng ngoại lệ và chạy bù có kiểm soát. |
| Failed | Batch thất bại, chưa đạt kết quả cuối. | Xác định checkpoint và phần đã ghi nhận. |
| Partial | Một phần đối tượng đã xử lý, phần khác chưa. | Chỉ tiếp tục phần chưa hoàn tất theo checkpoint. |
| Reversed | Kết quả đã được đảo theo quy trình. | Liên kết batch/journal gốc và journal đảo. |
| Re-run requested | Có yêu cầu chạy lại. | Kiểm tra quyền, phạm vi, lý do và kết quả lần trước. |

### 12.1. Checkpoint và resume

Nếu batch xử lý 100.000 tài khoản và lỗi ở tài khoản thứ 60.000, không chạy lại từ đầu mà không xác định 59.999 tài khoản trước đã ghi accrual hay chưa. Lưu checkpoint, số đối tượng thành công, thất bại, đang xử lý và journal ID đã tạo.

### 12.2. Re-run phải có phạm vi

Yêu cầu chạy lại phải xác định:

- Business date.
- Batch ID gốc.
- Product/account range.
- Danh sách đối tượng lỗi.
- Loại công việc: tính lại, ghi journal, thu tiền hay đối soát.
- Lý do và người phê duyệt.
- Cách xử lý journal đã posted.
- Báo cáo trước/sau và kết quả đối chiếu.

Không dùng một lệnh rerun tổng thể cho mọi bước nếu chỉ có một phần lỗi.

## 13. Phân biệt retry một nghĩa vụ với hai nghĩa vụ hợp lệ

Batch có thể gửi lại cùng một sự kiện do timeout. Đồng thời, một khách hàng có thể có hai khoản vay, hai tài khoản hoặc hai phí định kỳ hợp lệ cùng đến hạn. Phải phân biệt theo mã nghĩa vụ và kỳ, không dựa riêng vào số tiền/ngày.

**Retry cùng nghĩa vụ** là cùng obligation/fee/interest event được xử lý lại vì chưa rõ kết quả. Chỉ một lần thu tiền hoặc một journal cho cùng sự kiện kinh tế được ghi nhận.

**Hai nghĩa vụ hợp lệ** là hai obligation ID riêng, có hợp đồng/tài khoản/kỳ hoặc căn cứ riêng. Cả hai đều phải được tính/thu nếu điều kiện đạt.

| Tình huống | Retry cùng nghĩa vụ | Hai nghĩa vụ độc lập |
|---|---|---|
| Thu nợ | Cùng loan ID + installment ID. | Hai loan/installment ID khác nhau. |
| Phí định kỳ | Cùng account ID + fee code + billing period. | Hai account/fee code/kỳ tính riêng. |
| Lãi tiền gửi | Cùng deposit ID + accrual date/period. | Hai deposit ID hoặc hai kỳ hợp lệ. |
| Đáo hạn tiền gửi | Cùng maturity event ID. | Hai deposit ID đáo hạn độc lập. |
| Phí bảo lãnh | Cùng commitment ID + fee period. | Hai cam kết hoặc hai kỳ phí riêng. |
| Journal | Cùng event ID và posting reference. | Hai event ID/journal ID riêng. |
| Tác động số dư | Một lần ghi Nợ/Ghi Có cho nghĩa vụ gốc. | Mỗi nghĩa vụ tác động một lần theo điều khoản. |

### 13.1. Ví dụ retry thu nợ sau timeout

Khoản vay LN-001 có installment INST-06 đến hạn 50 triệu. Batch tạo collection event COL-9001, tài khoản khách đã bị ghi Nợ 50 triệu nhưng phản hồi batch timeout. Batch chạy lại cùng COL-9001.

Kết quả đúng:

- Một lần ghi Nợ tài khoản khách 50 triệu.
- Một lần phân bổ gốc/lãi theo installment.
- Một lần giảm dư nợ/lãi phải thu.
- Lần retry trả trạng thái của COL-9001.
- Không thu thêm 50 triệu và không tạo journal thứ hai.

### 13.2. Ví dụ hai nghĩa vụ thu nợ hợp lệ

Khách có hai khoản vay:

- LN-001 / INST-06: đến hạn 50 triệu.
- LN-002 / INST-03: đến hạn 30 triệu.

Hai installment có mã riêng và cùng được ủy quyền trích nợ. Nếu tài khoản đủ tiền và điều kiện đạt:

- Tổng thu là 80 triệu.
- Mỗi installment có collection event/journal riêng.
- Dư nợ từng khoản giảm theo cấu phần riêng.
- Không coi khoản 30 triệu là retry của khoản 50 triệu.

### 13.3. Ví dụ phí định kỳ cùng ngày

Một khách có tài khoản A và B, mỗi tài khoản có phí quản lý tháng 100.000 VND. Hai fee event khác account ID. Cả hai đều hợp lệ và tổng phí là 200.000 VND. Nếu batch chạy lại, mỗi fee event chỉ được thu một lần.

### 13.4. Không dùng số tiền và ngày làm khóa chống trùng

Hai khoản thu có thể cùng số tiền và cùng ngày nhưng là nghĩa vụ riêng. Một retry có thể dùng message ID khác nhưng cùng obligation ID. Cần dùng obligation ID, fee event ID, interest accrual ID, maturity ID, business date, account/loan/deposit ID và journal reference.

## 14. Timeout, giao dịch pending và kết quả chưa rõ

Timeout trong EOD có thể xảy ra trước hoặc sau khi tiền đã bị trích, lãi đã accrual hoặc journal đã ghi. Cần tra cứu trạng thái gốc trước khi chạy lại.

| Điểm timeout | Dữ liệu cần tra cứu | Xử lý |
|---|---|---|
| Sau khi tính lãi, trước khi ghi journal | Interest run ID, account/deposit/loan ID, số tiền tính. | Kiểm tra kết quả tính và journal; chỉ ghi phần chưa posted. |
| Sau khi journal accrual posted | Journal ID, event ID và GL/subledger. | Không ghi accrual lần hai; xác nhận batch. |
| Sau khi trích nợ khách | Collection ID, payment ID, sao kê và bút toán. | Không thu lại; xác định phân bổ đã hoàn tất chưa. |
| Sau khi thu phí | Fee event ID, debit reference và tax journal. | Không thu lại; hoàn tất trạng thái từ giao dịch gốc. |
| Sau khi đáo hạn/tái tục | Maturity event ID, deposit ID, kỳ mới và journal. | Không tạo kỳ tiền gửi mới lần hai. |
| Sau khi gửi sweep | Transfer ID, debit/credit hai đầu, settlement reference. | Tra cứu trạng thái; không gửi lại lệnh mới khi chưa rõ. |
| Sau khi đóng ngày | Business date, close batch ID, snapshot và trạng thái khóa sổ. | Không đóng lần hai; tiếp tục từ checkpoint hoặc quy trình điều chỉnh. |
| Sau khi mở ngày mới | BOD batch ID, business date và số dư đầu ngày. | Không khởi tạo ngày mới lần hai hoặc reset lại hạn mức sai. |

### 14.1. Phân biệt tính toán xong với đã ghi nhận

Một batch có thể tính ra lãi nhưng chưa tạo journal. Trạng thái calculated không đồng nghĩa posted. Nếu timeout sau bước tính, có thể cần tiếp tục bước posting; nếu journal đã posted, không được tạo journal mới cho cùng accrual event.

### 14.2. Trích nợ không rõ kết quả

Nếu kênh báo timeout sau khi trích nợ, tra cứu tài khoản và collection reference. Nếu đã ghi Nợ, chỉ hoàn tất cập nhật phân bổ. Nếu chưa ghi Nợ nhưng có hold, xác định hold còn hiệu lực trước khi thử lại. Không gửi lệnh thu mới khi trạng thái cũ chưa rõ.

### 14.3. Nghĩa vụ bị trả lại

Nếu thu nợ bị từ chối do thiếu tiền hoặc tài khoản bị hạn chế, cập nhật collection failed/rejected và phần nghĩa vụ còn lại. Lần thu lại phải có attempt ID riêng nhưng cùng obligation ID; chỉ tiền thực thu mới được phân bổ. Phí thu thất bại chỉ áp dụng nếu hợp đồng/biểu phí quy định.

## 15. Đối soát sau EOD và trước BOD

Đối soát cuối ngày phải chứng minh số dư, lãi, phí, nghĩa vụ đến hạn và journal khớp với dữ liệu nguồn.

### 15.1. Đối soát số dư tài khoản

Với từng tài khoản:

\[
ClosingLedger=OpeningLedger+Credits_{posted}-Debits_{posted}+Adjustments
\]

Đối chiếu với số dư cuối ngày của core banking và sao kê. Hold/phong tỏa phải đối chiếu riêng để tính available; không trừ hold vào ledger nếu bản chất chỉ là giữ chỗ.

### 15.2. Đối soát lãi

- Tổng lãi accrual theo tài khoản/khoản vay/tiền gửi khớp bảng tính.
- Lãi suất, day-count basis và số ngày khớp hợp đồng.
- Giao dịch thay đổi số dư dùng đúng ngày giá trị.
- Lãi đã trả không còn nằm trong accrued payable.
- Lãi đã thu làm giảm interest receivable, không ghi thu nhập lần hai.
- Điều chỉnh lãi có mã và phê duyệt.
- Khoản nợ phải dừng dự thu được xử lý theo chính sách.

### 15.3. Đối soát phí và thuế

- Mỗi fee event có fee code, cơ sở tính, kỳ và trạng thái.
- Phí thu một lần cho mỗi sự kiện đủ điều kiện.
- Phí miễn/giảm/hoàn có phê duyệt và liên kết sự kiện gốc.
- Thuế áp dụng đúng tax code và cơ sở tính.
- Phí gross/net không bị tính thuế hai lần.
- Khoản phải thu phí khớp số tiền đã thu và còn phải thu.
- Doanh thu nhận trước được phân bổ đúng kỳ nếu áp dụng.

### 15.4. Đối soát nghĩa vụ đến hạn

Đối chiếu danh sách nghĩa vụ dự kiến với kết quả thực tế:

- Đã thu/đã trả đủ.
- Đã thu/đã trả một phần.
- Không đủ tiền.
- Bị từ chối.
- Đang pending/unknown.
- Được miễn/hoãn/cơ cấu.
- Đã hủy theo căn cứ.
- Chuyển sang ngày làm việc tiếp theo.

Mỗi nghĩa vụ chưa hoàn tất phải có owner, tuổi khoản, lý do và thời hạn xử lý.

### 15.5. Đối soát batch và journal

Mỗi batch phải có tổng số đối tượng đầu vào, thành công, thất bại, bỏ qua có lý do, số journal tạo, tổng Nợ/Có và danh sách event ID. Journal phải liên kết về đúng event. Không đối soát chỉ bằng tổng tiền vì hai giao dịch cùng số tiền có thể thuộc hai nghĩa vụ khác nhau.

## 16. Tải cao, độ trễ và tính đúng của số dư

Cuối tháng, cuối quý, ngày trả lương và ngày thu nợ có thể có hàng triệu sự kiện. Mục tiêu nghiệp vụ là hoàn tất đúng thời hạn nhưng không ghi trùng, bỏ sót hoặc dùng sai số dư.

### 16.1. Tính lãi phải nhất quán với snapshot số dư

Mọi tài khoản trong một kỳ tính lãi phải dùng quy tắc ngày giá trị và snapshot đã xác định. Nếu giao dịch đến muộn, cần xác định có điều chỉnh accrual của ngày trước hay xử lý ở kỳ hiện tại theo chính sách. Không lấy snapshot mới hơn cho một phần tài khoản và snapshot cũ cho phần khác mà không ghi rõ mốc.

### 16.2. Không chạy hai batch cùng xử lý một nghĩa vụ

Nếu hai worker/batch cùng đọc một installment đến hạn, chỉ một collection event được phép giữ quyền xử lý/ghi nhận. Sau khi một batch đã thu tiền, batch còn lại phải nhận trạng thái đã xử lý thay vì trích lần nữa.

### 16.3. Tính lãi và thu phí không được phụ thuộc thứ tự record ngẫu nhiên

Cùng một business date, cùng số dư và cùng phiên bản lãi suất/biểu phí phải tạo cùng kết quả. Nếu thứ tự giao dịch ảnh hưởng số dư tính lãi, phải sắp xếp theo ngày giá trị và quy tắc sản phẩm, không theo thứ tự thông điệp đến.

### 16.4. SLA và chỉ số theo dõi

Cần xác định SLA theo từng nhóm:

- Thời gian chốt giao dịch/cut-off.
- Thời gian hoàn tất tính lãi theo sản phẩm.
- Thời gian tính và thu phí định kỳ.
- Thời gian chạy thu nợ/đáo hạn.
- Thời gian tạo journal và cập nhật GL/subledger.
- Thời gian đối soát batch.
- Thời gian mở ngày mới.
- Thời gian tra cứu giao dịch pending/unknown.

Theo dõi P95/P99 batch duration, posting latency, số tài khoản chưa tính lãi, số fee event chưa xử lý, số nghĩa vụ pending, số journal trùng/mất cân đối, số hold chưa giải phóng, tuổi khoản clearing và thời gian mở business date. SLA cụ thể do ngân hàng xác định theo sản phẩm, kênh và khối lượng; không đánh đồng batch đã chạy xong với mọi nghĩa vụ đã settlement.

### 16.5. Kiểm soát số dư khi thu nhiều nghĩa vụ đồng thời

Nếu tài khoản có 100 triệu và hai nghĩa vụ 80 triệu cùng chạy, không để cả hai cùng đọc số dư cũ rồi cùng thu đủ 80 triệu. Áp dụng thứ tự ưu tiên/giữ tiền và kiểm tra khả dụng mới nhất. Nếu chỉ thu được một nghĩa vụ hoặc thu một phần, ghi rõ kết quả của từng obligation ID.

## 17. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Calendar sai phiên bản | Ngày nghỉ/ngày làm việc không khớp lịch đã phê duyệt. | Dừng batch liên quan, xác minh calendar version và chạy điều chỉnh có kiểm soát. |
| Lệnh gửi trước cut-off nhưng ngân hàng nhận sau | Timestamp khác nhau giữa kênh và ngân hàng. | Áp dụng quy tắc nhận/chấp nhận; lưu cả timestamp và lý do phân loại ngày. |
| Nghĩa vụ đến hạn vào ngày nghỉ | Due date rơi vào non-business day. | Áp dụng business-day convention trong hợp đồng và tính lãi đúng khoảng điều chỉnh. |
| Giao dịch pending qua ngày | Hold còn nhưng chưa posted/settled. | Chuyển tiếp trạng thái; không giải phóng hold hoặc ghi Nợ lần hai khi chưa rõ. |
| Lãi tính sai day-count | Dùng 365 thay vì 360/366 hoặc sai số ngày. | Tính lại theo hợp đồng, tạo adjustment có tham chiếu. |
| Lãi dùng sai số dư | Dùng số dư cuối kỳ cho toàn tháng dù có giao dịch giữa kỳ. | Tính theo từng ngày/đoạn số dư và ngày giá trị. |
| Lãi suất thay đổi giữa kỳ | Dùng một mức cho toàn kỳ. | Chia đoạn theo ngày hiệu lực lãi suất. |
| Tất toán trước hạn | Dùng lãi suất đáo hạn thay vì lãi suất rút trước hạn. | Tính lại theo điều kiện sản phẩm và xử lý phần lãi đã trả. |
| Tài khoản không đủ tiền thu nợ | Debit attempt bị từ chối/thu một phần. | Phân bổ số thực thu, giữ phần còn thiếu và áp dụng grace/overdue. |
| Hai nghĩa vụ cùng ngày tranh chấp số dư | Thứ tự chạy làm thay đổi khoản nào được thu. | Áp dụng thứ tự ưu tiên đã quy định; ghi rõ kết quả từng obligation. |
| Phí định kỳ bị thu hai lần | Cùng fee event/kỳ có hai debit. | Giữ một khoản hợp lệ, hoàn/đảo khoản trùng và sửa trạng thái batch. |
| Hai phí hợp lệ bị gộp nhầm | Hai account ID/fee period riêng. | Thu từng fee event theo biểu phí nếu đủ điều kiện. |
| Thuế áp dụng sai dịch vụ | Tax code không khớp fee code. | Điều chỉnh tax code và journal theo quy định. |
| Batch timeout sau journal posted | Không có phản hồi nhưng journal đã có. | Tra cứu journal/event ID; không chạy posting lần hai. |
| Batch chạy một phần | Một số tài khoản đã hoàn tất, số còn lại lỗi. | Resume từ checkpoint; không xử lý lại phần đã posted. |
| Đáo hạn tạo hai kỳ mới | Retry maturity event. | Giữ một kỳ mới, xử lý bản ghi trùng theo quy trình. |
| Lãi đã trả nhưng accrual chưa tất toán | Payable còn dư sau khi trả. | Đối chiếu journal payout và giảm payable đúng số đã trả. |
| Lãi đã thu nhưng receivable còn dư | Thu nợ thành công nhưng không giảm interest receivable. | Liên kết collection event và cập nhật receivable. |
| BOD reset hold/pending | Ngày mới không còn hold của lệnh đang xử lý. | Khôi phục hold theo trạng thái gốc; đối chiếu available. |
| Business date chuyển khi EOD chưa hoàn tất | Một số batch còn running/failed. | Không mở ngày mới ngoài quy trình phê duyệt; xử lý checkpoint và trạng thái. |
| Nghĩa vụ bị miễn sau khi đã thu | Có quyết định miễn/hoàn sau posting. | Tạo refund/adjustment riêng, xử lý thuế và audit trail. |

## 18. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra tính lãi, thu phí và chạy nghĩa vụ theo lịch cuối ngày. Lãi suất, day-count basis, cut-off, calendar, phí, thuế và thứ tự thu phải lấy từ hợp đồng/chính sách có hiệu lực.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Giao dịch có transaction date, posting date và value date khác nhau. | Lưu riêng các mốc; tính lãi theo ngày giá trị/điều khoản, hạch toán theo posting date. |
| AC-02 | Lệnh gửi trước cut-off nhưng ngân hàng tiếp nhận sau cut-off. | Phân loại ngày theo quy tắc kênh/ngân hàng; lưu bằng chứng timestamp. |
| AC-03 | Lệnh chưa đủ phê duyệt tại cut-off. | Không mặc nhiên đưa vào giao dịch đã thực hiện; giữ trạng thái chờ theo quy trình. |
| AC-04 | Due date rơi vào ngày nghỉ. | Áp dụng business-day convention của hợp đồng; tính lãi/thu nợ theo ngày điều chỉnh. |
| AC-05 | Tài khoản tiền gửi có số dư không đổi 1 tỷ, lãi suất 5%, 30/365 ngày. | Tính lãi minh họa 4.109.589,04 VND trước làm tròn/thuế. |
| AC-06 | Số dư thay đổi giữa kỳ. | Chia kỳ theo từng đoạn số dư/ngày giá trị; không áp dụng số dư cuối kỳ cho cả kỳ. |
| AC-07 | Lãi suất thay đổi giữa kỳ. | Áp dụng từng mức từ ngày hiệu lực tương ứng. |
| AC-08 | Tiền gửi có kỳ hạn 2 tỷ, 6%/năm, 90/365 ngày. | Tính lãi minh họa 29.589.041,10 VND trước làm tròn/thuế. |
| AC-09 | Khách tất toán tiền gửi trước hạn. | Áp dụng lãi suất rút trước hạn; điều chỉnh lãi đã trả/accrual theo hợp đồng. |
| AC-10 | Tiền gửi đáo hạn tái tục gốc. | Tất toán kỳ cũ và tạo đúng một kỳ mới với lãi suất/ngày đáo hạn mới. |
| AC-11 | Tiền gửi tái tục cả gốc và lãi. | Cộng lãi vào gốc mới đúng điều kiện; không vừa trả lãi vừa cộng vào gốc. |
| AC-12 | Khoản vay dư nợ 500 triệu, 10%/năm, 30/365 ngày. | Tính lãi minh họa 4.109.589,04 VND trước làm tròn/điều chỉnh. |
| AC-13 | Khách trả gốc giữa kỳ. | Giảm cơ sở tính lãi từ value date hiệu lực; tính lãi theo dư nợ từng đoạn. |
| AC-14 | Thu nợ tự động đủ tiền. | Thu đúng gốc/lãi/phí theo waterfall; cập nhật installment và dư nợ. |
| AC-15 | Thu nợ tự động không đủ tiền. | Thu toàn bộ/một phần theo hợp đồng; ghi phần thiếu, grace/overdue và lịch xử lý. |
| AC-16 | Tài khoản dùng thấu chi 100 triệu trong 10 ngày, lãi 12%/năm, 10/365. | Tính lãi minh họa 328.767,12 VND. |
| AC-17 | Phí chuyển tiền theo tỷ lệ có min/max. | Tính đúng phí tối thiểu/tối đa và phiên bản biểu phí ngày giao dịch. |
| AC-18 | Phí định kỳ tháng của một tài khoản. | Tạo một fee event cho account/fee code/kỳ; batch rerun không thu lần hai. |
| AC-19 | Hai tài khoản độc lập cùng có phí tháng 100.000. | Tạo hai fee event riêng và thu tổng 200.000 nếu đủ điều kiện. |
| AC-20 | Phí trước thuế 100.000, thuế giả định 10%. | Tách phí 100.000, thuế 10.000 và tổng thu 110.000. |
| AC-21 | Phí tổng 110.000 đã gồm thuế giả định 10%. | Tách net 100.000 và thuế 10.000; không cộng thuế lần hai. |
| AC-22 | Phí được miễn/giảm hoặc hoàn sau khi thu. | Có căn cứ/phê duyệt; tạo trạng thái hoặc journal hoàn riêng liên kết fee event gốc. |
| AC-23 | Ngày cuối tháng/quý/năm có batch accrual bổ sung. | Chạy đúng loại batch/kỳ; không ghi accrual trùng khi rerun. |
| AC-24 | Hai nghĩa vụ thu nợ 50 triệu và 30 triệu cùng đến hạn. | Hai obligation ID được xử lý riêng; tổng thu 80 triệu nếu đủ tiền và điều kiện. |
| AC-25 | Cùng collection event gửi lại sau timeout. | Một lần trích nợ và một lần phân bổ; retry trả trạng thái event gốc. |
| AC-26 | Maturity event timeout sau khi kỳ mới đã được tạo. | Không tạo khoản tiền gửi/kỳ mới thứ hai; tra cứu maturity ID. |
| AC-27 | Batch EOD lỗi một phần sau khi một số journal đã posted. | Resume từ checkpoint; không ghi lại journal đã thành công. |
| AC-28 | Batch đóng ngày timeout sau khi đã khóa business date. | Tra cứu close batch ID; không đóng lại hoặc chuyển ngày lần hai. |
| AC-29 | Tải cao với nhiều tài khoản/nghĩa vụ đồng thời. | Không bỏ sót/ghi trùng, số dư và hạn mức nhất quán; P95/P99 đạt SLA đã thỏa thuận. |
| AC-30 | Đối soát cuối ngày và mở ngày mới. | Ledger, accrual, phí, nghĩa vụ, GL/subledger và pending khớp; hold/unknown chuyển tiếp đúng; BOD chỉ mở sau điều kiện đóng ngày. |

Mỗi ca nghiệm thu cần lưu business date, calendar version, cut-off, account/deposit/loan ID, obligation ID, fee event ID, interest run ID, số dư và dư nợ đầu/cuối, lãi suất, day-count basis, số ngày, phí/thuế, journal ID, posting date, value date, trạng thái batch, checkpoint và kết quả đối soát. Với retry, phải chứng minh cùng event ID chỉ tạo một lần thu/chi hoặc một journal. Với hai nghĩa vụ độc lập, phải chứng minh có hai ID/căn cứ riêng và cả hai được xử lý theo lịch.

## 19. Checklist rà soát EOD

- Business date hiện tại là ngày nào?
- Calendar và phiên bản lịch nào áp dụng?
- Cut-off theo từng kênh/đồng tiền là mấy giờ?
- Giao dịch được phân loại theo thời điểm tạo, tiếp nhận hay chấp nhận?
- Transaction date, posting date, value date và settlement date đã tách chưa?
- Nghĩa vụ đến hạn rơi vào ngày nghỉ được điều chỉnh theo điều khoản nào?
- Số dư tính lãi là ledger, daily closing balance hay cơ sở khác?
- Lãi suất, bậc lãi và ngày hiệu lực đã đúng chưa?
- Day-count basis và quy tắc làm tròn đã đúng chưa?
- Giao dịch thay đổi số dư giữa kỳ đã được chia đoạn chưa?
- Lãi accrual đã tách khỏi trả lãi chưa?
- Phí định kỳ và phí theo giao dịch dùng đúng fee event chưa?
- Thuế đã gắn đúng fee code/tax code và gross/net chưa?
- Thu nợ đã phân bổ đúng gốc/lãi/phí theo waterfall chưa?
- Tài khoản trích nợ có đủ số dư khả dụng không?
- Nghĩa vụ thiếu tiền đã ghi phần còn thiếu và trạng thái xử lý chưa?
- Đáo hạn tiền gửi đã áp dụng đúng chỉ thị tái tục/tất toán chưa?
- Mỗi obligation ID, fee event ID, maturity ID chỉ được xử lý một lần chưa?
- Batch có checkpoint và trạng thái cho phần đã/ chưa hoàn tất không?
- Retry có được tra cứu theo event ID trước khi chạy lại không?
- Có hai nghĩa vụ hợp lệ cùng ngày bị gộp nhầm không?
- Journal accrual, thu/chi và clearing có cân đối không?
- GL/subledger/sao kê và số dư cuối ngày có khớp không?
- Pending/unknown có owner, tuổi khoản và hạn xử lý không?
- EOD đã đạt điều kiện đóng ngày và BOD mới được phép mở chưa?

Tính lãi, thu phí và chạy nghĩa vụ cuối ngày phải dựa trên đúng business date, calendar, cut-off, ngày giá trị và phiên bản điều khoản. Accrual ghi nhận lãi/phí đã phát sinh; thu hoặc trả là sự kiện tiền riêng. Nghĩa vụ đến hạn phải có mã duy nhất, quy tắc ưu tiên, kiểm tra số dư khả dụng và cách xử lý thiếu tiền. Retry cùng một event chỉ tạo một tác động tài chính, còn hai nghĩa vụ hợp lệ có ID riêng phải được xử lý riêng. Đối soát batch, journal, GL/subledger, hold và sao kê là điều kiện để đóng ngày và mở ngày kế tiếp an toàn.

