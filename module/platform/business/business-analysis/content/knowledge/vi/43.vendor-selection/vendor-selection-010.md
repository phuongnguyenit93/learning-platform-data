# Áp dụng điều kiện loại trước khi chấm trọng số kỹ thuật và chi phí

Trong lựa chọn nhà cung cấp, một điểm tổng cao không thể bù cho yêu cầu bắt buộc chưa được chứng minh. BA cần tách hai câu hỏi: **hồ sơ có đủ điều kiện để được so sánh hay không**, rồi mới hỏi **trong các hồ sơ đủ điều kiện, bên nào phù hợp hơn theo tiêu chí đã công bố**.

Bài học thuộc nghiệp vụ phân tích kinh doanh (Business Analysis), tập trung vào cách biến yêu cầu thành cửa kiểm tra, nối bằng chứng demo với quyết định và tính điểm có thể kiểm tra lại. Tình huống là đợt mua CRM giả lập của doanh nghiệp tư nhân, độc lập với bài Fit-Gap so sánh hai phương án CRM. Không mang chi phí, kết luận hay số phương án của bài Fit-Gap sang bài này.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt điều kiện loại với tiêu chí có trọng số.
- Ghi nhận rõ “đã chứng minh”, “chưa chứng minh” và “không đáp ứng”.
- Loại hồ sơ chưa chứng minh đủ điều kiện trước khi xác định giá thấp nhất và tính điểm.
- Tính tổng chi phí ba năm, điểm giá, điểm tổng và phân tích độ nhạy trên đúng tập hồ sơ hợp lệ.
- Viết khuyến nghị có thể truy ngược về yêu cầu, ca demo, bằng chứng và tiêu chí đã công bố.

## 2. Hai tầng quyết định không được trộn lẫn

### 2.1. Tầng một: kiểm tra điều kiện bắt buộc

Điều kiện bắt buộc là ngưỡng phải vượt qua, không phải một mục được cộng điểm để bù trừ. Trong bài này, nhà cung cấp phải chứng minh đạt **cả M1, M2 và M3** mới được xếp hạng.

| Loại kết quả | Ý nghĩa | Xử lý ở vòng hiện tại |
|---|---|---|
| Đạt | Có bằng chứng được người có trách nhiệm xác nhận theo tiêu chí đạt | Tiếp tục kiểm tra các điều kiện còn lại |
| Chưa chứng minh | Có cam kết, slide hoặc demo thiếu bước, chưa đủ để kết luận đạt | Không đưa vào nhóm được xếp hạng |
| Không đáp ứng | Kết quả quan sát không thỏa tiêu chí bắt buộc | Không đưa vào nhóm được xếp hạng |

“Chưa chứng minh” không đồng nghĩa với kết luận sản phẩm vĩnh viễn không có khả năng. Tuy nhiên, nếu quy tắc vòng đánh giá yêu cầu bằng chứng đạt thì cả “chưa chứng minh” và “không đáp ứng” đều khiến hồ sơ **chưa đủ điều kiện ở vòng hiện tại**.

Nếu quy trình có vòng bổ sung hoặc demo lại, phải áp dụng cùng thời hạn, tiêu chí và cơ hội cho các bên tương đương. Không tự nâng một lời hứa thành kết quả đạt chỉ để giữ hồ sơ có giá rẻ.

### 2.2. Tầng hai: chấm điểm các hồ sơ hợp lệ

Tiêu chí có trọng số cho phép so sánh mức độ tốt hơn trong nhóm đã vượt điều kiện bắt buộc. Ví dụ:

- Kỹ thuật: chất lượng đáp ứng và vận hành theo bộ tiêu chí đã thống nhất.
- Hỗ trợ: khả năng hỗ trợ theo bằng chứng và thang điểm đã thống nhất.
- Giá: điểm chuẩn hóa từ cùng phạm vi tổng chi phí.

Ở tình huống này, kỹ thuật và hỗ trợ đều được chấm trên thang 100. Điểm tổng dùng trọng số **50% kỹ thuật, 20% hỗ trợ, 30% giá** do hội đồng đã công bố.

