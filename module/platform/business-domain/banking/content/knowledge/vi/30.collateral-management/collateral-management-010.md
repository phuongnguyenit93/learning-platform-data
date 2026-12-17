# Thực hành đối chiếu dư nợ với danh mục tài sản đang ràng buộc

Khi một khoản vay được bảo đảm bằng tài sản, ngân hàng phải biết khoản nghĩa vụ nào đang được bảo đảm bằng tài sản nào, giá trị nào được phép tính, phần giá trị đã phân bổ là bao nhiêu và tình trạng ràng buộc pháp lý còn hiệu lực hay không. Danh mục tài sản bảo đảm không chỉ là danh sách tài sản khách hàng đã nộp; đó là tập hợp hồ sơ quyền sở hữu, định giá, hợp đồng bảo đảm, đăng ký, thứ tự ưu tiên, nghĩa vụ được bảo đảm và trạng thái quản lý.

**Đối chiếu dư nợ với danh mục tài sản đang ràng buộc phải nối được từng khoản nghĩa vụ với đúng tài sản và đúng phần giá trị được phép tính.** Không lấy tổng giá trị định giá của mọi tài sản rồi so sánh trực tiếp với tổng dư nợ nếu có tài sản chưa hoàn tất ràng buộc, tài sản đã bảo đảm nghĩa vụ khác, quyền ưu tiên của bên thứ ba hoặc giới hạn phân bổ. Giá trị định giá, giá trị đủ điều kiện sau khấu trừ, giá trị đã phân bổ và giá trị còn khả dụng là các chỉ tiêu khác nhau.

Bài này hướng dẫn thực hành đối chiếu dư nợ với danh mục tài sản đang ràng buộc: xác định nghĩa vụ được bảo đảm, tính giá trị tài sản đủ điều kiện, phân bổ tài sản cho một hoặc nhiều khoản vay, theo dõi thay đổi giá trị và dư nợ, xử lý tài sản dùng chung, giải chấp, thay thế và xử lý khi khách hàng vi phạm. Các tỷ lệ khấu trừ, tỷ lệ bảo đảm, thứ tự ưu tiên và quyền xử lý tài sản trong ví dụ là giả định minh họa; phải áp dụng hợp đồng, hồ sơ đăng ký, chính sách tín dụng và quy định pháp luật có hiệu lực.

## 1. Phân biệt dư nợ, nghĩa vụ được bảo đảm và danh mục tài sản

Một khách hàng có thể có nhiều khoản vay, nhiều hạn mức và nhiều tài sản bảo đảm. Không phải mọi nghĩa vụ của khách hàng đều tự động được bảo đảm bằng mọi tài sản. Phạm vi bảo đảm phải được xác định trong hợp đồng và hồ sơ pháp lý.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Khách hàng/CIF | Chủ thể có quan hệ tín dụng với ngân hàng. | CIF-001. |
| Khoản vay/facility | Nghĩa vụ hoặc hạn mức tín dụng theo hợp đồng. | Vay mua nhà, vay vốn lưu động. |
| Dư nợ gốc | Phần vốn đã giải ngân và chưa thu hồi. | 1,2 tỷ VND. |
| Nghĩa vụ được bảo đảm | Các khoản mà tài sản được dùng để bảo đảm theo hợp đồng. | Gốc, lãi, phí và nghĩa vụ khác nếu hợp đồng quy định. |
| Tài sản bảo đảm | Tài sản hoặc quyền tài sản được dùng để bảo đảm. | Nhà ở, máy móc, tiền gửi có kỳ hạn. |
| Hồ sơ bảo đảm | Chứng từ chứng minh quyền, hợp đồng và tình trạng ràng buộc. | Hợp đồng thế chấp, đăng ký biện pháp bảo đảm. |
| Giá trị định giá | Giá trị tài sản tại một thời điểm theo kết quả định giá. | Nhà được định giá 2,5 tỷ VND. |
| Giá trị đủ điều kiện | Giá trị sau haircut, khấu trừ quyền ưu tiên và giới hạn chính sách. | 1,75 tỷ VND. |
| Giá trị phân bổ | Phần giá trị đủ điều kiện được gắn với một nghĩa vụ hoặc pool nghĩa vụ. | 1,5 tỷ VND phân bổ cho khoản vay A. |
| Giá trị còn khả dụng | Phần giá trị có thể phân bổ thêm nếu pháp lý và hợp đồng cho phép. | 250 triệu VND chưa phân bổ. |

### 1.1. Không nhầm tổng dư nợ với dư nợ được bảo đảm

Ví dụ khách hàng có ba khoản:

- Khoản vay A được bảo đảm bằng nhà ở.
- Khoản vay B được bảo đảm bằng máy móc.
- Khoản vay C là khoản vay tín chấp, không có tài sản bảo đảm.

Khi đối chiếu danh mục tài sản bảo đảm, chỉ cộng nghĩa vụ được bảo đảm theo phạm vi hợp đồng. Khoản C vẫn nằm trong tổng dư nợ khách hàng nhưng không được tự ý đưa vào mẫu số của tỷ lệ bảo đảm bằng tài sản A và B. Ngược lại, nếu hợp đồng bảo đảm quy định tài sản bảo đảm cho nhiều nghĩa vụ hiện tại và tương lai, cần tổng hợp đúng toàn bộ nghĩa vụ nằm trong phạm vi đó.

### 1.2. Nghĩa vụ được bảo đảm có thể lớn hơn dư nợ gốc

Tùy hợp đồng, phạm vi nghĩa vụ được bảo đảm có thể bao gồm:

- Dư nợ gốc đã giải ngân.
- Lãi trong hạn và lãi quá hạn đã phát sinh.
- Phí, chi phí hợp lệ liên quan đến khoản vay.
- Nghĩa vụ thanh toán khác được mô tả trong hợp đồng.
- Nghĩa vụ phát sinh từ hạn mức chưa giải ngân hoặc cam kết tín dụng, nếu hợp đồng bảo đảm bao phủ.

Không tự động cộng mọi khoản phí hoặc mọi cam kết vào nghĩa vụ được bảo đảm. Cần đọc đúng phạm vi bảo đảm và quy tắc tính exposure của ngân hàng.

## 2. Hồ sơ và mã định danh cần có

Để đối chiếu, mỗi tài sản và mỗi nghĩa vụ phải có mã định danh ổn định và quan hệ liên kết kiểm tra được.

| Mã/dữ liệu | Phạm vi | Nội dung cần lưu |
|---|---|---|
| CIF | Khách hàng | Chủ thể vay, chủ sở hữu tài sản, bên bảo đảm hoặc bên bảo lãnh. |
| Mã khoản vay/facility | Nghĩa vụ tín dụng | Hợp đồng, đồng tiền, dư nợ, lãi, phí, thời hạn và trạng thái. |
| Mã tài sản | Một tài sản | Loại tài sản, mô tả, vị trí, số nhận diện và chủ sở hữu. |
| Mã hồ sơ định giá | Một lần định giá | Giá trị, ngày định giá, phương pháp, đơn vị định giá và hiệu lực. |
| Mã hợp đồng bảo đảm | Một thỏa thuận bảo đảm | Bên bảo đảm, bên nhận bảo đảm, nghĩa vụ được bảo đảm, phạm vi và điều kiện. |
| Mã đăng ký | Hồ sơ đăng ký/biện pháp bảo đảm | Cơ quan/đơn vị tiếp nhận, thời điểm, tình trạng và nội dung đăng ký. |
| Mã phân bổ | Quan hệ tài sản-nghĩa vụ | Giá trị phân bổ, tỷ lệ, thứ tự ưu tiên và thời gian hiệu lực. |
| Mã bảo hiểm | Tài sản có yêu cầu bảo hiểm | Doanh nghiệp bảo hiểm, số hợp đồng, thời hạn, số tiền bảo hiểm và bên thụ hưởng. |
| Mã yêu cầu giải chấp | Một yêu cầu giải phóng ràng buộc | Phạm vi tài sản, nghĩa vụ liên quan, phê duyệt và kết quả đăng ký giải chấp. |

### 2.1. Hồ sơ tài sản

Tối thiểu cần xác định:

- Chủ sở hữu và căn cứ quyền sở hữu/quyền sử dụng.
- Mô tả tài sản đủ để phân biệt với tài sản khác.
- Địa chỉ, vị trí, số thửa/số đăng ký hoặc số serial tùy loại tài sản.
- Tình trạng vật lý, tình trạng sử dụng và khả năng thanh khoản.
- Giá trị định giá, ngày định giá và phương pháp định giá.
- Tài sản có đang bị cầm cố, thế chấp, phong tỏa hoặc tranh chấp không.
- Hợp đồng bảo đảm và phạm vi nghĩa vụ.
- Tình trạng ký, công chứng/chứng thực, đăng ký hoặc hoàn tất thủ tục có liên quan.
- Bảo hiểm, bảo quản và điều kiện kiểm tra định kỳ nếu áp dụng.

### 2.2. Hồ sơ khoản vay

Đối với từng khoản vay, cần lấy:

- Mã khoản vay và mã facility.
- Dư nợ gốc tại thời điểm đối chiếu.
- Lãi đã phát sinh và chưa thu.
- Phí/chi phí thuộc phạm vi bảo đảm.
- Nghĩa vụ quá hạn và nghĩa vụ dự kiến đến hạn.
- Hạn mức đã cấp, đã giải ngân và phần chưa giải ngân.
- Các tài sản được liên kết trong hợp đồng bảo đảm.
- Điều kiện giải ngân, điều kiện duy trì và sự kiện vi phạm.
- Trạng thái xử lý tài sản nếu đã phát sinh nợ xấu/vi phạm.

### 2.3. Mã tài sản không thay thế mã hồ sơ pháp lý

Một căn nhà có thể có nhiều chứng từ, lần định giá và hợp đồng bảo đảm. Tất cả cần liên kết về cùng mã tài sản nhưng vẫn lưu phiên bản và hiệu lực riêng. Không tạo tài sản mới chỉ vì có lần định giá mới; cũng không ghi đè kết quả định giá cũ vì cần truy vết giá trị đã dùng khi phê duyệt.

## 3. Phân loại tài sản và cách xác định giá trị

