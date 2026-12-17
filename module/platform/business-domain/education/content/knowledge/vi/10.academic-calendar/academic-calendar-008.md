# Gia hạn một mốc học vụ và các quy trình bị ảnh hưởng

> **Trọng tâm bài học:** Phân tích một quyết định gia hạn từ phạm vi người học đến các công việc phụ thuộc như cấp chỗ, chốt danh sách và phát hành học phí. **Nguyên tắc cốt lõi:** Chỉ thay các mốc được phê duyệt, giữ nguyên điều kiện học vụ không được miễn trừ và lưu căn cứ phiên bản để giải thích từng kết quả xử lý.

## Mục tiêu học tập

- Phân biệt gia hạn, mở lại một cửa sổ đã đóng và xét ngoại lệ cho từng hồ sơ.
- Khoanh đúng cơ sở đào tạo, kỳ học, khóa tuyển sinh, chương trình và phiên bản chính sách.
- Lập ma trận các quy trình phụ thuộc, chỉ rõ mốc dịch chuyển và mốc giữ nguyên thay vì cộng cùng một số ngày.
- Xử lý đăng ký sát hạn, tranh suất cuối, danh sách chờ và công việc đã chạy theo hạn cũ.
- Thiết kế bằng chứng nghiệm thu để công bố quyết định, kiểm chứng kết quả và đối soát sau gia hạn.

## 1. Gia hạn không chỉ là sửa một ô ngày giờ

Một cơ sở đào tạo có thể kéo dài thời gian đăng ký học phần vì hệ thống gián đoạn, hồ sơ công nhận tín chỉ xử lý chậm, hoặc một nhóm người học chưa có đủ điều kiện thực hiện thủ tục. Dù lý do hợp lý, việc đổi hạn chót có thể tác động đến danh sách lớp, phân bổ chỗ, xếp lịch, học phí, điều kiện dự thi và tính nhất quán của hồ sơ học vụ.

Bài này tập trung vào cách phân tích **một quyết định gia hạn** trong quản lý đào tạo: xác định mốc nào được đổi, ai được hưởng, quy trình nào phải chờ hoặc thực hiện lại, và dữ liệu nào phải được giữ nguyên. Kiến thức BA nền tảng không được trình bày lại.

> Tất cả mã cơ sở, chính sách, ngày giờ và dữ liệu trong ví dụ dưới đây đều là giả định phục vụ học tập. Không dùng chúng như quy định chung cho các trường. Một hồ sơ triển khai thực tế phải dẫn đúng quyết định và quy chế có hiệu lực tại cơ sở đào tạo liên quan.

## 2. Định danh chính xác mốc được gia hạn

### 2.1. Các đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong quyết định gia hạn |
|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ `TP201`. Học phần không phải một chỗ ngồi trong lịch giảng dạy. |
| Lớp học phần | Một lần mở học phần trong kỳ, ví dụ `LH-TP201-01`, có sức chứa, lịch học, giảng viên và trạng thái mở lớp. |
| Kỳ học | Khoảng tổ chức đào tạo, ví dụ `HK1-2027-2028`; có nhiều cửa sổ nghiệp vụ khác nhau. |
| Lần đăng ký | Hồ sơ một người học đăng ký một lớp học phần trong kỳ. Phải giữ được lịch sử trạng thái, rút/hủy và quan hệ học lại theo mô hình của cơ sở. |
| Lần thi | Một lần người học dự một đợt đánh giá/thi được tổ chức theo quy chế. Không được tự sinh thêm lần thi chỉ vì hạn đăng ký học phần thay đổi. |
| Chương trình áp dụng cho khóa | Phiên bản chương trình được gán cho người học, dùng kiểm tra cấu trúc tín chỉ, tiên quyết, tương đương và yêu cầu tốt nghiệp. |

Ví dụ: gia hạn đăng ký lớp `LH-TP201-01` cho người học khóa 2025 không làm thay đổi nội dung học phần `TP201`, không sửa chương trình của khóa 2024, và không cấp thêm một lần thi cho người đang học lại.

### 2.2. Một mốc cần đủ chiều xác định

Tên “hạn đăng ký” chưa đủ để thực hiện. Cần xác định tối thiểu:

- **Cơ sở đào tạo và đơn vị quản lý:** quyết định của cơ sở nào, có áp dụng cho phân hiệu hay chương trình liên kết không.
- **Nghiệp vụ:** hạn gửi yêu cầu, hạn xác nhận đăng ký, hạn rút, hạn thanh toán hay hạn xác nhận chỗ trong danh sách chờ.
- **Kỳ và đợt:** kỳ chính, kỳ phụ, đợt đăng ký bổ sung hoặc đợt học lại.
- **Đối tượng hưởng:** toàn kỳ, một khóa, một chương trình, một tập lớp học phần hay danh sách hồ sơ xác định.
- **Phiên bản quy chế và lịch học vụ:** quy định nền, quyết định sửa đổi và thời điểm áp dụng.
- **Ngày giờ cùng múi giờ:** cách hiểu đúng tại biên đóng cửa sổ.

Một quyết định chỉ gia hạn **gửi yêu cầu** không mặc nhiên cho phép người học thanh toán muộn hoặc cho phép phòng đào tạo xác nhận yêu cầu không đủ điều kiện.

## 3. Phân biệt ba loại thay đổi

| Loại thay đổi | Tình trạng tại thời điểm có hiệu lực | Hệ quả cần phân tích |
|---|---|---|
| Gia hạn khi cửa sổ còn mở | Chưa đến hạn cũ | Duy trì cửa sổ liên tục đến hạn mới; thay lịch đóng và các công việc phụ thuộc. |
| Mở lại cửa sổ đã đóng | Hạn cũ đã qua, có thể đã chốt dữ liệu | Cần quyết định mở lại rõ ràng, xử lý công việc đã hoàn thành và khoảng thời gian bị đóng. |
| Xét ngoại lệ cá nhân/nhóm hồ sơ | Mốc chung không đổi | Chỉ xử lý trong phạm vi được duyệt; không làm mọi người học được đăng ký muộn. |

Nếu hạn cũ là 17:00 ngày 18/08 nhưng quyết định chỉ có hiệu lực lúc 12:00 ngày 19/08, khoảng thời gian giữa hai mốc không tự biến thành thời gian đăng ký hợp lệ. Phải xác định các yêu cầu đã bị từ chối trong khoảng đó có được nộp lại hay được xét theo một quy trình bù đắp riêng hay không.

Đừng ghi đè lịch sử để tạo cảm giác cửa sổ chưa từng đóng. Lịch sử cần thể hiện hạn cũ, sự kiện đóng thực tế, quyết định mở lại và thời điểm bắt đầu nhận hồ sơ trở lại.

## 4. Hồ sơ quyết định và quyền phê duyệt

Một yêu cầu gia hạn phải có lý do và bằng chứng đủ để đánh giá tác động, nhưng lý do không thay thế thẩm quyền. Cần xác nhận tại cơ sở cụ thể ai có quyền đề nghị, đánh giá, phê duyệt, công bố và vận hành thay đổi.

### 4.1. Nội dung tối thiểu của hồ sơ