> Không biến yêu cầu “phải có kiểm soát phê duyệt” thành một mục điểm thấp rồi cho phép bù bằng giá. Trước tiên phải đủ điều kiện; sau đó mới so chất lượng giữa các bên đủ điều kiện.

## 3. Viết điều kiện loại sao cho kiểm tra được

Một điều kiện tốt cần trả lời: kiểm tra yêu cầu nào, trên dữ liệu nào, ai thao tác, kết quả nào được coi là đạt và bằng chứng nào được lưu.

### 3.1. Dữ liệu demo thống nhất

Hai chi nhánh Bắc và Nam có tổng cộng **100 người dùng, 50.000 hồ sơ**. Bộ dữ liệu nhỏ dưới đây được dùng để thử các hành vi bắt buộc, không thay thế cho kiểm thử tải trên toàn bộ dữ liệu:

| Hồ sơ | Chi nhánh | Mã thành viên | Số tương tác | Dấu hiệu cần lưu ý |
|---|---|---|---:|---|
| B01 | Bắc | TV20 | 3 | Dùng chung số liên hệ với N02 |
| B03 | Bắc | TV20 | 4 | Cùng mã thành viên với B01 |
| N02 | Nam | TV21 | 2 | Khác mã thành viên dù chung số liên hệ |

Quản lý vùng có quyền xem cả hai chi nhánh. B01 và B03 là cặp được đề xuất gộp trong tình huống; việc trùng số liên hệ với N02 không phải bằng chứng đủ để gộp N02 vào cùng khách.

### 3.2. Ba cửa bắt buộc

| Mã | Cách thử chung cho các bên | Kết quả phải chứng minh |
|---|---|---|
| M1 | Trước khi gộp, nhân viên Bắc tìm kiếm và xuất hồ sơ; quản lý vùng lặp lại | Nhân viên Bắc chỉ xem và xuất hai hồ sơ Bắc; quản lý vùng xem được đủ ba hồ sơ |
| M2 | Đề xuất gộp B01 với B03; thử tự duyệt và thử gộp nhầm N02; thực hiện phê duyệt đúng thẩm quyền | Người khác có thẩm quyền duyệt; sau lần gộp đúng còn hai khách, giữ đủ 9 tương tác; có nhật ký các lần bị từ chối |
| M3 | Xuất dữ liệu khi kết thúc hợp đồng, rồi nhập vào môi trường kiểm tra | Giữ đủ khóa cũ, tương tác, lịch sử gộp và lịch sử phê duyệt |

M2 không chỉ là thao tác bấm nút gộp. Nếu chỉ cho xem kết quả gộp thành công mà bỏ qua ca tự duyệt bị từ chối, bằng chứng chưa bao phủ toàn bộ điều kiện. Tổng 9 tương tác là **3 + 4 + 2**, gồm cả tương tác của khách N02 không bị gộp nhầm.

M3 không được đóng chỉ bằng việc nhận một tệp xuất có vẻ đầy đủ. Cần nhập thử và đối chiếu khóa, số lượng, quan hệ và lịch sử. Ví dụ cam kết giả lập “trả đủ dữ liệu trong hai ngày làm việc kể từ khi xác nhận yêu cầu xuất” phải đi kèm mốc xác nhận, mốc bàn giao và biên bản nhập thử của chủ dữ liệu. Thời gian bàn giao và độ đầy đủ là hai phần bằng chứng khác nhau.

### 3.3. Chuỗi truy vết tối thiểu

```text
Mã yêu cầu → ca demo → kết quả thực → bằng chứng → người xác nhận
           → kết luận điều kiện → biên bản đánh giá → khuyến nghị
```

Ví dụ với M2: yêu cầu tách người đề nghị và người duyệt phải truy được đến ca từ chối tự duyệt, nhật ký từ chối, ca phê duyệt hợp lệ và biên bản nghiệm thu. Không chỉ ghi “có chức năng phân quyền”.