Các loại tài sản có đặc điểm định giá, thanh khoản, pháp lý và rủi ro khác nhau. Tỷ lệ haircut và giới hạn tính giá trị phải theo chính sách của ngân hàng.

| Loại tài sản | Dữ liệu quan trọng | Rủi ro cần kiểm tra |
|---|---|---|
| Bất động sản | Quyền sở hữu/sử dụng, vị trí, diện tích, hiện trạng, quy hoạch và định giá. | Tranh chấp, quy hoạch, thanh khoản, đồng sở hữu, quyền ưu tiên. |
| Tiền gửi/phong tỏa | Số dư, đồng tiền, kỳ hạn, chủ tài khoản, điều kiện cầm cố/phong tỏa. | Rút trước hạn, biến động tỷ giá, quyền cấn trừ và hiệu lực phong tỏa. |
| Máy móc/thiết bị | Serial, model, năm sản xuất, tình trạng, vị trí, hóa đơn và định giá. | Hao mòn, di chuyển, lỗi thời, bảo trì và khả năng bán lại. |
| Hàng tồn kho | Chủng loại, số lượng, chất lượng, kho lưu giữ và kiểm kê. | Hư hỏng, giảm giá, luân chuyển, thất thoát và quyền sở hữu. |
| Phương tiện | Số khung/số máy, đăng ký, chủ sở hữu, tình trạng và bảo hiểm. | Khấu hao, tai nạn, hạn chế chuyển nhượng và tranh chấp. |
| Chứng khoán | Mã chứng khoán, số lượng, tài khoản lưu ký và giá thị trường. | Biến động giá, thanh khoản, hạn chế giao dịch và tập trung. |
| Quyền tài sản/khoản phải thu | Hợp đồng, bên phải trả, thời hạn, điều kiện chuyển nhượng và xác nhận. | Khả năng thu hồi, tranh chấp, bù trừ và rủi ro bên có nghĩa vụ. |
| Bảo lãnh của bên thứ ba | Theo dõi riêng chủ thể bảo lãnh, năng lực tài chính và phạm vi cam kết; không cộng vào giá trị tài sản vật chất/quyền tài sản. | Hiệu lực, giới hạn nghĩa vụ và khả năng thực hiện bảo lãnh. |

Bảo lãnh của bên thứ ba là biện pháp hỗ trợ tín dụng/cam kết của một chủ thể khác, không phải giá trị tài sản bảo đảm để cộng vào tổng giá trị định giá. Nếu ngân hàng chấp nhận bảo lãnh, cần theo dõi riêng nghĩa vụ bảo lãnh, giới hạn, hiệu lực và khả năng thực hiện; không cộng giá trị tài chính của bên bảo lãnh vào coverage của tài sản cầm cố/thế chấp.

### 3.1. Giá trị định giá không phải giá trị được phép tính

Giá trị định giá là kết quả đánh giá tại một thời điểm. Giá trị đủ điều kiện còn phải xem xét:

- Haircut theo loại tài sản và rủi ro.
- Quyền ưu tiên của bên khác và khoản nợ có thứ tự cao hơn.
- Chi phí xử lý/thu hồi nếu chính sách yêu cầu khấu trừ.
- Tính pháp lý và hiệu lực của ràng buộc.
- Tỷ giá quy đổi nếu tài sản và khoản vay khác đồng tiền.
- Giới hạn tập trung hoặc giới hạn theo loại tài sản.
- Thời hạn và chất lượng chứng từ định giá.

Tài sản chưa hoàn tất ràng buộc có thể được theo dõi trong danh mục đề xuất nhưng không được coi là tài sản bảo đảm đã đủ điều kiện cho đến khi đáp ứng yêu cầu pháp lý và chính sách.

### 3.2. Công thức giá trị đủ điều kiện

Công thức minh họa:

\[
V_{\text{eligible}}
=
\max(0,\ V_{\text{appraisal}}\times(1-h)-C_{\text{senior}}-C_{\text{cost}})
\]

Trong đó:

- \(V_{\text{appraisal}}\): giá trị định giá hiện hành.
- \(h\): tỷ lệ haircut.
- \(C_{\text{senior}}\): nghĩa vụ ưu tiên cao hơn hoặc khoản phải trừ theo chính sách.
- \(C_{\text{cost}}\): chi phí xử lý/thu hồi được khấu trừ nếu chính sách quy định.

Nếu tài sản định giá bằng ngoại tệ, cần quy đổi sang đồng tiền báo cáo bằng tỷ giá được ngân hàng chấp nhận và áp dụng biên an toàn phù hợp. Không lấy tỷ giá bán lẻ bất kỳ để thay thế tỷ giá định giá tài sản.

### 3.3. Ví dụ haircut

Một máy móc được định giá 1 tỷ VND. Chính sách giả định haircut 40%, chưa có quyền ưu tiên hoặc chi phí cần khấu trừ:

\[
1.000.000.000\times(1-40\%)=600.000.000\ \text{VND}
\]

Giá trị được tính cho mục đích bảo đảm là 600 triệu đồng, không phải 1 tỷ đồng. Nếu tài sản đã có nghĩa vụ ưu tiên 100 triệu đồng phải khấu trừ sau haircut, giá trị đủ điều kiện còn 500 triệu đồng theo công thức giả định.

## 4. Dư nợ và exposure dùng để đối chiếu

Không chỉ lấy dư nợ gốc nếu hợp đồng bảo đảm bao gồm cả lãi, phí hoặc nghĩa vụ khác.

Gọi:

- \(P\): dư nợ gốc.
- \(I\): lãi đã phát sinh thuộc phạm vi bảo đảm.
- \(F\): phí/chi phí thuộc phạm vi bảo đảm.
- \(O\): nghĩa vụ khác được bảo đảm theo hợp đồng.
- \(E\): tổng nghĩa vụ được bảo đảm.

\[
E=P+I+F+O
\]

Nếu có nhiều khoản vay được cùng một tài sản bảo đảm, phải tính exposure theo đúng phạm vi hợp đồng và pool nghĩa vụ. Không cộng trùng một nghĩa vụ ở nhiều facility nếu đó là cùng một khoản nợ được thể hiện ở nhiều sổ theo dõi.

### 4.1. Ví dụ tính exposure

| Khoản mục | Khoản vay A | Khoản vay B |
|---|---:|---:|
| Dư nợ gốc | 1.200 triệu | 600 triệu |
| Lãi phát sinh thuộc phạm vi bảo đảm | 30 triệu | 15 triệu |
| Phí/chi phí thuộc phạm vi bảo đảm | 5 triệu | 0 |
| Nghĩa vụ khác | 0 | 0 |
| **Exposure** | **1.235 triệu** | **615 triệu** |

Tổng dư nợ gốc là 1.800 triệu đồng. Tổng exposure là 1.850 triệu đồng. Chênh lệch 50 triệu đồng là lãi và phí thuộc phạm vi bảo đảm trong ví dụ.

Nếu hợp đồng chỉ bảo đảm gốc, mẫu số phải theo phạm vi đó. Nếu hợp đồng bao gồm gốc, lãi và phí hợp lệ, phải tính đầy đủ các khoản tương ứng.

### 4.2. Hạn mức chưa giải ngân

Hạn mức chưa giải ngân không phải dư nợ gốc. Tuy nhiên, nếu hợp đồng bảo đảm bao phủ nghĩa vụ từ cam kết tín dụng hoặc ngân hàng phải dành tài sản cho toàn bộ facility, exposure/giá trị bảo đảm cần tính theo chính sách và phạm vi cam kết. Không tự cộng toàn bộ hạn mức chưa giải ngân vào dư nợ; cũng không bỏ qua nghĩa vụ cam kết nếu hợp đồng bảo đảm yêu cầu.

### 4.3. Nghĩa vụ quá hạn

Khi khoản vay quá hạn, exposure có thể thay đổi do gốc đến hạn, lãi quá hạn, phí và chi phí thu hồi thuộc phạm vi bảo đảm. Cần cập nhật đúng ngày tính và phân loại. Không dùng dư nợ cuối tháng trước nếu đã có trả nợ, giải ngân hoặc phát sinh lãi sau ngày đó.

## 5. Tính tỷ lệ bảo đảm và LTV

Hai chỉ tiêu thường được dùng để so sánh:

\[
\text{Coverage Ratio}
=
\frac{\text{Giá trị tài sản đủ điều kiện đã phân bổ}}
{\text{Exposure được bảo đảm}}
\times 100\%
\]

\[
\text{LTV}
=
\frac{\text{Exposure được bảo đảm}}
{\text{Giá trị tài sản đủ điều kiện đã phân bổ}}
\times 100\%
\]

Coverage Ratio càng cao thì phần giá trị bảo đảm so với nghĩa vụ càng lớn. LTV càng thấp thì tỷ lệ nghĩa vụ trên giá trị tài sản càng thấp. Hai chỉ tiêu là nghịch đảo nếu dùng cùng tử số/mẫu số và cùng phạm vi.

Ví dụ chính sách giả định yêu cầu coverage tối thiểu 120%. Điều này tương đương LTV tối đa khoảng 83,33% nếu không có giới hạn hoặc điều chỉnh khác. Đây chỉ là ngưỡng minh họa, không phải tỷ lệ chung cho mọi loại tài sản hoặc sản phẩm.

### 5.1. Không dùng tổng giá trị định giá để tính coverage

Coverage phải dùng giá trị đủ điều kiện đã phân bổ cho đúng nghĩa vụ. Không dùng:

- Tài sản mới đề xuất nhưng chưa được ngân hàng chấp nhận.
- Tài sản chưa hoàn tất hợp đồng/đăng ký theo yêu cầu.
- Giá trị đã bị phân bổ cho nghĩa vụ khác.
- Phần tài sản có quyền ưu tiên cao hơn chưa được trừ.
- Giá trị định giá hết hiệu lực nếu chính sách yêu cầu định giá mới.
- Phần tài sản bị loại trừ do tranh chấp, hư hỏng hoặc hạn chế pháp lý.

### 5.2. Tính coverage theo từng khoản vay và theo pool