| Nhóm thông tin | Cần ghi rõ |
|---|---|
| Định danh | Mã đề nghị, cơ sở đào tạo, kỳ học, đợt đăng ký và mốc bị thay đổi. |
| Căn cứ | Phiên bản quy chế, quyết định lịch học vụ hiện hành, sự cố hoặc lý do nghiệp vụ kèm bằng chứng. |
| Phạm vi | Tập người học, chương trình/khóa, lớp học phần, trường hợp loại trừ. |
| Thay đổi | Hạn cũ, hạn mới, múi giờ, cách xử lý đúng thời điểm biên và ngày giờ có hiệu lực. |
| Điều kiện | Những quy tắc giữ nguyên; ngoại lệ được duyệt riêng nếu có. |
| Phụ thuộc | Công việc hoãn, thay thế, thực hiện lại; mốc không đổi; người chịu trách nhiệm. |
| Hậu quả đã phát sinh | Danh sách đã chốt, thông báo đã gửi, khoản thu đã ghi nhận, hồ sơ đã bị từ chối. |
| Phê duyệt | Người có thẩm quyền, thời điểm phê duyệt, phiên bản quyết định. |
| Công bố và đối soát | Đối tượng nhận, thời điểm phát hành, cách kiểm chứng và xử lý sai lệch. |

### 4.2. Những phân biệt quan trọng

- Phê duyệt gia hạn không đồng nghĩa với việc đã cập nhật thành công tất cả kênh đăng ký.
- Người được phép cấu hình ngày giờ không mặc nhiên có quyền thay quy định tiên quyết, học phí hoặc điều kiện dự thi.
- Chính sách có hiệu lực phải gắn đúng cơ sở và phạm vi. Không lấy quy định của trường khác làm mặc định.
- Phiên bản chương trình áp dụng cho người học và phiên bản chính sách xử lý yêu cầu là hai căn cứ khác nhau; phải truy xuất được cả hai.

Nếu một mốc không thể giữ nguyên mà chưa có người đủ thẩm quyền chấp thuận thay đổi, hồ sơ chưa sẵn sàng để triển khai.

## 5. Lập bản đồ các quy trình bị ảnh hưởng

### 5.1. Phân loại quan hệ phụ thuộc

Không dịch toàn bộ lịch học vụ thêm hai ngày chỉ vì một hạn chót tăng hai ngày. Với mỗi mốc liên quan, xác định nó thuộc nhóm nào:

1. **Tính từ mốc gốc:** ví dụ chốt danh sách lúc 08:00 ngày kế tiếp sau khi đóng đăng ký.
2. **Cố định theo lịch đã duyệt:** ngày bắt đầu giảng dạy, đợt thi hoặc ngày nộp báo cáo.
3. **Chờ dữ liệu/trạng thái:** chỉ phát hành khoản phải thu khi lần đăng ký đã được xác nhận.
4. **Có khoảng đệm tối thiểu:** người học phải có ít nhất một khoảng thời gian được quy định từ thông báo đến hạn thanh toán.
5. **Chỉ liên quan gián tiếp:** xét tốt nghiệp cuối khóa thường không đổi ngày chỉ vì một đợt đăng ký kéo dài, nhưng có thể phải xử lý hồ sơ học lại mới phát sinh.

Một mốc có thể vừa cố định vừa cần khoảng đệm. Khi gia hạn làm mất khoảng đệm, đó là xung đột cần quyết định, không phải lý do để âm thầm bỏ điều kiện.

### 5.2. Ma trận tác động điển hình khi gia hạn đăng ký học phần

| Quy trình | Câu hỏi phải kiểm chứng | Hướng xử lý cần được quyết định |
|---|---|---|
| Công bố lớp và chỉ tiêu | Lớp còn mở? Có thay đổi sức chứa hoặc giảng viên? | Giữ nguyên chỉ tiêu hoặc phê duyệt thay đổi riêng; không tự tăng chỗ. |
| Kiểm tra điều kiện | Tiên quyết, số tín chỉ, nợ học phí, trạng thái học tập được xét ở thời điểm nào? | Dùng đúng chương trình của khóa và chính sách có hiệu lực; ghi nhận thời điểm kiểm tra. |
| Đăng ký và học lại | Còn được gửi mới, rút, đổi lớp hay chỉ hoàn thiện hồ sơ cũ? | Định nghĩa riêng từng hành vi và cửa sổ; không mở rộng ngầm tất cả quyền. |
| Danh sách chờ | Được xếp hàng đến khi nào? Có được xác nhận sau hạn đăng ký không? | Quy định hạn vào hàng chờ, thời gian giữ chỗ và thời điểm dừng thăng hạng. |
| Chốt danh sách lớp | Bản chốt cũ chưa chạy hay đã được sử dụng? | Thay lịch chưa chạy; nếu đã chốt thì phát hành bản sửa đổi và thông báo bên nhận. |
| Lịch học, phòng, giảng viên | Người học mới có trùng lịch? Có đủ phòng theo số xác nhận mới? | Kiểm tra lại trên lịch hiện hành; giữ hoặc thay lịch theo quyết định riêng. |
| Học phí và thanh toán | Khoản phải thu được tạo khi nào? Hạn trả có đủ thời gian thông báo? | Tạo/điều chỉnh khoản phải thu đúng lần đăng ký; thay hạn trả chỉ khi được duyệt. |
| Hủy vì chưa thanh toán | Công việc hủy có thể chạy trước khi khoản phải thu mới đến hạn không? | Sửa điều kiện/lịch hủy tương ứng; không hủy oan đăng ký hợp lệ mới phát sinh. |
| Điểm danh và học liệu | Người học bổ sung có nhận được quyền truy cập và danh sách lớp mới không? | Đồng bộ danh sách có phiên bản; xử lý buổi đã diễn ra theo chính sách riêng. |
| Tổ chức thi | Đã lập danh sách dự thi hay phân phòng chưa? | Nếu bị ảnh hưởng, cập nhật có kiểm soát; không bỏ điều kiện dự thi. |
| Điểm và phúc khảo | Kết quả đang phúc khảo có được dùng làm tiên quyết không? | Chỉ dùng kết quả đã có hiệu lực theo quy chế; hạn phúc khảo không tự đổi. |
| Công nhận tín chỉ | Quyết định được ghi nhận trong khoảng gia hạn có được xét không? | Kiểm tra hiệu lực, chương trình đích và thời điểm xét; tránh tính trùng tín chỉ. |
| Xét tốt nghiệp, báo cáo | Có hồ sơ hoặc số liệu đã được chốt dựa trên tập đăng ký cũ? | Đánh giá ảnh hưởng và phát hành hiệu chỉnh nếu cần; không mặc định mở lại đợt xét. |

### 5.3. Đầu ra cần có của phân tích tác động

Với mỗi quy trình bị ảnh hưởng, cần ghi: **đầu vào thay đổi, điều kiện tiếp tục, hành động bù/đổi lịch, người phụ trách và bằng chứng hoàn thành**. “Đã thông báo phòng liên quan” chưa chứng minh công việc phụ thuộc đã được điều chỉnh.

## 6. Sản phẩm mẫu: gia hạn một đợt đăng ký

### 6.1. Căn cứ và dữ kiện giả định

Cơ sở `CSDT-MA` quản lý kỳ `HK1-2027-2028`. Các dữ kiện sau chỉ áp dụng trong tình huống này:

| Thành phần | Giá trị |
|---|---|
| Quy chế học vụ | `QC-HV-MA-2027.1` |
| Lịch học vụ ban đầu | `LH-HK1-2027-v1` |
| Quyết định sửa đổi | `QD-GH-17`, ban hành 18/08/2027 lúc 15:00, hiệu lực 16:00 cùng ngày |
| Phạm vi | Đợt đăng ký bổ sung của khóa 2025 thuộc chương trình `CT-K25-v2`, tại `CSDT-MA` |
| Hạn cũ | 18/08/2027 lúc 17:00 |
| Hạn mới | 20/08/2027 lúc 17:00 |
| Múi giờ | `Asia/Ho_Chi_Minh`, UTC+07:00 trong tình huống |
| Quy tắc biên | Được tiếp nhận trước hạn đóng; đúng 17:00:00 tại hạn mới là đã đóng |
| Bắt đầu giảng dạy | 23/08/2027, giữ nguyên sau đánh giá khả thi |