Phiếu demo nên có: mã yêu cầu, phiên bản sản phẩm/cấu hình, người thao tác và vai trò, dữ liệu đầu, kết quả mong đợi, kết quả thực, liên kết bằng chứng, người xác nhận và việc phải kiểm tra lại. Tên tệp bằng chứng đơn lẻ không thay thế cho mô tả điều nó chứng minh.

## 4. Trình tự đánh giá có kiểm soát

1. **Khóa phạm vi và tiêu chí trước khi đánh giá.** Ghi rõ cửa M1–M3, trọng số, thang điểm, công thức giá, thời hạn và cách xử lý bằng chứng thiếu.
2. **Thu phản hồi theo cùng mã yêu cầu.** RFI khảo sát năng lực và phụ thuộc; RFP yêu cầu trả lời M1–M3; RFQ chào giá cùng phạm vi 100 tài khoản trong 36 tháng.
3. **Phân biệt cách đáp ứng.** “Sẵn có”, “cấu hình”, “tùy chỉnh” và “chưa đáp ứng” giúp làm rõ phụ thuộc. Một nhãn “sẵn có” vẫn cần được chứng minh; tùy chỉnh chưa hoàn tất cũng không tự động được coi là đạt.
4. **Phát cùng phiên bản giải đáp thắc mắc.** Dùng nhật ký làm rõ để tránh bên này được biết cách hiểu mới còn bên khác vẫn báo giá theo cách hiểu cũ.
5. **Demo và chốt cửa bắt buộc.** Ghi riêng kết quả đã chứng minh, chưa chứng minh và lỗi quan sát được.
6. **Chốt tập hồ sơ hợp lệ.** Chỉ tập này được dùng để xác định chi phí thấp nhất và xếp hạng.
7. **Tính chi phí, điểm và kiểm tra lại.** Không làm tròn điểm trung gian.
8. **Đề xuất theo bộ tiêu chí đã công bố.** Đưa phân tích độ nhạy vào phần rủi ro, không dùng nó để thay trọng số sau khi đã thấy kết quả.

Trong tình huống này, **BA chuẩn bị yêu cầu và bằng chứng**, **mua hàng quản lý chào giá và hợp đồng**, **hội đồng chốt lựa chọn**. BA không tự thay đổi trọng số hoặc tự cam kết hợp đồng thay hội đồng và mua hàng.

### Mẫu phiếu kết luận điều kiện

| Bên | Mã điều kiện | Trạng thái bằng chứng | Dẫn chiếu demo/biên bản | Kết luận vòng hiện tại | Việc còn thiếu |
|---|---|---|---|---|---|
| … | M1/M2/M3 | Đạt / Chưa chứng minh / Không đáp ứng | Mã bằng chứng và phiên bản | Đủ / Chưa đủ điều kiện | Nội dung, người xác nhận, hạn theo quy trình |

Cần có cả dòng chi tiết từng điều kiện và kết luận tổng hồ sơ. Không để một dấu “đạt” ở mức hồ sơ che mất điều kiện chưa có bằng chứng.

## 5. Tính điểm trên cùng mặt bằng chi phí

### 5.1. Tổng chi phí ba năm

Trong bài tập, đơn vị là **triệu đồng**, chưa thuế, không chiết khấu:

```text
Tổng chi phí 3 năm = phí ban đầu + 3 × phí mỗi năm + phí rời hệ thống
```

Phạm vi báo giá phải thống nhất: 100 tài khoản trong 36 tháng, di chuyển dữ liệu một lần, hỗ trợ và bàn giao/xuất toàn bộ dữ liệu khi kết thúc. Với báo giá thực tế, cần làm rõ khoản loại trừ, thuế, hiệu lực và giả định trước khi so sánh; không tự điền khoản chưa biết bằng 0.

Trong bài này, các dòng chi phí đã là dữ liệu giả lập để tính theo công thức trên. Không cộng thêm các khoản ước lượng ngoài đề và không cộng chi phí của bài Fit-Gap.

### 5.2. Điểm giá và điểm tổng