Nếu hợp đồng bảo đảm một tài sản cho một khoản vay, tính coverage theo khoản vay đó. Nếu hợp đồng bảo đảm chung cho nhiều nghĩa vụ trong một pool, tính theo tổng exposure của pool và giá trị tài sản hợp lệ của pool. Không vừa tính toàn bộ giá trị tài sản cho từng khoản riêng, vừa cộng các kết quả đó thành tổng coverage.

## 6. Thực hành đối chiếu một khách hàng có nhiều khoản vay và nhiều tài sản

Dữ kiện giả định tại ngày đối chiếu T:

**Nghĩa vụ tín dụng**

| Khoản vay | Dư nợ gốc | Lãi thuộc phạm vi bảo đảm | Phí thuộc phạm vi bảo đảm | Exposure |
|---|---:|---:|---:|---:|
| A – vay mua nhà | 1.200 triệu | 30 triệu | 5 triệu | 1.235 triệu |
| B – vay vốn kinh doanh | 600 triệu | 15 triệu | 0 | 615 triệu |
| **Tổng** | **1.800 triệu** | **45 triệu** | **5 triệu** | **1.850 triệu** |

**Danh mục tài sản**

| Mã tài sản | Loại tài sản | Giá trị định giá | Haircut giả định | Giá trị đủ điều kiện |
|---|---|---:|---:|---:|
| TS-01 | Nhà ở | 2.500 triệu | 30% | 1.750 triệu |
| TS-02 | Máy móc | 1.000 triệu | 40% | 600 triệu |
| TS-03 | Tiền gửi có kỳ hạn được phong tỏa | 400 triệu | 5% | 380 triệu |
| **Tổng** |  | **3.900 triệu** |  | **2.730 triệu** |

Giả định các tài sản đã hoàn tất điều kiện pháp lý, không có quyền ưu tiên phải khấu trừ thêm và chính sách yêu cầu coverage tối thiểu 120% cho từng khoản vay.

### 6.1. Xác định giá trị bảo đảm tối thiểu

Khoản vay A:

\[
1.235\times120\%=1.482\ \text{triệu VND}
\]

Khoản vay B:

\[
615\times120\%=738\ \text{triệu VND}
\]

Tổng giá trị bảo đảm tối thiểu cho hai khoản là 2.220 triệu đồng nếu mỗi khoản được quản lý độc lập và không có yêu cầu bổ sung khác.

### 6.2. Phân bổ tài sản

Giả sử hợp đồng và hồ sơ cho phép phân bổ như sau:

| Khoản vay | Tài sản | Giá trị đủ điều kiện của tài sản | Giá trị phân bổ |
|---|---|---:|---:|
| A | TS-01 – Nhà ở | 1.750 triệu | 1.500 triệu |
| B | TS-02 – Máy móc | 600 triệu | 600 triệu |
| B | TS-03 – Tiền gửi | 380 triệu | 138 triệu |
| **Tổng phân bổ** |  |  | **2.238 triệu** |

Phần chưa phân bổ theo giá trị đủ điều kiện:

- TS-01 còn 250 triệu đồng.
- TS-03 còn 242 triệu đồng.
- TS-02 đã phân bổ hết 600 triệu đồng.
- Tổng phần chưa phân bổ là 492 triệu đồng.

Phần chưa phân bổ chỉ được coi là còn khả dụng nếu hợp đồng, đăng ký, thứ tự ưu tiên và chính sách cho phép phân bổ thêm. Nếu tài sản đã bảo đảm chung cho toàn bộ nghĩa vụ hoặc không thể tách phần quyền bảo đảm, không tự coi phần giá trị còn lại là tài sản tự do.

Giá trị phân bổ trong bảng là cách phân tích quản trị coverage. Với tài sản không thể chia tách về mặt vật lý hoặc pháp lý, việc phân bổ nội bộ không tự tạo ra quyền ưu tiên riêng cho từng phần giá trị; phải đọc hợp đồng bảo đảm và quản lý tài sản theo pool nếu quyền bảo đảm bao trùm toàn bộ tài sản.

### 6.3. Kết quả coverage

| Khoản vay | Exposure | Giá trị phân bổ | Coverage | Mức yêu cầu |
|---|---:|---:|---:|---:|
| A | 1.235 triệu | 1.500 triệu | 121,46% | 120% |
| B | 615 triệu | 738 triệu | 120,00% | 120% |
| **Tổng** | **1.850 triệu** | **2.238 triệu** | **121,00%** | Theo từng khoản |

Cả hai khoản đạt ngưỡng giả định. Khoản A có phần đệm khoảng 18 triệu đồng so với mức bảo đảm tối thiểu 1.482 triệu đồng. Khoản B vừa đúng ngưỡng, không có phần đệm.

### 6.4. Kết luận đối chiếu

Tại ngày T:

- Tổng dư nợ gốc: 1.800 triệu đồng.
- Tổng exposure được bảo đảm: 1.850 triệu đồng.
- Tổng giá trị đủ điều kiện của danh mục: 2.730 triệu đồng.
- Tổng giá trị đã phân bổ: 2.238 triệu đồng.
- Tổng giá trị chưa phân bổ: 492 triệu đồng, còn phải kiểm tra quyền phân bổ.
- Coverage của A: 121,46%.
- Coverage của B: 120,00%.
- Không được cộng toàn bộ 2.730 triệu đồng vào cả A và B vì sẽ tính trùng tài sản.

## 7. Tài sản bảo đảm dùng chung và phân bổ nhiều nghĩa vụ

Một tài sản có thể bảo đảm nhiều nghĩa vụ nếu hợp đồng và pháp luật cho phép. Một khoản vay cũng có thể được bảo đảm bằng nhiều tài sản. Quan hệ này thường là nhiều-nhiều, nhưng giá trị không được nhân lên khi lập báo cáo.

### 7.1. Một tài sản bảo đảm nhiều khoản vay

Nếu TS-01 được dùng cho A và B:

- Phải xác định hợp đồng bảo đảm bao phủ A, B hay một pool nghĩa vụ.
- Phải xác định phạm vi và giới hạn giá trị bảo đảm.
- Phải xác định thứ tự ưu tiên và quyền của bên nhận bảo đảm khác.
- Phải phân bổ giá trị theo quy tắc đã duyệt.
- Tổng giá trị phân bổ không được vượt giá trị đủ điều kiện.
- Không giải chấp tài sản chỉ vì một khoản vay đã tất toán nếu khoản khác vẫn được bảo đảm bằng tài sản đó.

### 7.2. Một khoản vay có nhiều tài sản

Nếu A được bảo đảm bằng nhà và tiền gửi:

- Mỗi tài sản có mã riêng, hồ sơ pháp lý riêng và giá trị đủ điều kiện riêng.
- Tổng giá trị phân bổ cho A là tổng phần được chấp nhận theo chính sách.
- Nếu một tài sản hết hiệu lực hoặc bị loại, phải tính lại coverage bằng các tài sản còn hợp lệ.
- Không dùng một giá trị định giá của cả danh mục thay cho hồ sơ từng tài sản.

### 7.3. Phân bổ theo pool

Nếu hợp đồng bảo đảm chung toàn bộ nghĩa vụ hiện tại và tương lai, có thể quản lý theo pool. Báo cáo phải thể hiện:

- Danh sách khoản vay nằm trong pool.
- Danh sách tài sản thuộc pool.
- Tổng exposure thuộc phạm vi bảo đảm.
- Tổng giá trị đủ điều kiện.
- Các giới hạn, quyền ưu tiên và điều kiện rút tài sản.
- Quy tắc phân bổ khi phát sinh khoản vay mới hoặc tất toán một khoản.

Không vừa phân bổ toàn bộ tài sản cho từng khoản vay, vừa tính lại coverage pool trên toàn bộ danh mục. Chọn đúng cấp đối chiếu theo hợp đồng.

## 8. Thứ tự ưu tiên và quyền của bên thứ ba

Giá trị tài sản có thể bị giảm bởi quyền bảo đảm đã tồn tại hoặc quyền ưu tiên của bên khác. Ngân hàng cần xác minh tình trạng pháp lý tại thời điểm nhận bảo đảm và theo dõi thay đổi.

| Tình trạng | Ảnh hưởng |
|---|---|
| Tài sản chưa có ràng buộc khác | Có thể xem xét toàn bộ giá trị đủ điều kiện sau haircut và các khấu trừ chính sách. |
| Tài sản đã bảo đảm cho ngân hàng khác | Phải xác định thứ tự ưu tiên, nghĩa vụ còn lại và quyền của ngân hàng trước. |
| Đồng sở hữu | Cần xác định quyền của từng chủ sở hữu và sự đồng ý cần thiết. |
| Tài sản đang tranh chấp | Có thể không đủ điều kiện nhận hoặc phải loại khỏi giá trị bảo đảm cho đến khi xử lý. |
| Tài sản bị hạn chế chuyển nhượng | Ảnh hưởng khả năng xử lý; áp dụng haircut/loại trừ theo chính sách. |
| Tài sản bảo đảm cho nghĩa vụ của bên thứ ba | Phải xác định bên bảo đảm, bên vay và phạm vi nghĩa vụ được bảo đảm. |
| Đăng ký chưa hoàn tất | Không coi là đã hoàn tất ràng buộc nếu quy định/hợp đồng yêu cầu đăng ký để có hiệu lực hoặc thứ tự ưu tiên. |

### 8.1. Không trừ cùng một nghĩa vụ hai lần

Nếu nghĩa vụ ưu tiên đã được trừ khi xác định giá trị đủ điều kiện, không tiếp tục trừ lần nữa ở bước phân bổ. Báo cáo phải ghi rõ cách tính: giá trị định giá, haircut, khoản ưu tiên, chi phí và giá trị ròng được tính.

### 8.2. Bảo đảm của bên thứ ba

Nếu tài sản thuộc sở hữu người thân hoặc một tổ chức khác:

- Xác minh đúng chủ sở hữu và năng lực ký.
- Kiểm tra quyền định đoạt và sự đồng ý cần thiết.
- Xác định tài sản bảo đảm cho khoản vay của ai.
- Lưu phạm vi nghĩa vụ, giới hạn và điều kiện xử lý.
- Không ghi chủ tài sản thành người vay nếu họ chỉ là bên bảo đảm.