Quyết định chỉ kéo dài **gửi và xác nhận đăng ký bổ sung** theo quy trình hiện hành. Không thay hạn rút học phần, không bỏ kiểm tra tiên quyết, không tự tăng chỉ tiêu và không sửa quy tắc hoàn học phí.

Theo chính sách giả định này, điều kiện học tập được xét tại thời điểm hệ thống chính thức tiếp nhận yêu cầu; kết quả dùng để kiểm tra phải đã có hiệu lực tại thời điểm đó. Đây là lựa chọn của tình huống, không phải quy tắc chung cho mọi trường.

### 6.2. Các mốc sau khi đánh giá tác động

| Công việc/mốc | Theo lịch cũ | Sau quyết định | Căn cứ |
|---|---|---|---|
| Đóng đăng ký bổ sung | 18/08 lúc 17:00 | 20/08 lúc 17:00 | Nội dung gia hạn được duyệt. |
| Chốt danh sách lớp | 19/08 lúc 08:00 | 21/08 lúc 08:00 | Quy tắc chốt sáng ngày kế tiếp sau đóng đăng ký. |
| Phát hành thông báo khoản phải thu | 19/08 lúc 10:00 | 21/08 lúc 10:00 | Phụ thuộc danh sách đã chốt; quyết định đã bao gồm lịch thay thế. |
| Hạn thanh toán | 25/08 lúc 17:00 | Giữ nguyên | Chính sách yêu cầu tối thiểu 72 giờ từ thông báo hợp lệ; khoảng mới là 103 giờ. |
| Bắt đầu giảng dạy | 23/08 | Giữ nguyên | Không phát sinh thiếu phòng/giảng viên; việc thu sau ngày bắt đầu học được chính sách tình huống cho phép. |
| Hạn rút và quy tắc hoàn phí | Theo lịch/quy chế riêng | Giữ nguyên | Không thuộc phạm vi gia hạn này. |

Khoảng 103 giờ được tính từ 10:00 ngày 21/08 đến 17:00 ngày 25/08. Nếu một thông báo khoản phải thu chỉ được phát hành thành công lúc 18:00 ngày 23/08, người học đó chỉ còn 47 giờ đến hạn trả chung. Trường hợp này cần cơ chế xử lý được duyệt, chẳng hạn hạn thanh toán riêng hoặc phát hành điều chỉnh. Không được coi lịch dự kiến phát hành là bằng chứng rằng người học đã được thông báo đúng hạn.

### 6.3. Những điều không thay đổi

- Học phần `TP201` vẫn yêu cầu tiên quyết theo `CT-K25-v2`.
- Lớp `LH-TP201-01` vẫn có tối đa 40 chỗ.
- Người học phải được kiểm tra trùng lịch trên các đăng ký đang có hiệu lực.
- Hồ sơ học lại phải được phân biệt với lần đăng ký trước và tuân thủ điều kiện học lại của `QC-HV-MA-2027.1`.
- Người học thuộc khóa/chương trình ngoài phạm vi không được hưởng hạn mới chỉ vì cùng nhìn thấy một lớp trên cổng đăng ký.

### 6.4. Bộ đầu ra và tiêu chí nghiệm thu đầu-cuối

Bộ sản phẩm phân tích gồm hồ sơ `QD-GH-17` ở mục 6.1, ma trận mốc ở mục 6.2 và các tiêu chí dưới đây. Đây là **đầu ra mong đợi để nghiệm thu**, không phải tuyên bố đã triển khai tại một cơ sở thật.

Nhánh thành công giả định: Bình thuộc đúng phạm vi, có quyết định công nhận `TP101` hiệu lực 09:00 ngày 19/08 phù hợp `CT-K25-v2`, không trùng lịch và đạt các điều kiện học vụ còn lại. Yêu cầu đến 16:59:59 ngày 20/08; tại lượt cấp chỗ có 39/40 xác nhận, không có giữ chỗ, hàng chờ hay yêu cầu ưu tiên trước Bình. Sau khi xác nhận, lớp đạt 40/40. Lần đăng ký của Bình đi vào danh sách chốt 08:00 ngày 21/08, phát sinh đúng một khoản phải thu được thông báo hợp lệ 10:00 cùng ngày; hạn trả 17:00 ngày 25/08 còn 103 giờ. Quyền học liệu và danh sách giảng viên phải có Bình trước buổi học đầu 23/08; cuối đợt, đối soát không còn công việc đóng theo hạn cũ hoặc thu trùng.

| Mã | Cho trước | Khi | Thì / bằng chứng cần lưu |
|---|---|---|---|
| GH-01 | `QD-GH-17` được người có thẩm quyền phê duyệt, hiệu lực 16:00 ngày 18/08 | Thay lịch đăng ký bổ sung của đúng khóa/chương trình | Hồ sơ lịch mới liên kết bản `LH-HK1-2027-v1` và quyết định sửa đổi; có phạm vi, hạn cũ/mới, múi giờ và dấu vết người thực hiện. Không ghi đè bản cũ. |
| GH-02 | Công việc đóng cũ dự kiến chạy 17:00 ngày 18/08 | Quyết định đã có hiệu lực và người đúng phạm vi đăng ký ngày 19/08 | Không đóng theo hạn cũ; lưu kết quả kiểm chứng cả cổng tiếp nhận lẫn công việc phụ thuộc. Ngoài phạm vi vẫn theo lịch áp dụng riêng, không tự hưởng hạn mới. |
| GH-03 | Hồ sơ Bình như nhánh thành công | Xét điều kiện tại thời điểm tiếp nhận rồi phân bổ suất cuối | Tạo đúng một lần đăng ký xác nhận vào `LH-TP201-01` trong `HK1-2027-2028`, lưu chương trình, quyết định công nhận và thứ tự tiếp nhận; tổng chỗ là 40/40. Không tạo lần thi cho tín chỉ công nhận. |
| GH-04 | Trong một ca kiểm chứng độc lập có hai yêu cầu đủ điều kiện cùng tranh một chỗ | Phân bổ theo thứ tự tiếp nhận chính thức | Chỉ một xác nhận; người còn lại vào hàng chờ nếu còn quyền xếp chờ. Lưu thứ tự phân xử; gửi lại cùng yêu cầu không chiếm thêm chỗ. |
| GH-05 | Yêu cầu mới đến đúng 17:00:00 ngày 20/08 | Kiểm tra quy tắc biên | Từ chối do đóng cửa sổ dù giao diện còn nút; lưu thời điểm tiếp nhận và lý do. Yêu cầu đến trước hạn được hoàn tất xử lý theo mục 8.1, không được đổi lựa chọn sau hạn. |
| GH-06 | Đã đóng đúng hạn, các yêu cầu đúng hạn đã được xử lý | Chốt danh sách 21/08 và phát hành khoản phải thu | Danh sách lớp, quyền học liệu và học phí khớp các lần đăng ký; không thu trùng. Có bằng chứng thông báo thực tế và phép tính khoảng đệm, không chỉ lịch phát hành dự kiến. |

Ba lựa chọn thiết kế cần bảo vệ khi duyệt sản phẩm:

1. **Tách lịch gốc và quyết định sửa đổi:** Giữ được căn cứ vì sao cùng một lớp nhưng người thuộc/ngoài phạm vi có thể chịu hạn khác nhau; một ngày hiển thị chung không đủ giải thích quyền đăng ký.
2. **Tách đúng hạn, đủ điều kiện và còn chỗ:** Ba kết quả này dùng các bằng chứng khác nhau. Nhờ đó không biến việc công nhận tiên quyết trong thời gian gia hạn thành quyền vượt sức chứa hoặc bỏ qua trùng lịch.
3. **Tách lịch dự kiến và kết quả hoàn tất thực tế:** Việc chuyển lịch chốt danh sách không chứng minh học phí đã thông báo thành công. Nghiệm thu phải kiểm tra đầu ra bên nhận và thời gian thực tế để tránh hủy đăng ký do lỗi vận hành.

**Nhánh ngoại lệ:** Nếu thông báo của Bình chỉ thành công lúc 18:00 ngày 23/08, GH-06 chưa đạt vì còn 47 giờ, thiếu 25 giờ so với mức 72 giờ của `QC-HV-MA-2027.1`. Ghi nhận hồ sơ tồn, giao đơn vị tài chính phối hợp đào tạo trình phương án có thẩm quyền; nếu chọn đủ 72 giờ thì hạn riêng sớm nhất là 18:00 ngày 26/08 và phải được phê duyệt, không tự áp dụng. Cần kiểm soát công việc hủy vì chưa trả tiền theo phương án được duyệt và thông báo lại cho Bình; không đánh dấu đã khắc phục chỉ vì đã gửi đề nghị.

## 7. Điều kiện học vụ trong phần thời gian được gia hạn

### 7.1. Tiên quyết và chương trình theo khóa

Không kiểm tra mọi người học bằng một danh mục tiên quyết “mới nhất” duy nhất. Phải đi từ người học đến chương trình đang áp dụng, rồi đến điều kiện của học phần trong chương trình đó.

Ví dụ, `TP101` là tiên quyết của `TP201` trong `CT-K25-v2`. Một kết quả đạt `TP101` có hiệu lực ngày 19/08 có thể giúp người học đủ điều kiện trong phần thời gian gia hạn **vì chính sách tình huống xét tại thời điểm tiếp nhận**. Nếu một cơ sở quy định kết quả phải được xác lập trước một ngày chốt riêng, kéo dài hạn gửi yêu cầu không tự kéo dài ngày chốt kết quả ấy.

Cần lưu được căn cứ đã dùng để ra quyết định: chương trình áp dụng, quy tắc tiên quyết, kết quả có hiệu lực và thời điểm kiểm tra. Khi điểm thay đổi sau đó, không sửa ngầm lịch sử thành “đã đủ điều kiện ngay từ đầu”.

### 7.2. Phúc khảo và công nhận tín chỉ

- “Đã nộp đơn phúc khảo” không đồng nghĩa với “đã đạt tiên quyết”. Chỉ kết quả được xác lập có hiệu lực theo quy chế mới được dùng, trừ khi có ngoại lệ được duyệt rõ ràng.
- “Đã nộp hồ sơ công nhận tín chỉ” cũng chưa phải tín chỉ đã được công nhận. Phải có quyết định có hiệu lực và xác định học phần tương đương trong chương trình đích.
- Công nhận tín chỉ có thể đáp ứng tiên quyết hoặc yêu cầu tích lũy theo chính sách, nhưng không tự tạo một lần đăng ký lớp và không tạo một lần thi.
- Nếu chính sách cho phép đăng ký có điều kiện trong lúc chờ quyết định, cần tách trạng thái này với đăng ký đã xác nhận, quy định việc giữ chỗ, thu phí và hạn hoàn tất. Gia hạn thông thường không tự cấp quyền đăng ký có điều kiện.

### 7.3. Học lại và trùng lịch

Một lần đăng ký học lại là nghiệp vụ mới có liên hệ đến lịch sử học tập, không phải mở lại hoặc sửa lần đăng ký đã kết thúc của kỳ trước. Cần kiểm tra điều kiện được học lại, hạn mức tín chỉ, quy tắc tính phí và cách dùng kết quả theo phiên bản chính sách áp dụng.

Đồng thời, trùng lịch phải được xét trên lịch lớp hiện hành. Một người đủ tiên quyết vẫn có thể bị từ chối nếu `LH-TP201-01` trùng một buổi học bắt buộc với lớp đã xác nhận. Không bỏ kiểm tra này để giải quyết hồ sơ sát hạn.

Nếu lịch được thay đổi sau khi người học đã đăng ký hợp lệ, phải xử lý xung đột theo quy trình điều chỉnh lịch và bảo vệ quyền lợi người học. Không ghi lại kết quả kiểm tra cũ thành lỗi của người học.

## 8. Suất cuối, danh sách chờ và thời điểm đóng

### 8.1. Chọn một thời điểm có thẩm quyền

Cần phân biệt thời điểm người học bấm nút, thời điểm cổng chính thức tiếp nhận yêu cầu và thời điểm cán bộ/hệ thống hoàn tất xử lý. Trong tình huống `CSDT-MA`, mốc quyết định việc đúng hạn là **thời điểm tiếp nhận được ghi nhận chính thức**.

Quy tắc diễn đạt được như sau:

```text
Yêu cầu thuộc phạm vi được gia hạn
VÀ được tiếp nhận trước 20/08/2027 17:00:00 UTC+07:00
VÀ thỏa các điều kiện học vụ áp dụng
THÌ mới được xét cấp chỗ/xếp hàng chờ theo quy định.

Đúng hạn không bảo đảm còn chỗ.
Còn chỗ không cho phép bỏ qua hạn hoặc điều kiện học vụ.
```

Nếu yêu cầu được tiếp nhận hợp lệ trước hạn nhưng xử lý xong sau hạn, chính sách phải nêu rõ cách xử lý. Tình huống này cho phép hoàn tất xử lý yêu cầu đã được tiếp nhận đúng hạn; người học không được dùng thời gian xử lý đó để sửa yêu cầu thành một lựa chọn khác sau khi đóng.

### 8.2. Tranh suất cuối

Giả sử lớp `LH-TP201-01` có 39/40 chỗ đã xác nhận. Hai yêu cầu đủ điều kiện đến sát nhau trước hạn:

- Người A được tiếp nhận lúc 16:59:58.
- Người B được tiếp nhận lúc 16:59:59.

Chính sách tình huống ưu tiên theo thứ tự tiếp nhận chính thức. Kết quả hợp lệ là một người được xác nhận, người còn lại được xếp danh sách chờ nếu còn thời gian/quyền xếp chờ. Không được xác nhận cả hai thành 41/40 chỉ vì cả hai cùng nhìn thấy còn một chỗ.

Cần quy định cách phân xử khi thời điểm có cùng độ chính xác, chẳng hạn thứ tự tiếp nhận duy nhất do hệ thống ghi nhận. Không để cán bộ tự chọn sau khi biết danh tính hai người. Nếu đăng ký có cơ chế giữ chỗ trước xác nhận, số chỗ còn lại phải tính cả các giữ chỗ đang có hiệu lực, tránh bán cùng một suất hai lần.

### 8.3. Gia hạn và danh sách chờ

Danh sách chờ có thể có mốc vào hàng, mốc được mời nhận chỗ và hạn xác nhận khác nhau. Quyết định phải trả lời:

- Thứ tự hàng chờ cũ có được giữ nguyên không?
- Người trong hàng chờ có được thông báo về phần thời gian mới không?
- Một lời mời đã hết hạn trước quyết định có được khôi phục không?
- Một lời mời đang có hiệu lực có được tăng thời gian hay giữ nguyên?
- Sau khi đóng đăng ký, chỗ trống phát sinh có còn được phân bổ không?

Trong ví dụ này, `QC-HV-MA-2027.1` quy định lời mời giữ chỗ tối đa 30 phút, nhưng không vượt quá hạn đóng đăng ký hiện hành; người học phải được hiển thị hạn xác nhận thực tế. Vì vậy, lời mời phát lúc 16:50 ngày 20/08 chỉ còn 10 phút. Sau 17:00, không tự động cấp một lời mời mới theo cửa sổ đã đóng.

Lời mời đã hết hạn không tự sống lại khi sửa lịch. Nếu cơ sở muốn bù cơ hội cho nhóm chịu ảnh hưởng, phải duyệt cách khôi phục và thứ tự ưu tiên, tránh đẩy lùi người đang chờ hợp lệ. Các cơ sở có thể chọn quy tắc khác, nhưng phải ghi rõ và kiểm chứng theo chính sách của mình.

## 9. Xử lý công việc đã chạy theo hạn cũ

### 9.1. Chưa chạy, đang chạy và đã hoàn thành là ba trường hợp khác nhau

| Trạng thái công việc | Ví dụ | Cách phân tích |
|---|---|---|
| Chưa chạy | Lịch đóng đăng ký vào 17:00 ngày 18/08 | Thay thế lịch cũ; bảo đảm lịch cũ không còn đóng cửa sổ sau khi quyết định có hiệu lực. |
| Đang chạy | Đang tổng hợp danh sách hoặc tạo khoản phải thu | Xác định phạm vi đã xử lý; dừng/chốt đợt an toàn hoặc hoàn tất có kiểm soát; đối soát phần còn lại. |
| Đã hoàn thành | Danh sách lớp đã gửi cho giảng viên | Giữ dấu vết bản đã gửi; phát hành bản sửa đổi với phần tăng/giảm rõ ràng. |

Trong tình huống chính, quyết định có hiệu lực trước hạn cũ nên cần kiểm chứng công việc đóng theo `LH-HK1-2027-v1` không còn thực thi lúc 17:00 ngày 18/08. Chỉ sửa ngày hiển thị trên cổng không đáp ứng yêu cầu này.

### 9.2. Nếu phát sinh mở lại sau khi đã chốt

Một nhánh khác là cơ sở đã đóng cửa sổ và gửi danh sách lớp. Khi đó cần:

1. Xác định bản dữ liệu nào đã chốt, đã chuyển cho ai và ai đã sử dụng.
2. Giữ bản cũ để giải thích các quyết định đã được đưa ra lúc đó.
3. Xác định lại những đầu ra thực sự cần thay đổi: danh sách lớp, quyền học liệu, khoản phải thu, báo cáo hoặc phân phòng.
4. Phát hành bản thay thế có phiên bản và chỉ rõ phần chênh lệch.
5. Kiểm tra bên nhận đã áp dụng bản nào; xử lý trường hợp danh sách lớp mới nhưng học phí vẫn theo bản cũ.

Không xóa toàn bộ dữ liệu cũ để tạo lại từ đầu. Khoản đã thu, chứng từ đã phát hành và kết quả học tập có quy trình điều chỉnh riêng. Gia hạn không phải quyền sửa trực tiếp những dữ liệu này.

### 9.3. Chống xử lý lặp ở mức nghiệp vụ

Một yêu cầu gửi lại do mất kết nối không được tạo hai lần đăng ký đang có hiệu lực hoặc hai khoản phải thu cho cùng nghiệp vụ. Tương tự, chạy lại việc đồng bộ danh sách không được làm mất lịch sử điểm danh đã ghi.

Đối soát tối thiểu cần chứng minh:

- Mỗi xác nhận có đúng đối tượng, lớp và kỳ học.
- Số chỗ xác nhận/giữ chỗ không vượt sức chứa được duyệt.
- Không có khoản phải thu trùng do phát hành lại.
- Hồ sơ rút/hủy vẫn giữ lịch sử và quan hệ điều chỉnh tài chính tương ứng.
- Mỗi phiên bản danh sách có thời điểm chốt, phạm vi và căn cứ lịch học vụ.

## 10. Triển khai quyết định và truyền thông nhất quán

Một luồng nghiệp vụ phù hợp có thể gồm:

```mermaid
flowchart TD
    A[Đề nghị gia hạn có phạm vi] --> B[Đánh giá điều kiện và các phụ thuộc]
    B --> C{Đủ thẩm quyền và phương án khả thi?}
    C -->|Chưa| D[Làm rõ hoặc điều chỉnh đề nghị]
    D --> B
    C -->|Có| E[Phê duyệt phiên bản quyết định]
    E --> F[Cập nhật mốc và thay công việc phụ thuộc]
    F --> G[Kiểm chứng trước thời điểm có hiệu lực]
    G --> H[Công bố và vận hành theo hạn mới]
    H --> I[Đóng cửa sổ và đối soát]
    I --> J[Chốt kết quả cùng bằng chứng]
```

Đây là luồng tham khảo, không phải cơ cấu thẩm quyền cố định cho mọi cơ sở. Nếu việc kiểm chứng không đạt, phải xử lý trước khi thông báo rằng gia hạn đã sử dụng được; nếu quyết định đã được công bố, phải có thông báo sự cố và phương án hỗ trợ tương ứng.

### 10.1. Nội dung thông báo cho người học

Thông báo cần nêu ngắn gọn nhưng đủ:

- Cơ sở, kỳ, đợt và nhóm người học được áp dụng.
- Hạn mới đầy đủ ngày giờ, múi giờ và thời điểm bắt đầu áp dụng.
- Những hành vi được phép thực hiện trong phần thời gian gia hạn.
- Điều kiện, sức chứa và thứ tự danh sách chờ vẫn áp dụng.
- Các mốc không đổi có ý nghĩa trực tiếp, nhất là thanh toán, rút và bắt đầu học.
- Kênh tiếp nhận sự cố và căn cứ quyết định.

Không thông báo “mọi thủ tục được lùi hai ngày” nếu chỉ hạn đăng ký thay đổi. Không hứa “đăng ký được” cho mọi người khi còn phải kiểm tra điều kiện và chỉ tiêu.

### 10.2. Nội dung cho các đơn vị vận hành

Phòng đào tạo, đơn vị chuyên môn, tài chính, giảng viên và bộ phận quản lý hệ thống cần cùng biết phiên bản lịch nào đang có hiệu lực, đầu ra nào bị thay thế và việc gì vẫn giữ nguyên. Bên nhận chỉ cần dữ liệu phù hợp nhiệm vụ; không gửi tràn lan hồ sơ học tập cá nhân để giải thích một quyết định lịch học vụ.

Khi quyết định chỉ áp dụng một nhóm, cổng đăng ký và thông báo cá nhân phải phản ánh cùng phạm vi. Một tin chung không thể thay cho việc kiểm tra đúng quyền thực hiện của từng người học.

## 11. Bộ kiểm chứng trước và sau gia hạn

Bộ kiểm chứng cần dựa trên dữ kiện và chính sách được duyệt, không chỉ kiểm tra ngày trên màn hình.