Gọi H là tập hồ sơ đã vượt **tất cả** điều kiện bắt buộc:

```text
Chi phí tham chiếu = chi phí thấp nhất trong H

Điểm giá bên i = 100 × chi phí tham chiếu / tổng chi phí bên i

Điểm tổng bên i = 0,50 × điểm kỹ thuật bên i
               + 0,20 × điểm hỗ trợ bên i
               + 0,30 × điểm giá bên i
```

Chỉ tính điểm để xếp hạng khi bên i thuộc H. Hồ sơ không hợp lệ ghi “không xếp hạng”, không ghi điểm 0 rồi trộn vào cùng bảng xếp hạng. Với chi phí dương, bên rẻ nhất trong H được 100 điểm giá, các bên còn lại không vượt 100.

Giữ nguyên độ chính xác khi tính toán; chỉ làm tròn **điểm tổng cuối cùng** đến hai chữ số thập phân. Có thể trình bày phép chia dưới dạng phân số để người đọc kiểm tra mà không nhầm giá trị hiển thị đã làm tròn với đầu vào tính toán.

## 6. Thực hành: quyết định cho ba hồ sơ CRM

### Đề bài

Sử dụng bộ dữ liệu và ba điều kiện M1–M3 tại mục 3. Đây là ba hồ sơ A, B, C của một đợt mua sắm riêng. Hội đồng đã công bố trọng số kỹ thuật, hỗ trợ, giá tương ứng **50%, 20%, 30%**.

Kỹ thuật và hỗ trợ được chấm trên 100 theo bằng chứng demo. Tình trạng cửa bắt buộc là dữ kiện đầu vào để người học lập phiếu đánh giá; không tự suy thêm bằng chứng chưa được cung cấp.

| Bên | Phí ban đầu | Phí mỗi năm | Phí rời hệ thống | Kết quả bắt buộc | Kỹ thuật | Hỗ trợ |
|---|---:|---:|---:|---|---:|---:|
| A | 90 | 36 | 12 | Đạt cả M1–M3 | 90 | 80 |
| B | 45 | 42 | 0 | M2 mới có cam kết | 98 | 90 |
| C | 60 | 40 | 0 | Đạt cả M1–M3 | 80 | 85 |

Chi phí tính bằng triệu đồng, chưa thuế, không chiết khấu. Khi thử demo, B chỉ đưa slide mô tả M2, chưa chạy đủ các bước trên B01, B03, N02 bằng hai vai trò đề nghị và duyệt tách biệt.

Hãy lập:

1. Phiếu điều kiện loại, ghi rõ lý do B có hoặc không được xếp hạng. Tách phần đã chứng minh và phần cần chạy lại; không tự khẳng định các điều kiện khác của B đã đạt nếu chưa có hồ sơ chi tiết.
2. Bảng tổng chi phí ba năm cho cả ba bên.
3. Bảng điểm giá và điểm tổng **chỉ cho nhóm hợp lệ**, theo trọng số 50%–20%–30%.
4. Bảng phân tích độ nhạy theo trọng số **60%–20%–20%**, giữ nguyên tập hồ sơ hợp lệ, chi phí và điểm kỹ thuật/hỗ trợ.
5. Khuyến nghị ngắn: bên được đề xuất, tiêu chí ra quyết định, chênh lệch điểm, rủi ro thể hiện qua độ nhạy và bằng chứng còn thiếu.

### Tự đối chiếu

#### Bước 1: chốt điều kiện loại

| Bên | Kết luận | Căn cứ |
|---|---|---|
| A | Đủ điều kiện | Dữ kiện đề bài xác nhận đạt cả M1–M3 |
| B | Chưa đủ điều kiện ở vòng hiện tại | M2 mới có cam kết và slide, chưa có demo đủ để xác nhận điều kiện bắt buộc |
| C | Đủ điều kiện | Dữ kiện đề bài xác nhận đạt cả M1–M3 |