## 9. Tài sản tiền gửi và tác động đến số dư khả dụng

Tiền gửi được dùng làm tài sản bảo đảm thường được phong tỏa hoặc ràng buộc theo hợp đồng. Việc phong tỏa không đồng nghĩa ngân hàng đã thu tiền hoặc khoản vay đã được trả.

Ví dụ khách hàng có tiền gửi 400 triệu VND và dùng toàn bộ làm tài sản bảo đảm:

| Chỉ tiêu | Trước phong tỏa | Sau phong tỏa |
|---|---:|---:|
| Số dư sổ cái tiền gửi | 400 triệu | 400 triệu |
| Số tiền bị phong tỏa | 0 | 400 triệu |
| Số dư khả dụng | 400 triệu | 0 |
| Dư nợ khoản vay | 600 triệu | 600 triệu |
| Giá trị tiền gửi đủ điều kiện (giả định haircut 5%) | Chưa ràng buộc | 380 triệu |

Sau phong tỏa:

- Số dư sổ cái tiền gửi không giảm.
- Số dư khả dụng giảm theo số tiền bị phong tỏa.
- Dư nợ khoản vay không tự giảm.
- Tài sản tiền gửi được ghi nhận là đang ràng buộc theo hợp đồng.
- Ngân hàng chỉ được cấn trừ/thu nợ khi có căn cứ và thực hiện đúng thủ tục.

### 9.1. Giải tỏa tiền gửi bảo đảm

Khi nghĩa vụ được tất toán hoặc tài sản được thay thế hợp lệ:

- Xác minh tất cả nghĩa vụ được bảo đảm đã được xử lý hoặc có tài sản thay thế đủ điều kiện.
- Có phê duyệt giải tỏa theo thẩm quyền.
- Gỡ phong tỏa/ràng buộc theo đúng hồ sơ.
- Số dư sổ cái vẫn là 400 triệu đồng nếu không có khoản thu nợ.
- Số dư khả dụng tăng lại theo số tiền được giải tỏa.

### 9.2. Dùng tiền gửi để thu nợ

Nếu khách hàng vi phạm và hợp đồng cho phép ngân hàng xử lý tiền gửi:

- Xác minh sự kiện vi phạm và quyền xử lý.
- Xác định số tiền được cấn trừ và thứ tự phân bổ gốc, lãi, phí.
- Ghi Nợ tiền gửi/giải tỏa theo thủ tục.
- Ghi Có khoản cho vay hoặc khoản phải thu tương ứng.
- Cập nhật dư nợ, lãi, phí và phần tiền gửi còn lại.
- Đối chiếu số dư sổ cái và số dư khả dụng sau xử lý.

Đây là sự kiện thu hồi nợ bằng tài sản bảo đảm, khác với việc chỉ phong tỏa tiền gửi.

## 10. Theo dõi giá trị tài sản và tái định giá

Giá trị tài sản thay đổi theo thị trường, hao mòn, tình trạng pháp lý và chất lượng tài sản. Ngân hàng cần xác định chu kỳ định giá lại và sự kiện kích hoạt định giá ngoài chu kỳ.

| Sự kiện | Tác động cần đánh giá |
|---|---|
| Đến kỳ định giá định kỳ | Cập nhật giá trị, ngày định giá và coverage. |
| Giá thị trường giảm mạnh | Tính lại giá trị đủ điều kiện và mức thiếu hụt bảo đảm. |
| Tài sản hư hỏng/mất mát | Đánh giá giảm giá trị, bảo hiểm và khả năng xử lý. |
| Thay đổi quy hoạch/pháp lý | Kiểm tra tính hợp lệ và thanh khoản. |
| Tài sản bị di chuyển hoặc thay đổi hiện trạng | Kiểm tra quyền kiểm soát, vị trí và giá trị còn lại. |
| Bảo hiểm hết hạn | Ghi nhận vi phạm điều kiện duy trì và yêu cầu gia hạn. |
| Tỷ giá biến động với tài sản ngoại tệ | Quy đổi lại giá trị bảo đảm theo tỷ giá và biên an toàn. |
| Khoản vay tăng exposure | Tính lại mức bảo đảm cần có. |
| Phát sinh nghĩa vụ mới trong pool | Cập nhật exposure và phân bổ tài sản. |

### 10.1. Ví dụ giá trị tài sản giảm

TS-01 là nhà ở được định giá 2.500 triệu đồng, haircut 30%, giá trị đủ điều kiện ban đầu 1.750 triệu đồng. Phần phân bổ cho khoản A là 1.500 triệu đồng. Tại lần định giá mới, giá trị nhà giảm còn 2.100 triệu đồng:

\[
2.100\times(1-30\%)=1.470\ \text{triệu VND}
\]

Nếu phần tài sản này là nguồn bảo đảm duy nhất cho A, giá trị phân bổ mới tối đa là 1.470 triệu đồng. Exposure A vẫn 1.235 triệu đồng, coverage mới:

\[
1.470/1.235 \approx 119,03\%
\]

Ngưỡng yêu cầu là 120%, nên mức tối thiểu cần có là 1.482 triệu đồng. Thiếu hụt là 12 triệu đồng giá trị bảo đảm đủ điều kiện. Ngân hàng cần xử lý theo hợp đồng: bổ sung tài sản, trả bớt nghĩa vụ, tăng biện pháp bảo đảm hoặc phê duyệt ngoại lệ nếu được phép.

### 10.2. Tài sản tăng giá không tự động tăng hạn mức

Nếu tài sản tăng giá, ngân hàng có thể ghi nhận coverage cải thiện. Tuy nhiên, hạn mức tín dụng không tự tăng theo giá tài sản. Muốn tăng hạn mức phải có thẩm định và phê duyệt riêng theo chính sách.

### 10.3. Giá trị định giá hết hiệu lực

Nếu báo cáo định giá quá thời hạn được chấp nhận, ngân hàng phải đánh dấu giá trị cần cập nhật hoặc không đủ điều kiện dùng cho quyết định mới. Không tiếp tục dùng giá trị cũ chỉ vì hệ thống vẫn có số tiền định giá.

## 11. Haircut, tỷ giá và giới hạn tập trung

Haircut phản ánh mức thận trọng khi quy đổi giá trị tài sản thành giá trị có thể dùng để bảo đảm. Haircut có thể khác nhau theo loại tài sản, thanh khoản, biến động giá và chất lượng pháp lý.

### 11.1. Haircut theo rủi ro

| Yếu tố | Hướng ảnh hưởng |
|---|---|
| Khó thanh lý | Haircut có thể cao hơn. |
| Giá biến động mạnh | Haircut có thể cao hơn hoặc giới hạn tỷ lệ tài trợ. |
| Tài sản dễ hư hỏng | Cần kiểm tra hiện trạng, bảo hiểm và chi phí bảo quản. |
| Tài sản chuyên dùng | Khả năng bán lại hạn chế có thể làm giảm giá trị đủ điều kiện. |
| Chứng từ pháp lý chưa đầy đủ | Có thể loại khỏi danh mục đủ điều kiện cho đến khi hoàn tất. |
| Tài sản ngoại tệ | Cần biên an toàn tỷ giá và theo dõi biến động đồng tiền. |
| Tập trung vào một loại tài sản/địa bàn | Có thể áp dụng giới hạn tập trung bổ sung. |

### 11.2. Tài sản ngoại tệ

Nếu khoản vay bằng VND nhưng tài sản tiền gửi bằng USD, giá trị bảo đảm phải quy đổi theo tỷ giá và quy tắc được chấp nhận tại ngày đối chiếu. Nếu USD giảm giá so với VND, giá trị bảo đảm quy đổi giảm dù số USD không đổi. Không giữ nguyên giá trị VND quy đổi cũ khi tỷ giá đã thay đổi.

### 11.3. Giới hạn tập trung

Danh mục có thể đạt coverage tổng thể nhưng tập trung gần như toàn bộ vào một tài sản hoặc một khu vực. Nếu tài sản đó mất giá hoặc khó xử lý, nhiều khoản vay cùng bị ảnh hưởng. Báo cáo nên thể hiện tỷ trọng theo:

- Loại tài sản.
- Khách hàng/chủ sở hữu.
- Địa bàn.
- Đơn vị định giá.
- Đồng tiền.
- Ngành/người thuê hoặc bên có nghĩa vụ.
- Nhóm rủi ro và mức thanh khoản.

## 12. Tài sản bảo đảm và các trạng thái ràng buộc

Không được dùng một cờ “có tài sản bảo đảm” cho mọi trạng thái. Cần theo dõi quá trình từ đề xuất đến khi ràng buộc được giải phóng.

~~~mermaid
stateDiagram-v2
    [*] --> Proposed: Khách đề xuất tài sản
    Proposed --> DueDiligence: Kiểm tra quyền và hồ sơ
    DueDiligence --> Valuation: Đủ căn cứ định giá
    DueDiligence --> Rejected: Không đủ điều kiện
    Valuation --> Approved: Chấp nhận giá trị
    Approved --> Contracted: Ký hợp đồng bảo đảm
    Contracted --> RegistrationPending: Chờ đăng ký/hoàn tất thủ tục
    RegistrationPending --> Encumbered: Hoàn tất ràng buộc
    RegistrationPending --> Exception: Có sai lệch cần xử lý
    Exception --> Encumbered: Khắc phục và xác nhận
    Encumbered --> Monitored: Theo dõi định kỳ
    Monitored --> Revaluation: Định giá lại
    Revaluation --> Monitored: Cập nhật giá trị
    Monitored --> ReleasePending: Đủ điều kiện xem xét giải chấp
    ReleasePending --> Released: Hoàn tất giải phóng ràng buộc
    Released --> [*]
    Rejected --> [*]
~~~