| Ca kiểm chứng | Kết quả cần có trong tình huống `CSDT-MA` |
|---|---|
| Người học thuộc phạm vi gửi ngày 19/08, đủ mọi điều kiện, lớp còn chỗ | Được xét theo hạn mới, không bị chặn bằng hạn cũ. |
| Người học ngoài phạm vi gửi sau hạn cũ | Không được hưởng hạn mới; có lý do từ chối xác định. |
| Công việc đóng theo lịch cũ chạy lúc 17:00 ngày 18/08 | Không được đóng cửa sổ đã chuyển sang phiên bản mới. |
| Yêu cầu được tiếp nhận lúc 16:59:59 ngày 20/08 | Được xét đúng hạn; vẫn phải kiểm tra điều kiện và chỗ. |
| Yêu cầu được tiếp nhận đúng 17:00:00 ngày 20/08 | Bị coi là quá hạn theo quy tắc biên đã công bố. |
| Hai yêu cầu cùng tranh một chỗ | Tối đa một xác nhận; thứ tự phân bổ có bằng chứng. |
| Đủ tiên quyết nhưng trùng lịch | Không được xác nhận nếu không có cơ chế ngoại lệ hợp lệ. |
| Đang chờ kết quả phúc khảo để đạt tiên quyết | Không coi là đạt chỉ dựa vào đơn đã nộp. |
| Tín chỉ được công nhận có hiệu lực ngày 19/08 | Xét đúng chương trình và thời điểm; không tạo lần thi giả hoặc tính tín chỉ hai lần. |
| Người học đăng ký học lại | Có lần đăng ký phù hợp và liên hệ lịch sử; không sửa lần đăng ký cũ thành mới. |
| Lời mời danh sách chờ phát lúc 16:50 ngày 20/08 | Hạn xác nhận hiển thị là 17:00, không phải 17:20. |
| Thông báo khoản phải thu phát muộn, còn dưới 72 giờ | Phát hiện vi phạm khoảng đệm và đưa vào xử lý; không tự đánh dấu đã thông báo đúng hạn. |
| Gửi lại cùng yêu cầu do gián đoạn | Không tạo thêm đăng ký hoặc khoản phải thu trùng. |
| Mở lại sau khi đã chốt danh sách | Có phiên bản sửa đổi và đối soát bên nhận; lịch sử bản cũ được giữ. |

### Dấu hiệu có thể kết thúc đợt gia hạn

Đợt gia hạn chỉ nên được coi là hoàn tất vận hành khi:

1. Cửa sổ đã đóng đúng hạn mới và đúng phạm vi.
2. Các yêu cầu được tiếp nhận đúng hạn đã có kết quả hoặc danh sách tồn có người chịu trách nhiệm và hạn xử lý.
3. Chỗ xác nhận, giữ chỗ và danh sách chờ đã được đối soát.
4. Danh sách lớp, học phí và quyền truy cập phản ánh cùng trạng thái nghiệp vụ.
5. Công việc dựa trên lịch cũ không còn gây thay đổi sai.
6. Các trường hợp ngoại lệ, khiếu nại và điều chỉnh có căn cứ truy xuất được.

Không dùng chỉ số “không còn yêu cầu mới” làm bằng chứng duy nhất rằng mọi quy trình phụ thuộc đã hoàn tất.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cộng thêm hai ngày cho mọi hạn trong kỳ | Nhầm quan hệ phụ thuộc với cùng một lịch; có thể dịch cả ngày học hoặc hạn rút không được duyệt | Sai: lùi toàn bộ lịch. Đúng: phân loại từng mốc theo mục 5; chỉ thay hạn đăng ký, chốt danh sách và phát hành học phí theo `QD-GH-17`. |
| Chỉ đổi hạn hiển thị trên cổng | Bỏ sót công việc đóng hoặc hủy tự động; người học vẫn bị chặn theo hạn cũ | Sai: dùng ảnh giao diện làm bằng chứng duy nhất. Đúng: kiểm chứng yêu cầu ngày 19/08 và công việc dự kiến đóng ngày 18/08 trên đúng phạm vi. |
| Dùng chương trình mới nhất hoặc đơn phúc khảo để kết luận đạt tiên quyết | Không gắn kết quả có hiệu lực với chương trình của khóa; xác nhận sai người học chưa đủ điều kiện | Sai: có đơn là đủ. Đúng: đối chiếu `CT-K25-v2`, kết quả/quyết định hiệu lực tại thời điểm xét; ngoại lệ có điều kiện phải được duyệt riêng. |
| Cho hai người cùng xác nhận vì cả hai đều thấy còn một suất | Đọc sức chứa nhưng không bảo vệ thứ tự phân bổ; gây 41/40 và khiếu nại | Sai: mỗi màn hình giữ một suất cuối riêng. Đúng: cấp tối đa một chỗ theo thứ tự tiếp nhận có bằng chứng, tính cả giữ chỗ còn hiệu lực và kiểm tra lại tổng chỗ. |
| Tự khôi phục lời mời đã hết hạn hoặc cho đủ 30 phút bất kể giờ đóng | Nhầm việc gia hạn cửa sổ với gia hạn từng lời mời; phá thứ tự hàng chờ hoặc nhận chỗ sau hạn | Sai: mời 16:50, hết hạn 17:20 ngày 20/08. Đúng: hết hạn 17:00 theo chính sách tình huống; khôi phục lời mời cũ cần phương án riêng được duyệt. |
| Coi thông báo dự kiến 21/08 là thông báo thành công cho mọi hồ sơ | Không kiểm tra kết quả gửi; người thực nhận 23/08 không đủ khoảng đệm và có thể bị hủy oan | Sai: ghi lùi ngày thông báo để đủ 72 giờ. Đúng: giữ giờ thực tế, tính 47 giờ và trình hạn riêng/điều chỉnh có thẩm quyền trước khi xử lý chế tài. |
| Xóa lần đăng ký kỳ trước để dùng cho học lại rồi chạy lại thu phí | Gộp học phần, lần đăng ký và lần thi; làm mất lịch sử hoặc phát sinh khoản thu trùng | Sai: đổi kỳ trên hồ sơ cũ. Đúng: tạo lần đăng ký học lại liên hệ lịch sử, giữ kết quả/lần thi cũ; đối soát chỉ một khoản phải thu cho cùng nghiệp vụ hiện tại. |

## Bài thực hành

Các bài độc lập, không cộng dồn chỗ hoặc hồ sơ giữa các bài. Trừ giả định bổ sung được nêu riêng, dùng `CSDT-MA`, `HK1-2027-2028`, `QC-HV-MA-2027.1`, `CT-K25-v2` và `QD-GH-17` của sản phẩm mẫu; mọi thời điểm đều UTC+07:00 trong năm 2027.

### Bài 1. Khoanh phạm vi quyết định

**Đầu vào:** Ngày 19/08, ba yêu cầu đều đủ các điều kiện học tập và lớp còn chỗ: A thuộc khóa 2025, `CT-K25-v2`, xin đăng ký bổ sung; B thuộc khóa 2024 xin đăng ký bổ sung; C thuộc khóa 2025, `CT-K25-v2`, xin kéo dài hạn rút học phần. Hạn rút của C theo lịch riêng đã hết; không có ngoại lệ khác.

**Đầu ra:** Lập bảng ba dòng, nêu yêu cầu nào được dùng hạn mới, lý do và căn cứ cần lưu. Không biến yêu cầu rút thành yêu cầu đăng ký.

### Bài 2. Tính mốc phụ thuộc và khoảng đệm