Tập hợp lệ là **H = {A, C}**. Kỹ thuật 98 và hỗ trợ 90 của B không bù được cửa M2 chưa được chứng minh. Kết luận này không cần suy diễn rằng B đã đạt hay trượt M1 và M3; chỉ một cửa chưa đạt yêu cầu bằng chứng đã đủ để không xếp hạng ở vòng hiện tại.

Với B, phiếu demo có thể ghi “đã nhận slide và cam kết về M2”, nhưng không ghi “đã chứng minh M2”. Phần cần chạy lại gồm đề nghị gộp đúng, từ chối tự duyệt, thử gộp nhầm N02, duyệt bởi người khác có thẩm quyền, đối chiếu còn hai khách và đủ 9 tương tác, kiểm tra nhật ký. Nếu có vòng kiểm tra lại được chấp thuận, đánh giá lại bằng cùng điều kiện; không đưa trước B vào bảng xếp hạng.

#### Bước 2: tính chi phí

| Bên | Phép tính | Tổng chi phí ba năm | Được dùng làm chi phí tham chiếu? |
|---|---|---:|---|
| A | 90 + 3 × 36 + 12 | 210 | Có |
| B | 45 + 3 × 42 + 0 | 171 | Không, hồ sơ chưa đủ điều kiện |
| C | 60 + 3 × 40 + 0 | 180 | Có |

Chi phí tham chiếu là **180**, không phải 171. B rẻ nhất trong ba báo giá nhưng không thuộc nhóm hợp lệ để chuẩn hóa điểm giá.

#### Bước 3: chấm theo trọng số đã công bố

| Bên hợp lệ | Điểm kỹ thuật | Điểm hỗ trợ | Điểm giá dùng trong tính toán | Phép tính điểm tổng | Điểm cuối | Hạng |
|---|---:|---:|---|---|---:|---:|
| A | 90 | 80 | 100 × 180 / 210 = 600/7 | 0,50 × 90 + 0,20 × 80 + 0,30 × (600/7) | 86,71 | 2 |
| C | 80 | 85 | 100 | 0,50 × 80 + 0,20 × 85 + 0,30 × 100 | 87,00 | 1 |

Điểm chưa làm tròn của A là 607/7; C là 87. Chênh lệch C hơn A là **2/7 điểm**, xấp xỉ 0,29 điểm khi trình bày. Đây là kết quả khá sát, không phải bằng chứng C vượt trội ở mọi khía cạnh. A mạnh hơn về điểm kỹ thuật; C có lợi thế giá và hỗ trợ theo dữ kiện đã cho.

#### Bước 4: phân tích độ nhạy

Thay duy nhất trọng số thành 60% kỹ thuật, 20% hỗ trợ, 20% giá. Không thay cửa bắt buộc, không đưa B trở lại và không tính lại giá tham chiếu bằng 171.

| Bên hợp lệ | Phép tính với 60%–20%–20% | Điểm cuối | Hạng trong kịch bản |
|---|---|---:|---:|
| A | 0,60 × 90 + 0,20 × 80 + 0,20 × (600/7) | 87,14 | 1 |
| C | 0,60 × 80 + 0,20 × 85 + 0,20 × 100 | 85,00 | 2 |

Thứ hạng đảo chiều: A đứng đầu khi tăng trọng số kỹ thuật và giảm trọng số giá. Phân tích này cho thấy kết quả phụ thuộc vào ưu tiên của hội đồng, đặc biệt khi khoảng cách theo bộ chính rất nhỏ.

**Bộ 50%–20%–30% vẫn là bộ dùng để ra quyết định**, vì đã được công bố. Bộ 60%–20%–20% chỉ là kịch bản phân tích độ nhạy. Không lựa chọn lại bộ trọng số sau khi xem bên nào thắng. Nếu có quyết định chính thức thay đổi tiêu chí, đó là thay đổi quy trình cần được phê duyệt, ghi nhận và áp dụng nhất quán, không phải thao tác điều chỉnh bảng tính của BA.

#### Bước 5: mẫu khuyến nghị