| Trạng thái | Có được tính vào tài sản đang ràng buộc? |
|---|---|
| Đề xuất | Chưa. |
| Đang kiểm tra pháp lý | Chưa được tính là đã hoàn tất ràng buộc. |
| Đang định giá | Chưa dùng giá trị cuối nếu chưa được chấp nhận. |
| Đã duyệt giá trị | Chưa đủ nếu hợp đồng/đăng ký còn thiếu. |
| Đã ký hợp đồng, chờ đăng ký | Theo dõi là đang hoàn thiện; chỉ tính khi quy định/hợp đồng cho phép. |
| Đã hoàn tất ràng buộc | Có thể tính theo giá trị đủ điều kiện và phạm vi nghĩa vụ. |
| Đang theo dõi | Tiếp tục tính nếu hồ sơ còn hiệu lực. |
| Đang giải chấp | Vẫn theo dõi ràng buộc cho đến khi hoàn tất thủ tục giải phóng. |
| Đã giải chấp | Không còn tính là tài sản đang ràng buộc cho nghĩa vụ đã giải phóng. |

Thời điểm ràng buộc có hiệu lực và thứ tự ưu tiên phải dựa trên loại tài sản, hợp đồng và quy định áp dụng. Không mặc định ngày ký hợp đồng luôn là ngày hoàn tất quyền bảo đảm.

## 13. Thay đổi dư nợ làm thay đổi mức bảo đảm cần có

Dư nợ tăng hoặc giảm sẽ làm thay đổi coverage nếu giá trị tài sản không đổi.

| Sự kiện tín dụng | Tác động exposure | Việc cần làm với tài sản |
|---|---|---|
| Giải ngân thêm | Exposure tăng. | Tính lại coverage trước/sau giải ngân theo điều kiện. |
| Thu gốc | Exposure giảm. | Cập nhật dư nợ; không tự giải chấp nếu chưa đủ điều kiện. |
| Lãi phát sinh | Exposure tăng nếu thuộc phạm vi bảo đảm. | Cập nhật mẫu số và coverage. |
| Phí/chi phí phát sinh | Exposure tăng nếu được bảo đảm. | Kiểm tra điều khoản và tính lại. |
| Cơ cấu/gia hạn | Có thể thay đổi thời hạn và nghĩa vụ. | Kiểm tra hiệu lực bảo đảm, đăng ký và bảo hiểm. |
| Tăng hạn mức chưa giải ngân | Cam kết tăng. | Kiểm tra phạm vi bảo đảm và mức bảo đảm cho cam kết. |
| Tất toán khoản vay | Exposure giảm về 0 khi mọi nghĩa vụ đã xử lý. | Xem xét giải chấp theo phạm vi hợp đồng; tài sản có thể vẫn bảo đảm khoản khác. |
| Chuyển nợ/điều chỉnh | Có thể thay đổi phân loại và exposure. | Đối chiếu nghĩa vụ được bảo đảm và hồ sơ pháp lý. |

### 13.1. Thu nợ không tự động giải chấp

Khách hàng trả hết khoản vay A nhưng tài sản TS-01 còn bảo đảm khoản B theo hợp đồng chung. Ngân hàng không được giải chấp TS-01 chỉ dựa trên dư nợ A bằng 0. Phải kiểm tra toàn bộ nghĩa vụ còn được bảo đảm và điều kiện giải phóng.

### 13.2. Dư nợ tăng sau giải ngân

Trước khi giải ngân thêm, kiểm tra tài sản còn đủ giá trị và hồ sơ bảo đảm còn hiệu lực. Nếu điều kiện yêu cầu coverage tối thiểu sau giải ngân, không thực hiện phần giải ngân làm tỷ lệ xuống dưới ngưỡng trừ khi có phê duyệt ngoại lệ đúng thẩm quyền.

## 14. Bổ sung, thay thế và giải chấp tài sản

Ba nghiệp vụ này có tác động khác nhau đến danh mục tài sản và quyền của ngân hàng.

| Nghiệp vụ | Ý nghĩa | Điều kiện kiểm soát |
|---|---|---|
| Bổ sung tài sản | Thêm tài sản để tăng mức bảo đảm. | Thẩm định, định giá, kiểm tra quyền, ký và hoàn tất ràng buộc. |
| Thay thế tài sản | Gỡ một tài sản và dùng tài sản khác thay cho cùng nghĩa vụ. | Tài sản mới phải đủ điều kiện; không giải phóng tài sản cũ trước khi tài sản mới có hiệu lực nếu không được phép. |
| Giải chấp một phần | Giải phóng một phần quyền bảo đảm hoặc một tài sản trong danh mục. | Phần còn lại phải đáp ứng điều kiện bảo đảm và hợp đồng cho phép. |
| Giải chấp toàn bộ | Chấm dứt ràng buộc sau khi nghĩa vụ được xử lý hoặc có căn cứ hợp lệ. | Xác minh toàn bộ nghĩa vụ và hoàn tất thủ tục pháp lý. |

### 14.1. Bổ sung tài sản

Khi coverage thiếu hụt, khách hàng có thể bổ sung tài sản. Tài sản mới chỉ được tính sau khi:

- Xác minh chủ sở hữu và quyền định đoạt.
- Kiểm tra tranh chấp, quyền ưu tiên và ràng buộc khác.
- Định giá và áp dụng haircut.
- Ký hợp đồng bảo đảm.
- Hoàn tất thủ tục đăng ký/hoàn thiện theo yêu cầu.
- Phân bổ vào đúng khoản vay hoặc pool.

Không cộng tài sản đang đề xuất vào coverage đã hoàn tất.

### 14.2. Thay thế tài sản

Ví dụ khách muốn thay máy móc TS-02 bằng tiền gửi TS-04. Ngân hàng phải xác định:

- TS-04 có đủ điều kiện và giá trị sau haircut không.
- Có hoàn tất phong tỏa và hợp đồng bảo đảm chưa.
- TS-02 đang bảo đảm những khoản vay nào.
- Việc gỡ TS-02 có làm coverage xuống dưới ngưỡng trong khoảng chuyển tiếp không.
- Có phê duyệt thay thế đúng thẩm quyền không.

Chỉ giải phóng TS-02 sau khi TS-04 có hiệu lực và đáp ứng yêu cầu, trừ trường hợp hợp đồng và cấp có thẩm quyền cho phép cách xử lý khác.

### 14.3. Giải chấp một phần

Nếu một khoản vay còn dư nợ, ngân hàng chỉ giải chấp một phần khi hợp đồng cho phép và giá trị tài sản còn lại đủ bảo đảm nghĩa vụ. Cần tính lại coverage sau giải chấp và xem xét quyền ưu tiên, khả năng tách tài sản và điều kiện đăng ký.

Ví dụ khoản A có exposure 1.235 triệu đồng, yêu cầu coverage 120%, nên cần tối thiểu 1.482 triệu đồng. Nếu giá trị phân bổ hiện tại là 1.500 triệu đồng, phần đệm chỉ 18 triệu đồng. Không thể giải chấp tài sản có giá trị đủ điều kiện 50 triệu đồng vì phần còn lại chỉ 1.450 triệu đồng, thấp hơn ngưỡng yêu cầu.

### 14.4. Giải chấp toàn bộ

Trước khi giải chấp:

- Kiểm tra gốc, lãi, phí và nghĩa vụ khác đã được tất toán.
- Kiểm tra tài sản có bảo đảm khoản vay/facility khác không.
- Kiểm tra cam kết chưa giải ngân có còn nằm trong phạm vi bảo đảm không.
- Có phê duyệt đúng thẩm quyền.
- Thực hiện giải phóng phong tỏa hoặc đăng ký giải chấp.
- Nhận và lưu bằng chứng hoàn tất.
- Cập nhật danh mục và báo cáo coverage.

## 15. Xử lý tài sản khi khách hàng vi phạm nghĩa vụ

Khi khách hàng vi phạm, ngân hàng cần xác định quyền xử lý theo hợp đồng và pháp luật. Không được tự động coi tài sản thuộc sở hữu ngân hàng chỉ vì khoản vay quá hạn.

Quy trình nghiệp vụ thường cần:

1. Xác định sự kiện vi phạm và nghĩa vụ đến hạn.
2. Xác định tài sản nào bảo đảm cho nghĩa vụ vi phạm.
3. Kiểm tra hợp đồng, quyền ưu tiên và điều kiện xử lý.
4. Gửi thông báo/yêu cầu theo quy định và hợp đồng.
5. Thực hiện định giá/kiểm tra lại nếu cần.
6. Xử lý tài sản qua phương thức được phép.
7. Ghi nhận tiền thu từ xử lý tài sản.
8. Phân bổ tiền thu theo thứ tự nghĩa vụ.
9. Cập nhật dư nợ, lãi, phí và chi phí xử lý.
10. Hoàn trả phần thặng dư cho chủ thể có quyền nếu có.
11. Theo dõi phần thiếu hụt còn phải thu nếu tiền xử lý không đủ.

### 15.1. Ví dụ tiền thu từ xử lý tài sản

Khoản vay có exposure 1.850 triệu đồng. Tài sản được xử lý thu về 1.600 triệu đồng. Chi phí xử lý hợp lệ theo giả định là 50 triệu đồng. Số tiền ròng còn 1.550 triệu đồng.

Nếu hợp đồng và quy định quy định thu chi phí, lãi và gốc theo thứ tự cụ thể, ngân hàng phân bổ theo thứ tự đó. Phần nghĩa vụ còn thiếu sau khi phân bổ vẫn được theo dõi phải thu theo căn cứ. Không ghi giảm dư nợ bằng giá trị định giá; chỉ ghi nhận theo số tiền thực thu và bút toán hợp lệ.

## 16. Bút toán và tác động số dư khi quản lý tài sản bảo đảm

Tài sản bảo đảm không phải lúc nào cũng làm phát sinh bút toán trên sổ cái. Định giá và đăng ký ràng buộc chủ yếu cập nhật hồ sơ tài sản và thông tin quản lý. Tiền gửi bị phong tỏa làm giảm số dư khả dụng nhưng không làm giảm số dư sổ cái. Chỉ khi có thu phí, cấn trừ tiền gửi hoặc xử lý tài sản mới có dòng tiền và bút toán tài chính tương ứng.

### 16.1. Nhận tài sản bảo đảm là tiền gửi

Giả sử khách có tiền gửi 400 triệu đồng và ngân hàng phong tỏa toàn bộ để bảo đảm khoản vay:

- Số dư sổ cái tiền gửi: 400 triệu đồng.
- Số dư khả dụng: 0 đồng.
- Dư nợ khoản vay: không đổi.
- Giá trị bảo đảm đủ điều kiện: 380 triệu đồng nếu haircut 5%.
- Trạng thái tài sản: đã ràng buộc khi thủ tục có hiệu lực.

Không ghi Nợ tiền gửi 400 triệu đồng chỉ vì phong tỏa. Bút toán phong tỏa có thể là ghi nhận ngoài bảng/quản lý hạn chế tùy hệ thống và chính sách, trong khi số dư sổ cái vẫn giữ nguyên.

### 16.2. Thu phí định giá

Nếu khách hàng phải trả phí định giá 2 triệu đồng từ tài khoản tiền gửi:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 2.000.000 |  |
| Thu phí dịch vụ |  | 2.000.000 |

Phí định giá là dòng tiền thực thu và làm giảm số dư tiền gửi. Nó không làm giảm dư nợ khoản vay và không tự làm thay đổi giá trị tài sản bảo đảm.

### 16.3. Giải chấp tiền gửi

Khi hoàn tất điều kiện giải chấp:

- Gỡ trạng thái phong tỏa.
- Số dư sổ cái tiền gửi không thay đổi nếu không có khoản thu/chi.
- Số dư khả dụng tăng lên phần được giải tỏa.
- Danh mục tài sản ràng buộc giảm tương ứng.
- Coverage phải được tính lại cho các nghĩa vụ còn lại.

### 16.4. Cấn trừ tiền gửi để thu nợ

Giả sử khoản vay còn gốc 300 triệu đồng và tiền gửi bảo đảm 400 triệu đồng. Khi có căn cứ xử lý và ngân hàng cấn trừ 300 triệu đồng gốc:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 300.000.000 |  |
| Cho vay khách hàng |  | 300.000.000 |

Nếu còn lãi/phí phải thu, ghi nhận và thu riêng theo thứ tự hợp đồng. Sau cấn trừ, tiền gửi còn 100 triệu đồng trước các khoản lãi/phí hoặc nghĩa vụ khác. Phần phong tỏa còn lại chỉ được giải tỏa sau khi kiểm tra toàn bộ nghĩa vụ được bảo đảm.

### 16.5. Xử lý tài sản không phải tiền

Khi bán tài sản như nhà hoặc máy móc, ngân hàng ghi nhận tiền thu, chi phí và thu hồi khoản cho vay theo quy trình kế toán. Không ghi giảm dư nợ ngay bằng giá trị định giá hoặc giá bán dự kiến; chỉ ghi nhận khi có giao dịch xử lý và tiền thu được xác nhận.

## 17. Phân biệt retry với hai lệnh chuyển tiền hợp lệ

Trong quản lý tài sản bảo đảm có thể phát sinh các khoản thanh toán phí định giá, phí đăng ký, bảo hiểm, phí lưu kho hoặc khoản thu nợ. Một lệnh chuyển tiền bị gửi lại không được tạo thêm lần ghi Nợ. Hai lệnh độc lập có thể cùng trừ một tài khoản nếu có hai chỉ thị hợp lệ và đủ số dư/điều kiện.

**Retry cùng một lệnh** là cùng mã chỉ thị thanh toán, cùng người nhận, số tiền, tài khoản nguồn và nội dung kinh tế. Nếu phản hồi bị timeout, ngân hàng phải tra cứu lệnh gốc và trả trạng thái hiện hữu.

**Hai lệnh hợp lệ** là hai chỉ thị riêng, có mã giao dịch và căn cứ thanh toán riêng. Ví dụ khách hàng thanh toán phí định giá TS-01 và phí bảo hiểm TS-02, mỗi khoản 2 triệu đồng. Hai lệnh có thể cùng trừ tài khoản, dù số tiền giống nhau, vì hai dịch vụ và chứng từ khác nhau.

| Tình huống | Nhận diện | Xử lý |
|---|---|---|
| Cùng lệnh thanh toán phí định giá gửi lại | Cùng mã lệnh, tài khoản nguồn, người nhận và số tiền. | Trả trạng thái gốc; chỉ ghi Nợ một lần. |
| Cùng mã nhưng đổi người nhận/số tiền | Nội dung kinh tế thay đổi. | Từ chối xung đột; yêu cầu lệnh mới có xác nhận. |
| Hai lệnh phí riêng cho hai tài sản | Hai mã lệnh và hai chứng từ dịch vụ. | Xử lý độc lập; mỗi lệnh ghi Nợ một lần. |
| Một lệnh thu nợ bị gửi lại | Cùng mã thu nợ và khoản vay. | Không thu gốc lần hai; trả kết quả gốc. |
| Hai khoản thu nợ hợp lệ cho hai khoản vay | Hai mã nghĩa vụ và căn cứ thu riêng. | Phân bổ từng khoản; cập nhật dư nợ tương ứng. |
| Lệnh đang chờ chưa rõ đã ghi Nợ chưa | Chưa có kết quả cuối. | Tra cứu sổ tài khoản và mã tham chiếu trước khi gửi lại. |

### 17.1. Ví dụ retry một khoản phí

Khách hàng có tài khoản 20 triệu đồng. Khách thanh toán phí định giá TS-01 là 2 triệu đồng bằng lệnh PAY-001. Ngân hàng ghi Nợ thành công nhưng phản hồi bị timeout. Kênh gửi lại PAY-001.

Kết quả đúng:

- Chỉ một lần ghi Nợ 2 triệu đồng.
- Số dư tài khoản giảm từ 20 triệu xuống 18 triệu đồng.
- Chỉ một khoản phí định giá được ghi nhận.
- Hồ sơ TS-01 chỉ ghi nhận một lần thanh toán phí.
- Lần gửi lại trả trạng thái của PAY-001.

### 17.2. Ví dụ hai lệnh độc lập cùng trừ tiền

Khách hàng có tài khoản 20 triệu đồng và hai nghĩa vụ riêng:

- Phí định giá TS-01: 2 triệu đồng, mã PAY-001.
- Phí bảo hiểm TS-02: 2 triệu đồng, mã PAY-002.

Cả hai lệnh được khách xác nhận riêng và đủ điều kiện. Sau khi ghi Nợ cả hai, số dư còn 16 triệu đồng. Đây là hai khoản thanh toán hợp lệ, không được gộp thành retry chỉ vì cùng tài khoản và cùng số tiền.

## 18. Tải cao, độ trễ và tính đúng của danh mục tài sản

Nhiều khoản vay có thể cùng sử dụng một tài sản hoặc nhiều hồ sơ tài sản được cập nhật đồng thời. Ngân hàng phải ngăn phân bổ trùng giá trị, giải chấp trùng và sử dụng dữ liệu định giá cũ.

### 18.1. Không phân bổ cùng một giá trị hai lần

Nếu TS-03 có giá trị đủ điều kiện 380 triệu đồng và đã phân bổ 138 triệu đồng cho khoản B, phần còn lại tối đa 242 triệu đồng theo ví dụ. Hai hồ sơ mới không được cùng đọc số liệu cũ 380 triệu rồi mỗi hồ sơ phân bổ 300 triệu.

Tổng giá trị phân bổ đang hiệu lực và đang được giữ cho các yêu cầu mới không được vượt giá trị đủ điều kiện, sau khi xét quyền ưu tiên và giới hạn pháp lý.

### 18.2. Thay đổi dư nợ trong lúc đối chiếu

Nếu khoản vay A vừa giải ngân thêm hoặc vừa thu nợ trong lúc danh mục tài sản đang được rà soát, exposure phải cập nhật theo ngày giá trị và bút toán. Không kết luận coverage bằng số dư dư nợ cũ nếu đã có giao dịch tài chính mới.

### 18.3. Nhiều yêu cầu giải chấp đồng thời

Một tài sản đang bảo đảm hai khoản vay không thể được giải chấp toàn bộ theo hai yêu cầu độc lập nếu một khoản vẫn còn nghĩa vụ được bảo đảm. Các yêu cầu phải kiểm tra cùng một trạng thái ràng buộc và cùng phạm vi nghĩa vụ trước khi phê duyệt.

### 18.4. Độ trễ và SLA

Cần xác định SLA cho:

- Tra cứu dư nợ và exposure của khoản vay.
- Tra cứu danh mục tài sản và trạng thái ràng buộc.
- Cập nhật kết quả định giá và haircut.
- Cập nhật phân bổ tài sản cho khoản vay/pool.
- Cập nhật đăng ký, phong tỏa và giải chấp.
- Tính lại coverage sau giải ngân, thu nợ hoặc tái định giá.
- Đối soát hồ sơ pháp lý, sổ tài sản và sổ khoản vay.
- Xử lý giao dịch phí hoặc tiền gửi bảo đảm chưa rõ kết quả.

Theo dõi P95/P99, thời gian làm mới exposure, tuổi dữ liệu định giá, số tài sản chờ hoàn tất đăng ký, số yêu cầu phân bổ/giải chấp đang chờ, tỷ lệ phân bổ trùng, coverage dưới ngưỡng và khoản sai lệch chưa xử lý. SLA hiển thị không thay thế bằng chứng pháp lý rằng ràng buộc đã có hiệu lực hoặc đã được giải phóng.

## 19. Xử lý timeout và trạng thái chưa rõ kết quả

Timeout có thể xảy ra khi cập nhật định giá, đăng ký, phong tỏa tiền gửi, thanh toán phí hoặc thu nợ. Không được suy luận rằng thao tác thất bại chỉ vì kênh không nhận được phản hồi.