**Đầu vào:** Đăng ký đóng 17:00 ngày 20/08; chốt danh sách 08:00 hôm sau; dự kiến phát hành học phí 10:00 cùng ngày; hạn trả chung 17:00 ngày 25/08. Riêng hồ sơ D chỉ nhận thông báo hợp lệ 18:00 ngày 23/08; mức tối thiểu là 72 giờ.

**Đầu ra:** Ghi mốc chốt/phát hành mới, tính số giờ còn lại của đợt thông báo đúng kế hoạch và của D, tính phần thiếu và hạn riêng sớm nhất nếu chọn bảo đảm đủ 72 giờ. Phân biệt kết quả tính với quyền phê duyệt hạn riêng.

### Bài 3. Danh sách chờ sát giờ đóng

**Đầu vào:** Ca độc lập tại `LH-TP201-01` có 39/40 xác nhận và một lời mời giữ chỗ cho E phát lúc 16:50 ngày 20/08. Không có người chờ khác; tổng xác nhận cộng giữ chỗ là 40. E không xác nhận trước hạn; F đủ điều kiện gửi yêu cầu mới lúc 17:00:00. Chính sách giữ chỗ tối đa 30 phút nhưng không vượt hạn đóng.

**Đầu ra:** Xác định hạn lời mời, số chỗ xác nhận/giữ chỗ sau khi hết hạn và quyết định với F. Viết thêm một tiêu chí nghiệm thu bảo đảm có chỗ trống không đồng nghĩa mở lại đăng ký.

### Bài 4. Thiết kế khắc phục đóng sai theo hạn cũ

**Đầu vào:** Dù quyết định đã hiệu lực 16:00 ngày 18/08, công việc cũ vẫn đóng cổng 17:00 cùng ngày. Sự cố được phát hiện 09:00 ngày 19/08; có 12 bản ghi bị từ chối do đóng cửa sổ, chưa đánh giá điều kiện học tập. Không có bản chốt mới hay khoản thu bổ sung; chưa có quyết định khôi phục hồ sơ. Không giả định 12 hồ sơ đều đủ điều kiện hoặc mọi thao tác thất bại đều có bản ghi.

**Đầu ra:** Soạn phương án trình duyệt gồm: tập ảnh hưởng và bằng chứng cần thu; cách khôi phục cửa sổ đến hạn đã duyệt; cách xét lại 12 hồ sơ và tiếp nhận phản ánh bị thiếu; cách quyết định thứ tự cấp chỗ; ít nhất ba tiêu chí nghiệm thu và điều kiện kết thúc sự cố. Không tự ghi lùi giờ tiếp nhận hay xác nhận hàng loạt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** A được xét theo hạn mới vì đúng khóa, chương trình và hành vi đăng ký bổ sung. B không hưởng `QD-GH-17` vì ngoài phạm vi; phải xét theo lịch của B, không suy ra được đăng ký muộn. C không hưởng gia hạn cho hành vi rút vì quyết định giữ nguyên hạn rút, nên không giải quyết quá hạn nếu chưa có ngoại lệ được duyệt. Mỗi dòng lưu cơ sở, kỳ, khóa/chương trình, hành vi, thời điểm và căn cứ lịch/quyết định; còn chỗ không thay thế điều kiện phạm vi.
2. **Bài 2:** Chốt 08:00 ngày 21/08, dự kiến thông báo 10:00 cùng ngày. Từ 21/08 10:00 đến 25/08 17:00 có 103 giờ, đạt 72 giờ nếu thông báo thực sự thành công lúc đó. D chỉ còn 47 giờ, thiếu 25 giờ; đủ 72 giờ từ lúc D được thông báo là 26/08 18:00. Đây là hạn sớm nhất theo phép tính cho phương án hạn riêng, chưa phải quyền tự sửa hạn; cần phê duyệt, thông báo và điều chỉnh công việc hủy theo quyết định.
3. **Bài 3:** Lời mời hết hạn 17:00 ngày 20/08, không phải 17:20. Nếu E không xác nhận trước hạn, giữ chỗ hết hiệu lực, còn 39 xác nhận và 0 giữ chỗ, tức trống một suất. F đến đúng 17:00:00 là quá hạn, không được tự xác nhận hoặc nhận lời mời mới. Tiêu chí: Cho trước cửa sổ đã đóng và lớp còn một chỗ, khi F nộp lúc 17:00:00, thì từ chối đúng lý do quá hạn, không tăng xác nhận và lưu dấu thời gian chính thức; suất trống không tạo quyền mở lại.
4. **Bài 4:** Giữ bản lịch cũ, `QD-GH-17`, nhật ký công việc đóng và 12 bản từ chối; xác định khoảng đóng sai từ 18/08 17:00 đến khi phục hồi thực tế, không mặc định kết thúc lúc phát hiện 09:00. Sau xác nhận thẩm quyền vận hành, khôi phục cửa sổ đúng phạm vi/hạn mới và vô hiệu công việc đóng cũ. Trình cơ chế nộp lại/xét bù cho 12 hồ sơ và kênh phản ánh các thao tác không có bản ghi; từng hồ sơ vẫn phải xét chương trình, tiên quyết, lịch và chỗ. Nếu cần dùng thời điểm trước đó để ưu tiên, phải có bằng chứng và quy tắc được duyệt, không tự sửa giờ tiếp nhận. Ba tiêu chí tối thiểu: người đúng phạm vi gửi sau phục hồi được tiếp nhận theo hạn mới; mọi hồ sơ đã xác định ảnh hưởng có kết quả hoặc người phụ trách/hạn xử lý; phân bổ có căn cứ, không vượt sức chứa hoặc tạo đăng ký/khoản thu trùng. Kết thúc sự cố khi đã kiểm chứng công việc cũ không tái đóng sai, đối soát tập ảnh hưởng và công bố kết quả/phương án còn tồn theo thẩm quyền, không chỉ khi cổng mở lại.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Dùng đúng dữ kiện giả định của `CSDT-MA` ở mục 6 đến mục 8; người học được nêu thuộc khóa 2025, `CT-K25-v2`, trong phạm vi quyết định. Các câu xét độc lập; với câu liên quan cấp chỗ, giả sử lớp `LH-TP201-01` có 39/40 chỗ đã xác nhận, không có giữ chỗ và không có người chờ trước đó:

1. An gửi yêu cầu được tiếp nhận lúc 16:59:58 ngày 20/08. An đã đạt `TP101` theo kết quả có hiệu lực ngày 19/08, nhưng trùng lịch học bắt buộc với một lớp đang xác nhận. Có được cấp suất cuối không?
2. Bình không trùng lịch và có quyết định công nhận tín chỉ `TP101` có hiệu lực lúc 09:00 ngày 19/08, phù hợp `CT-K25-v2`. Yêu cầu của Bình được tiếp nhận lúc 16:59:59 ngày 20/08. Có thể xét cấp chỗ không?
3. Chi đủ điều kiện nhưng yêu cầu được tiếp nhận đúng 17:00:00 ngày 20/08. Giao diện trên máy Chi vẫn hiện nút đăng ký. Có được xét đúng hạn không?
4. Dũng đã trượt `TP201` ở kỳ trước và hỏi việc gia hạn có cho thêm một lần thi ở kỳ trước không. Cần giải thích thế nào?
5. Khoản phải thu của một người được thông báo hợp lệ lúc 18:00 ngày 23/08, vẫn có hạn trả 17:00 ngày 25/08. Vì sao không thể kết luận rằng quyết định giữ nguyên hạn thanh toán đã được thực hiện đúng cho người này?
6. Sau khi quyết định có hiệu lực, cổng hiển thị hạn mới nhưng công việc tự động vẫn đóng cửa sổ theo hạn cũ. Sai lệch nằm ở đâu và cần khôi phục dữ kiện gì?
7. Vì sao phải giữ cả bản lịch gốc lẫn quyết định sửa đổi thay vì chỉ lưu hạn mới?