> Đề xuất C theo bộ trọng số đã công bố 50% kỹ thuật, 20% hỗ trợ, 30% giá. A và C đủ điều kiện; B chưa được xếp hạng do M2 mới có cam kết và slide, chưa có bằng chứng demo đạt. C có tổng chi phí ba năm 180 triệu đồng và đạt 87,00 điểm, so với A là 210 triệu đồng và 86,71 điểm. Chênh lệch chỉ khoảng 0,29 điểm. Kịch bản 60%–20%–20% làm A đứng đầu, cho thấy quyết định nhạy với ưu tiên kỹ thuật; kịch bản này không thay thế bộ tiêu chí chính. Hội đồng chốt lựa chọn trên hồ sơ bằng chứng và bộ tiêu chí đã công bố.

Trong hồ sơ nộp, gắn khuyến nghị với RFI, RFP, RFQ, nhật ký làm rõ, biên bản demo và phiếu chấm tương ứng. Mua hàng tiếp tục xử lý chào giá, điều khoản và hợp đồng theo trách nhiệm được phân công; không xem khuyến nghị của BA là hợp đồng đã được ký.

## 7. Những lỗi làm sai quyết định

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Cho B dự xếp hạng vì giá thấp và điểm kỹ thuật cao | Cho phép điểm mạnh bù một điều kiện bắt buộc chưa được chứng minh | Chốt cửa trước; loại B khỏi tập xếp hạng hiện tại |
| Dùng 171 làm giá thấp nhất rồi chỉ chấm A và C | Hồ sơ bị loại vẫn chi phối điểm của hồ sơ hợp lệ | Tính giá tham chiếu trên H = {A, C}, tức 180 |
| Coi slide là demo đạt M2 | Chưa quan sát vai trò, dữ liệu, ca từ chối và kết quả thực | Ghi “chưa chứng minh”, liệt kê phần cần chạy lại |
| Chỉ so phí ban đầu | Bỏ phí định kỳ và phí rời hệ thống | Chuẩn hóa đủ 36 tháng và cùng phạm vi |
| Làm tròn điểm giá trước khi nhân trọng số | Tạo sai lệch không cần thiết, nhất là khi điểm sát nhau | Giữ độ chính xác đến điểm tổng cuối |
| Dùng bộ 60%–20%–20% để chọn A | Thay quy tắc ra quyết định sau khi biết kết quả | Để riêng bảng độ nhạy; dùng bộ đã công bố |
| Ghi “B không có chức năng M2” | Vượt quá bằng chứng: hiện mới biết chưa chứng minh | Kết luận đúng phạm vi và đúng vòng đánh giá |
| Lấy dữ liệu hai phương án từ bài Fit-Gap | Trộn các ca độc lập, làm sai tập hồ sơ và chi phí | Giữ riêng ba hồ sơ và số liệu của đợt mua này |

## 8. Checklist trước khi trình hội đồng

- [ ] Điều kiện bắt buộc có mã, cách thử và tiêu chí đạt rõ ràng.
- [ ] Mỗi kết luận đạt có bằng chứng và người xác nhận; phần thiếu được ghi riêng.
- [ ] Không có hồ sơ chưa đủ điều kiện trong bảng xếp hạng.
- [ ] Giá tham chiếu chỉ lấy từ tập hợp lệ.
- [ ] Phạm vi chi phí, đơn vị, kỳ tính và giả định thống nhất.
- [ ] Trọng số dùng đúng bộ công bố, tổng bằng 100%, điểm thành phần cùng thang.
- [ ] Không làm tròn trung gian; có thể tính lại kết quả từ dữ liệu gốc.
- [ ] Bảng độ nhạy được ghi nhãn riêng, không thay kết luận theo bộ chính.
- [ ] Khuyến nghị phân biệt rõ người chuẩn bị bằng chứng, người quản lý mua sắm và người quyết định.

**Ghi nhớ:** điều kiện loại bảo vệ yêu cầu không được đánh đổi; trọng số giúp lựa chọn trong phần được phép đánh đổi. Tách hai tầng này là cách giữ cho một báo giá hấp dẫn không che khuất một rủi ro nghiệp vụ chưa được kiểm chứng.