| Thời điểm timeout | Bằng chứng cần kiểm tra | Cách xử lý |
|---|---|---|
| Sau khi gửi yêu cầu định giá | Mã yêu cầu, báo cáo đơn vị định giá và trạng thái tiếp nhận. | Tra cứu yêu cầu gốc; không tạo lần định giá trùng nếu chưa rõ. |
| Sau khi ký hợp đồng bảo đảm | Chữ ký, phiên bản hợp đồng và thời điểm hiệu lực. | Xác minh hợp đồng đã ký; không tạo hợp đồng khác cho cùng nghĩa vụ. |
| Sau khi gửi đăng ký | Mã tiếp nhận, trạng thái xử lý và kết quả đăng ký. | Giữ trạng thái chờ; không đánh dấu đã hoàn tất khi chưa có xác nhận. |
| Sau khi phong tỏa tiền gửi | Số dư sổ cái, số dư khả dụng và trạng thái phong tỏa. | Tra cứu trạng thái; không phong tỏa thêm lần hai. |
| Sau khi thanh toán phí | Mã lệnh, bút toán và sao kê tài khoản. | Trả trạng thái lệnh gốc; không ghi Nợ lần hai. |
| Sau khi thu nợ bằng tiền gửi | Bút toán tiền gửi và khoản vay. | Đối chiếu hai sổ; không cấn trừ lần hai. |
| Sau khi gửi yêu cầu giải chấp | Trạng thái phê duyệt, phong tỏa và đăng ký. | Giữ trạng thái đang xử lý; không báo tài sản đã tự do. |
| Sau khi bán/xử lý tài sản | Hợp đồng bán, tiền thực thu và chứng từ phân bổ. | Chỉ ghi nhận số tiền đã xác nhận; đối chiếu khoản phải thu còn lại. |

### 19.1. Đăng ký chưa có kết quả cuối

Nếu có mã tiếp nhận đăng ký nhưng chưa có xác nhận hoàn tất, trạng thái tài sản phải là đang chờ hoặc đang xử lý. Không đưa tài sản vào nhóm đã hoàn tất ràng buộc nếu quy định yêu cầu đăng ký có hiệu lực.

### 19.2. Phong tỏa đã thành công nhưng phản hồi mất

Nếu số dư khả dụng đã giảm và trạng thái phong tỏa đã ghi nhận, lần gửi lại phải tra cứu yêu cầu gốc. Không phong tỏa thêm cùng số tiền, vì sẽ làm giảm khả dụng quá mức.

### 19.3. Giải chấp đã gửi nhưng chưa xác nhận

Trong thời gian chờ hoàn tất, tiếp tục coi tài sản đang ràng buộc theo trạng thái pháp lý hiện có. Chỉ cập nhật thành đã giải chấp khi có bằng chứng giải phóng hợp lệ.

## 20. Đối soát dư nợ với danh mục tài sản đang ràng buộc

Đối soát phải nối từ khoản vay đến nghĩa vụ được bảo đảm, hợp đồng, tài sản, giá trị đủ điều kiện, phần phân bổ và trạng thái pháp lý.

| Nguồn | Dữ liệu đối chiếu | Mục tiêu |
|---|---|---|
| Sổ khoản vay | Gốc, lãi, phí, ngày giá trị và trạng thái. | Xác định exposure tại ngày đối chiếu. |
| Hợp đồng tín dụng | Nghĩa vụ, hạn mức, thời hạn và điều kiện. | Xác định khoản nào thuộc phạm vi bảo đảm. |
| Hợp đồng bảo đảm | Tài sản, nghĩa vụ, giới hạn và điều kiện xử lý. | Xác định quan hệ pháp lý. |
| Hồ sơ tài sản | Chủ sở hữu, mô tả, vị trí và giấy tờ. | Xác định đúng tài sản. |
| Hồ sơ định giá | Giá trị, ngày định giá, phương pháp và đơn vị. | Xác định giá trị đầu vào còn hiệu lực. |
| Chính sách haircut | Tỷ lệ khấu trừ, giới hạn và loại trừ. | Tính giá trị đủ điều kiện. |
| Hồ sơ đăng ký | Ngày, trạng thái, thứ tự ưu tiên và nội dung. | Xác định ràng buộc đã hoàn tất chưa. |
| Sổ phân bổ | Khoản vay/pool, giá trị đã phân bổ và phần còn lại. | Ngăn tính trùng tài sản. |
| Sổ phong tỏa | Tiền gửi, số tiền khóa và số dư khả dụng. | Đối chiếu tác động đến tài khoản. |
| Sổ bảo hiểm | Thời hạn, số tiền bảo hiểm và người thụ hưởng. | Kiểm tra điều kiện duy trì. |
| Hồ sơ giải chấp | Phê duyệt, đăng ký và bằng chứng giải phóng. | Không tính tài sản đã giải chấp vào danh mục đang ràng buộc. |

### 20.1. Các phép đối chiếu bắt buộc

- Mỗi khoản vay có danh sách nghĩa vụ được bảo đảm theo hợp đồng.
- Mỗi tài sản có chủ sở hữu và hồ sơ quyền phù hợp.
- Mỗi tài sản đang ràng buộc có hợp đồng và trạng thái đăng ký/hoàn thiện phù hợp.
- Giá trị định giá còn hiệu lực tại ngày đối chiếu.
- Haircut và khoản khấu trừ được áp dụng đúng loại tài sản.
- Tổng giá trị phân bổ không vượt giá trị đủ điều kiện.
- Không phân bổ cùng tài sản cho nghĩa vụ ngoài phạm vi hợp đồng.
- Exposure gồm đúng gốc, lãi, phí và nghĩa vụ khác thuộc phạm vi bảo đảm.
- Coverage/LTV được tính theo đúng cấp khoản vay hoặc pool.
- Tài sản đang giải chấp chưa bị loại khỏi danh mục cho đến khi hoàn tất.
- Tiền gửi bị phong tỏa khớp giữa sổ tài khoản và sổ tài sản.
- Các khoản phí, thu nợ hoặc xử lý tài sản khớp bút toán và sao kê.

### 20.2. Phân loại sai lệch

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Có dư nợ nhưng không có tài sản liên kết | Khoản vay thiếu mã tài sản trong hồ sơ bảo đảm. | Kiểm tra khoản vay tín chấp hay thiếu dữ liệu; không tự gắn tài sản. |
| Tài sản có trong danh mục nhưng chưa ràng buộc | Chỉ có đề xuất/định giá, thiếu hợp đồng hoặc đăng ký cần thiết. | Chuyển về trạng thái chờ; loại khỏi giá trị đã hoàn tất. |
| Giá trị định giá quá hạn | Ngày định giá vượt chu kỳ cho phép. | Yêu cầu định giá lại hoặc áp dụng giới hạn theo chính sách. |
| Giá trị phân bổ vượt giá trị đủ điều kiện | Nhiều khoản vay cùng sử dụng toàn bộ giá trị tài sản. | Dừng phân bổ mới, xác định bản ghi trùng và điều chỉnh. |
| Dư nợ không khớp exposure | Bỏ sót lãi/phí hoặc dùng sai ngày giá trị. | Tái lập exposure theo sổ và phạm vi hợp đồng. |
| Có quyền ưu tiên chưa khấu trừ | Hồ sơ cho thấy bên khác có quyền trước. | Tính lại giá trị đủ điều kiện và coverage. |
| Tài sản đã giải chấp nhưng vẫn được tính | Sổ phân bổ chưa cập nhật. | Loại khỏi danh mục đang ràng buộc sau khi xác minh giải phóng. |
| Tiền gửi đã phong tỏa nhưng khả dụng chưa giảm | Sổ tài sản và sổ tài khoản không đồng bộ. | Đối chiếu trạng thái phong tỏa và số dư; xử lý chênh lệch. |
| Tiền gửi đã giải tỏa nhưng vẫn bị khóa | Trạng thái ràng buộc chưa cập nhật. | Xác minh lệnh giải chấp và cập nhật khả dụng. |
| Coverage dưới ngưỡng | Giá trị giảm hoặc exposure tăng. | Yêu cầu bổ sung/thu nợ/điều chỉnh theo hợp đồng. |
| Bảo hiểm hết hạn | Tài sản cần bảo hiểm nhưng hợp đồng đã hết hiệu lực. | Ghi nhận vi phạm và yêu cầu khắc phục. |
| Một tài sản gắn sai khoản vay | Hợp đồng không bao phủ nghĩa vụ được liên kết. | Sửa quan hệ theo hồ sơ pháp lý; không dùng giá trị cho khoản vay sai. |

## 21. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Cách xử lý |
|---|---|---|
| Tài sản đồng sở hữu | Một người vay nhưng nhiều chủ sở hữu. | Xác minh quyền và sự đồng ý cần thiết của các chủ thể. |
| Tài sản đang tranh chấp | Có khiếu nại, tranh chấp hoặc hạn chế pháp lý. | Đánh giá khả năng nhận bảo đảm; tạm loại nếu không đủ điều kiện. |
| Tài sản bảo đảm nhiều ngân hàng | Có quyền ưu tiên khác. | Xác minh thứ tự và nghĩa vụ trước; tính giá trị ròng theo chính sách. |
| Tài sản của bên thứ ba | Chủ tài sản không phải người vay. | Kiểm tra chủ thể, quyền ký và phạm vi nghĩa vụ. |
| Giá trị giảm dưới ngưỡng | Coverage không đạt sau định giá lại. | Yêu cầu bổ sung, trả bớt nợ hoặc xử lý ngoại lệ theo hợp đồng. |
| Tài sản hư hỏng/mất mát | Hiện trạng khác hồ sơ định giá. | Kiểm tra bảo hiểm, định giá lại và điều kiện thay thế. |
| Bảo hiểm hết hạn | Không còn bảo hiểm theo yêu cầu. | Yêu cầu gia hạn; xử lý vi phạm theo hợp đồng. |
| Tài sản ngoại tệ biến động | Giá trị quy đổi giảm do tỷ giá. | Cập nhật tỷ giá, haircut và coverage. |
| Tiền gửi đáo hạn | Khoản tiền gửi bảo đảm đến ngày đáo hạn. | Tái tục/phong tỏa lại hoặc xử lý theo thỏa thuận; không để mất ràng buộc. |
| Khoản vay được trả hết nhưng còn nghĩa vụ khác | Tài sản bảo đảm chung cho nhiều khoản. | Chỉ giải chấp khi toàn bộ nghĩa vụ trong phạm vi đã được xử lý. |
| Thay thế tài sản đang chờ hoàn tất | Tài sản mới chưa đăng ký hoặc phong tỏa. | Chưa giải phóng tài sản cũ nếu chưa có căn cứ cho phép. |
| Lệnh phong tỏa/giải chấp timeout | Chưa rõ trạng thái thực tế. | Tra cứu mã gốc và sổ tài khoản/pháp lý; không gửi lệnh đối nghịch khi chưa rõ. |
| Phí định giá bị thu trùng | Hai bút toán cùng mã phí. | Giữ một khoản hợp lệ và điều chỉnh khoản trùng theo thẩm quyền. |
| Tài sản bị di chuyển | Máy móc/hàng tồn kho không ở vị trí đã đăng ký. | Kiểm tra quyền kiểm soát, điều kiện hợp đồng và khả năng xử lý. |
| Tài sản bị giảm giá do tập trung | Nhiều khoản vay cùng phụ thuộc một loại tài sản/địa bàn. | Đánh giá giới hạn tập trung và yêu cầu đa dạng hóa/bổ sung. |