<details>
<summary>Gợi ý tự đối chiếu 7 câu hỏi</summary>

1. **An không được xác nhận** do trùng lịch. Việc tiên quyết mới có hiệu lực trong phần thời gian gia hạn được xét theo chính sách tình huống, nhưng không loại bỏ điều kiện về lịch. Một yêu cầu bị từ chối do không đủ điều kiện không được chiếm suất cuối.
2. **Bình có thể được xét cấp suất cuối** vì tín chỉ được công nhận đã có hiệu lực, đúng chương trình và yêu cầu đến trước hạn; vẫn cần xác nhận tại thời điểm cấp chỗ rằng suất đó còn trống và các điều kiện khác đều đạt. Không tạo lần thi để đại diện cho tín chỉ được công nhận.
3. **Chi quá hạn** theo quy tắc biên đã công bố. Nút còn hiện là lỗi hiển thị cần sửa, không phải căn cứ tự cấp quyền quá hạn. Nếu cần bù đắp, phải xử lý bằng quyết định ngoại lệ hoặc mở lại được duyệt.
4. Gia hạn đăng ký của kỳ hiện tại **không cấp thêm lần thi cho kỳ trước**. Nếu Dũng đủ điều kiện học lại, xử lý lần đăng ký học lại trong kỳ hiện tại và các đợt thi tương ứng theo quy chế.
5. Chỉ còn **47 giờ**, thấp hơn khoảng tối thiểu 72 giờ của tình huống. Cần xử lý trường hợp thông báo chậm bằng cơ chế được duyệt; không thay thời điểm thông báo thực tế thành thời điểm dự kiến.
6. Mới cập nhật phần hiển thị, chưa thay công việc đóng phụ thuộc lịch cũ. Cần giữ dấu vết sự cố, xác định thời gian bị đóng sai, tập yêu cầu bị ảnh hưởng và phương án khôi phục theo thẩm quyền. Không tự ghi lại lịch sử như thể mọi yêu cầu đã được nhận bình thường.

7. Cần cả hai để giải thích quyết định theo đúng thời điểm và phạm vi: hạn cũ vẫn có ý nghĩa đối với người ngoài phạm vi hoặc sự kiện xảy ra trước hiệu lực. Chỉ lưu hạn mới sẽ làm mất căn cứ phân biệt gia hạn liên tục với mở lại sau khi đóng, khó đối soát công việc đã chạy và giải quyết khiếu nại.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ có cơ sở, kỳ, đợt, khóa/chương trình, mốc và hành vi được gia hạn; kiểm thử được cả người thuộc và ngoài phạm vi.
- [ ] Truy xuất được lịch gốc, quyết định sửa đổi, thẩm quyền phê duyệt, thời điểm hiệu lực và quy chế phiên bản áp dụng.
- [ ] Hạn cũ/mới có ngày giờ, múi giờ và quy tắc biên; ca đúng 17:00:00 cho kết quả nhất quán với công bố.
- [ ] Ma trận chỉ rõ từng mốc dịch chuyển/giữ nguyên và đơn vị chịu trách nhiệm; không lùi ngầm hạn rút, ngày học hoặc đợt thi.
- [ ] Công việc đóng/hủy theo lịch cũ đã được thay thế hoặc kiểm soát; có ca gửi ngày 19/08 chứng minh không bị đóng sai.
- [ ] Tiên quyết được xét theo chương trình của khóa và kết quả có hiệu lực; phúc khảo/công nhận đang chờ không bị coi là đã đạt.
- [ ] Kiểm thử học lại tạo lần đăng ký liên hệ lịch sử, kiểm tra trùng lịch và không sinh lần thi giả cho công nhận tín chỉ.
- [ ] Ca tranh suất cuối chỉ có một xác nhận; tổng xác nhận cộng giữ chỗ không vượt 40 và thứ tự phân xử truy xuất được.
- [ ] Lời mời 16:50 hết hạn 17:00; lời mời đã hết hạn không tự hồi sinh và sau đóng không tự thăng hạng mới.
- [ ] Danh sách lớp, quyền học liệu và khoản phải thu đối soát khớp; gửi lại cùng nghiệp vụ không tạo bản ghi trùng.
- [ ] Kiểm tra giờ thông báo học phí thực tế đạt khoảng đệm 72 giờ hoặc có phương án ngoại lệ được duyệt và theo dõi thực hiện.
- [ ] Nếu có sự cố/mở lại, giữ bản cũ, xác định tập ảnh hưởng, phát hành bản sửa đổi và có người phụ trách/hạn xử lý cho từng hồ sơ tồn.

## Kết luận

Một quyết định gia hạn tốt phải trả lời đồng thời bốn câu hỏi: **đổi mốc nào, áp dụng cho ai, phụ thuộc nào phải điều chỉnh, và căn cứ nào chứng minh kết quả đúng**. Phần thời gian được kéo dài vẫn chịu ràng buộc bởi chương trình áp dụng cho khóa, quy chế của cơ sở, chỉ tiêu, lịch học và trạng thái hồ sơ thực tế.

Giữ lịch sử, quản lý phiên bản và kiểm chứng các điểm giao giữa quy trình quan trọng hơn việc chỉ thay một ngày kết thúc. Khi những điểm giao này được xác định rõ, cơ sở có thể gia hạn để hỗ trợ người học mà không gây đăng ký vượt chỗ, thu phí sai hoặc làm mất khả năng giải thích quyết định học vụ.

## Tài liệu tham khảo

1. [Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/default.aspx?docid=203159&pageid=27160).
   Tra cứu Điều 6 về kế hoạch giảng dạy/học tập, Điều 7 về đăng ký học tập và Điều 21 về quy chế của cơ sở; đối chiếu bản đính chính, sửa đổi và phạm vi khóa áp dụng khi dùng thực tế.
2. [Phòng Đào tạo Trường Đại học Giao thông vận tải Thành phố Hồ Chí Minh — Thông báo gia hạn thời gian đăng ký học phần học kỳ 1 năm học 2026–2027](https://daotao.ut.edu.vn/thong-bao-gia-han-thoi-gian-dang-ky-hoc-phan-hoc-ky-1-nam-hoc-2026-2027/).
   Tra cứu ví dụ công bố gia hạn tại một cơ sở cụ thể và mối liên hệ giữa đăng ký, tổng hợp nhu cầu, xây dựng thời khóa biểu và bố trí lớp; không dùng mốc của thông báo làm chính sách cho `CSDT-MA`.
3. [UEH — Kho tri thức: Đăng ký học phần](https://hotro.ueh.edu.vn/bai-viet/dang-ky-hoc-phan-30).
   Tra cứu hướng dẫn đăng ký, học lại/cải thiện, học phí và cách đề nghị đăng ký bổ sung sau thời gian đăng ký; dùng để phân tích các đầu mối liên quan, không suy thành quyền đăng ký muộn tự động.

Các nguồn trên giúp tra cứu khung và ví dụ nghiệp vụ; mức 40 chỗ, 30 phút, 72 giờ cùng các mã/ngày trong bài vẫn là giả định của tình huống. Khi áp dụng, phải lấy quy chế, chương trình theo khóa và quyết định lịch của chính cơ sở đang phân tích, kiểm tra phiên bản và hiệu lực tại thời điểm xử lý.