## 22. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra việc đối chiếu dư nợ với danh mục tài sản đang ràng buộc. Giá trị, haircut, tỷ lệ coverage, thời hạn định giá và điều kiện giải chấp lấy theo hợp đồng và chính sách thực tế.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Một khoản vay có một tài sản bảo đảm hợp lệ. | Liên kết đúng khoản vay, tài sản, hợp đồng và hồ sơ pháp lý; tính giá trị đủ điều kiện. |
| AC-02 | Một khoản vay có nhiều tài sản. | Tổng giá trị phân bổ là tổng phần đủ điều kiện của từng tài sản, không dùng lặp một giá trị. |
| AC-03 | Một tài sản bảo đảm nhiều khoản vay theo hợp đồng. | Có phân bổ/pool rõ ràng; tổng giá trị phân bổ không vượt giá trị đủ điều kiện và phạm vi pháp lý. |
| AC-04 | Tài sản mới chỉ được đề xuất hoặc định giá. | Không tính là tài sản đã ràng buộc hoàn tất nếu còn thiếu điều kiện pháp lý. |
| AC-05 | Tài sản đã có quyền ưu tiên của bên khác. | Khấu trừ/giới hạn đúng theo thứ tự ưu tiên và chính sách; không dùng toàn bộ giá trị định giá. |
| AC-06 | Exposure gồm gốc, lãi và phí được bảo đảm. | Tính đúng từng thành phần theo hợp đồng; không bỏ sót hoặc cộng trùng. |
| AC-07 | Hạn mức chưa giải ngân được bảo đảm theo hợp đồng. | Theo dõi cam kết theo quy tắc; không nhầm thành dư nợ gốc đã giải ngân. |
| AC-08 | Giá trị tài sản chịu haircut. | Tính giá trị đủ điều kiện đúng tỷ lệ và khoản khấu trừ. |
| AC-09 | Coverage theo khoản vay A và B. | Tính riêng đúng phạm vi; không dùng tổng danh mục cho từng khoản rồi cộng kết quả. |
| AC-10 | Một tài sản được phân bổ một phần cho khoản vay. | Phần chưa phân bổ chỉ được coi là khả dụng nếu hợp đồng/pháp lý cho phép. |
| AC-11 | Tài sản ngoại tệ bảo đảm khoản vay VND. | Quy đổi theo tỷ giá và biên an toàn được quy định tại ngày đối chiếu. |
| AC-12 | Giá trị tài sản giảm sau định giá lại. | Tính lại giá trị đủ điều kiện, coverage và phần thiếu hụt; phát sinh yêu cầu xử lý theo hợp đồng. |
| AC-13 | Giá trị định giá hết hiệu lực. | Không tiếp tục sử dụng như giá trị hiện hành nếu chính sách yêu cầu định giá lại. |
| AC-14 | Tài sản hư hỏng hoặc bảo hiểm hết hạn. | Ghi nhận vi phạm/giảm giá trị và yêu cầu khắc phục; không giữ trạng thái đủ điều kiện sai. |
| AC-15 | Tiền gửi 400 triệu được phong tỏa làm bảo đảm. | Số dư sổ cái không giảm; số dư khả dụng giảm; dư nợ khoản vay không đổi. |
| AC-16 | Tiền gửi bảo đảm được giải tỏa hợp lệ. | Số dư sổ cái không đổi nếu không có thu/chi; số dư khả dụng tăng đúng phần được giải tỏa. |
| AC-17 | Tiền gửi bị cấn trừ để thu nợ. | Ghi giảm tiền gửi và khoản vay theo số thực thu; phân bổ gốc/lãi/phí đúng thứ tự. |
| AC-18 | Khách hàng trả hết khoản A nhưng tài sản còn bảo đảm B. | Không giải chấp toàn bộ; giữ ràng buộc cho B theo hợp đồng. |
| AC-19 | Giải chấp một phần khi khoản vay còn dư nợ. | Phần tài sản còn lại đáp ứng ngưỡng và điều kiện; có phê duyệt đúng thẩm quyền. |
| AC-20 | Thay thế tài sản TS-02 bằng TS-04. | Chỉ giải phóng TS-02 sau khi TS-04 đủ điều kiện và ràng buộc có hiệu lực, trừ ngoại lệ được duyệt. |
| AC-21 | Tài sản thuộc bên thứ ba/đồng sở hữu. | Xác minh đúng chủ thể, quyền ký và phạm vi bảo đảm; không gán nhầm người vay. |
| AC-22 | Một lệnh chuyển phí định giá bị gửi lại sau timeout. | Chỉ một lần ghi Nợ và một khoản phí; trả trạng thái lệnh gốc. |
| AC-23 | Hai lệnh phí độc lập cùng trừ một tài khoản. | Mỗi lệnh ghi Nợ một lần theo mã và chứng từ riêng; số dư giảm đúng tổng hai khoản. |
| AC-24 | Lệnh phong tỏa/giải chấp timeout. | Tra cứu trạng thái gốc; không phong tỏa/giải chấp trùng; không báo hoàn tất khi thiếu bằng chứng. |
| AC-25 | Hai khoản vay cùng yêu cầu giải chấp một tài sản đang bảo đảm chung. | Kiểm tra toàn bộ nghĩa vụ và hợp đồng; không giải chấp nếu còn nghĩa vụ được bảo đảm. |
| AC-26 | Tải cao với nhiều yêu cầu phân bổ/giải chấp cùng tài sản. | Không phân bổ trùng hoặc giải chấp vượt quyền; dữ liệu exposure/coverage cập nhật trong SLA; P95/P99 đạt ngưỡng. |
| AC-27 | Đối soát cuối ngày dư nợ với danh mục tài sản. | Exposure, giá trị đủ điều kiện, phân bổ, trạng thái ràng buộc và coverage khớp; sai lệch có mã và người xử lý. |
| AC-28 | Xử lý tài sản thu được ít hơn nghĩa vụ. | Ghi nhận tiền thực thu, chi phí và khoản dư nợ còn phải thu; không ghi giảm theo giá trị định giá. |

Một ca nghiệm thu phải lưu mã CIF, khoản vay/facility, exposure tại ngày đối chiếu, mã tài sản, chủ sở hữu, hồ sơ định giá, haircut, quyền ưu tiên, hợp đồng bảo đảm, trạng thái đăng ký, giá trị phân bổ, coverage/LTV, bút toán liên quan và kết quả đối soát. Với tài sản dùng chung, phải chứng minh tổng phân bổ không vượt giá trị đủ điều kiện. Với tiền gửi phong tỏa, phải chứng minh số dư sổ cái, số dư khả dụng và dư nợ khoản vay được cập nhật đúng bản chất.

## 23. Checklist đối chiếu dư nợ với danh mục tài sản đang ràng buộc

- Dư nợ được lấy tại ngày giá trị nào?
- Exposure có gồm đúng gốc, lãi, phí và nghĩa vụ khác trong phạm vi bảo đảm không?
- Khoản vay có thuộc hợp đồng bảo đảm đã xác định không?
- Mỗi tài sản có mã riêng và chủ sở hữu đã được xác minh không?
- Hồ sơ quyền sở hữu/quyền định đoạt có hợp lệ không?
- Hợp đồng bảo đảm đã ký và hoàn tất thủ tục cần thiết chưa?
- Tình trạng đăng ký và thứ tự ưu tiên đã được xác nhận chưa?
- Báo cáo định giá còn hiệu lực tại ngày đối chiếu không?
- Haircut, khoản ưu tiên và chi phí đã được khấu trừ đúng chưa?
- Tài sản có đang bảo đảm nghĩa vụ khác hoặc bị tranh chấp không?
- Giá trị đã phân bổ cho từng khoản vay/pool là bao nhiêu?
- Tổng phân bổ có vượt giá trị đủ điều kiện không?
- Phần chưa phân bổ có thực sự được phép sử dụng cho nghĩa vụ khác không?
- Coverage và LTV có đạt ngưỡng theo chính sách không?
- Tài sản có yêu cầu bảo hiểm/kiểm kê/kiểm tra định kỳ không?
- Có thay đổi dư nợ hoặc giá trị tài sản sau lần đối chiếu gần nhất không?
- Có yêu cầu bổ sung, thay thế hoặc giải chấp đang chờ không?
- Tài sản đã giải chấp có còn bị tính vào danh mục không?
- Tiền gửi phong tỏa có khớp số dư sổ cái và số dư khả dụng không?
- Phí định giá, bảo hiểm và thu nợ có bút toán đúng một lần không?
- Giao dịch timeout đã được tra cứu theo mã gốc chưa?
- Mọi sai lệch đều có nguyên nhân, người xử lý và thời hạn khắc phục chưa?

Đối chiếu đúng dư nợ với danh mục tài sản đang ràng buộc phải dựa trên exposure thuộc phạm vi hợp đồng, giá trị tài sản đủ điều kiện sau haircut và quyền ưu tiên, cùng phần giá trị được phân bổ cho đúng khoản vay hoặc pool. Tài sản đề xuất, tài sản đã định giá nhưng chưa hoàn tất ràng buộc và tài sản đã giải chấp phải có trạng thái riêng. Tiền gửi bị phong tỏa làm giảm số dư khả dụng nhưng không tự giảm số dư sổ cái hoặc dư nợ; chỉ khi có căn cứ cấn trừ mới phát sinh bút toán thu nợ. Đối soát theo mã tài sản, khoản vay, hợp đồng, đăng ký, định giá và phân bổ giúp phát hiện tính trùng, thiếu bảo đảm, sai trạng thái và giải chấp vượt quyền.

