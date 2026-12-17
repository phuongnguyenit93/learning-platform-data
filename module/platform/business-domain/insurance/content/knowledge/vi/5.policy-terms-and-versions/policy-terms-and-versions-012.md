# Tình huống nâng quyền lợi sau ngày xảy ra sự kiện bảo hiểm

> Nâng quyền lợi thành công không có nghĩa mọi hồ sơ đang mở được tính lại theo mức mới. Muốn quyết định đúng, phải xác định sự kiện đang xét, bộ cam kết có hiệu lực đối với sự kiện đó, phạm vi của sửa đổi và số hạn mức thực sự còn khả dụng; ngày nộp hồ sơ hay ngày bổ sung hóa đơn không tự thay thế được các căn cứ này.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Dựng dòng thời gian phân biệt ngày sự kiện, yêu cầu nâng quyền lợi, chấp thuận, phát hành sửa đổi, hiệu lực và tiếp nhận hồ sơ.
- Chọn bộ điều khoản áp dụng cho sự kiện đã xảy ra, không dùng số tiền hoặc tỷ lệ hiện tại trên màn hình thay cho lịch sử hợp đồng.
- Phân biệt một yêu cầu thay đổi chưa được chấp thuận với sửa đổi đã có hiệu lực; không tự suy ra hoặc tự phủ nhận hồi tố.
- Tính khoản bổ sung theo tổng quyền lợi của cùng sự kiện, giữ nguyên đơn vị khấu trừ và trừ đúng khoản đã thanh toán.
- Kiểm chứng yêu cầu trùng, phần chi phí thuộc quyền lợi mới và nhiều hồ sơ cùng sử dụng một hạn mức.
- Chuyển kết quả phân tích thành bảng quyết định, dữ liệu truy vết và tình huống nghiệm thu có số tiền, người nhận và căn cứ rõ ràng.

Bài này là một tình huống phân tích nghiệp vụ bảo hiểm, không phải lời khuyên mua bảo hiểm hay kết luận giải quyết một hợp đồng thật. Toàn bộ tên người, mã hợp đồng, điều khoản, ngày tháng và con số trong đề bài dưới đây là **giả định học tập**. Không gán chúng cho doanh nghiệp được dẫn trong tài liệu tham khảo.

## 1. Tình huống mở đầu: màn hình hiện 60 nhưng hồ sơ thuộc mức 40

Khách hàng gặp một sự kiện bảo hiểm khi hợp đồng đang ở cấu hình V1. Sau đó khách hàng yêu cầu nâng quyền lợi. Sửa đổi V2 được chấp thuận và có hiệu lực trước khi hồ sơ chi trả đầu tiên được nộp. Khi nhân viên mở hợp đồng, màn hình mặc định hiển thị cấu hình hiện tại V2.

Một yêu cầu dễ xuất hiện là: “Hồ sơ nộp lúc quyền lợi đã tăng, vậy cứ lấy mức đang hiển thị.” Nếu đưa yêu cầu này thẳng vào hệ thống, có thể xảy ra đồng thời nhiều lỗi:

1. Dùng trần mới cho sự kiện thuộc trần cũ.
2. Dùng mức khấu trừ mới với một quyền lợi lịch sử.
3. Áp tỷ lệ chi trả mới cho toàn bộ chi phí cũ.
4. Cho rằng hóa đơn bổ sung là một sự kiện mới để chọn V2.
5. Cấp thêm hạn mức năm dù sửa đổi không hề tạo kỳ hoặc quỹ mới.
6. Trả tiền cho người nộp yêu cầu nâng quyền lợi thay vì người nhận đúng quyền lợi.

Điểm cần phân tích không chỉ là “40 hay 60”. Mỗi số tiền phải đi với **quyền lợi, người được bảo hiểm, đơn vị giới hạn, khoảng hiệu lực và nguồn điều khoản**. Chọn đúng một trần nhưng trộn khấu trừ hoặc tỷ lệ của phiên bản khác vẫn là tính sai.

Về mặt đọc nguồn, NAIC giải thích sửa đổi hợp đồng có thể thêm, bỏ hoặc thay đổi phạm vi, kể cả tăng giới hạn. Tài liệu cũng khuyến nghị đối chiếu bản sửa đổi với hợp đồng ban đầu. Đây là kiến thức cấu trúc hợp đồng trong bối cảnh Hoa Kỳ, không tự xác định hiệu lực của sửa đổi trong tình huống tại Việt Nam. [NAIC — What is an Insurance Endorsement or Rider?](https://content.naic.org/article/consumer-insight-what-insurance-endorsement-or-rider).

### 1.1. Ba kết quả cần tách trước khi tính

| Kết quả | Câu hỏi phải trả lời | Không được suy ra |
|---|---|---|
| Thay đổi hợp đồng | Yêu cầu nào đã được chấp thuận, thay đổi phần nào, có hiệu lực từ đâu? | Đã gửi yêu cầu hoặc đã thu phí là toàn bộ thay đổi đã có hiệu lực |
| Xác định quyền lợi của sự kiện | Sự kiện nào, thuộc người nào, dùng bộ cam kết nào? | Hợp đồng hiện ở V2 thì mọi sự kiện đều dùng V2 |
| Thực hiện chi trả | Quyết định nào, khoản còn phải trả bao nhiêu, trả cho ai? | Đã có quyết định quyền lợi là tiền đã chuyển thành công |

Một quy trình tốt có thể hoàn thành thay đổi hợp đồng nhưng vẫn giải quyết sự kiện cũ theo bộ cam kết cũ. Hai kết quả đó không mâu thuẫn nếu đúng với điều kiện áp dụng đã được xác minh.

## 2. Đề bài tự chứa: hợp đồng H-27 và sửa đổi E-01

### 2.1. Các chủ thể và tài liệu

Hợp đồng giả định `H-27` có năm bảo hiểm từ **00:00 ngày 01/01/2027 đến trước 00:00 ngày 01/01/2028**, theo giờ Việt Nam. Bài dùng đơn vị tiền là **triệu đồng**; khi chuyển sang đơn vị đồng, nhân với 1.000.000.

| Chủ thể | Vai trò trong đề bài | Ý nghĩa khi xử lý |
|---|---|---|
| Minh | Bên mua bảo hiểm, người gửi yêu cầu nâng quyền lợi và đóng phí | Không tự động là người nhận mọi khoản chi trả |
| Lan | Người được bảo hiểm của các quyền lợi điều trị đang xét | Phải khớp người, quyền lợi và sự kiện trong hồ sơ |
| Thu | Người thụ hưởng được chỉ định cho quyền lợi tử vong riêng | Không mặc nhiên nhận khoản hoàn trả điều trị MED hoặc SURG |
| Lan | Người nhận khoản hoàn trả MED/SURG đã được xác minh theo tài liệu đề bài | Không có ủy quyền nhận thay hoặc bảo lãnh viện phí trong ca chính |
| Doanh nghiệp bảo hiểm giả định | Bên chấp thuận thay đổi và quyết định quyền lợi theo thẩm quyền | Các quyết định và thanh toán phải có dấu vết riêng |

Các tài liệu giả định đã được kiểm chứng đầy đủ:

| Mã nguồn | Nội dung và phạm vi |
|---|---|
| D01 | Quy tắc `QT-27`, định nghĩa sự kiện và cách cộng chi phí theo sự kiện |
| D02 | Giấy chứng nhận và bảng quyền lợi V1 đã phát hành cho Lan |
| D03 | Yêu cầu nâng quyền lợi `YC-01` do Minh gửi ngày 20/06/2027 |
| D04 | Xác nhận sửa đổi `E-01`, chấp thuận ngày 25/06, phát hành ngày 26/06, hiệu lực từ 00:00 ngày 01/07/2027 |
| D05 | Quy trình phân bổ hạn mức đã được chốt cho sản phẩm giả định, áp dụng nhất quán khi hồ sơ được phê duyệt |
| D06 | Hồ sơ sự kiện, chứng từ đã xác minh và sổ quyết định/thanh toán liên quan |

D03 là **đề nghị**, còn D04 là **kết quả chấp thuận có phạm vi hiệu lực**. Phải giữ được quan hệ giữa chúng; không thay D04 bằng trạng thái “đã gửi yêu cầu” của D03.

### 2.2. Quy tắc chọn phiên bản và nhóm sự kiện

Đề bài quy định rõ những điều kiện sau, chỉ để thực hành:

1. Phiên bản quyền lợi được chọn theo ngày xảy ra tai nạn đã được xác minh.
2. Mọi chi phí điều trị trực tiếp thuộc cùng tai nạn được nhóm về cùng một sự kiện để xét MED; hóa đơn đến muộn không tạo sự kiện mới.
3. E-01 chỉ áp dụng cho tai nạn xảy ra từ thời điểm hiệu lực của sửa đổi. **Không hồi tố cho tai nạn trước ngày 01/07/2027.**
4. Các phần không được E-01 sửa đổi tiếp tục theo bộ tài liệu áp dụng đã xác minh; sửa đổi không thay thế toàn bộ hợp đồng.
5. Không có thay đổi kỳ bảo hiểm và không có việc xóa lịch sử sử dụng hạn mức.
6. Nếu hồ sơ chưa chứng minh được ngày tai nạn hoặc quan hệ của một chi phí với tai nạn, chưa tự động kết luận phần đó thuộc V1, V2 hoặc bị từ chối. Phải xác minh dữ kiện còn thiếu.

Trong hợp đồng thật, phải đọc định nghĩa sự kiện, điều kiện thông báo, yêu cầu bồi thường và chuyển tiếp của chính sản phẩm. Không biến giả định dựa trên ngày tai nạn này thành quy tắc cho mọi loại bảo hiểm.

### 2.3. Bảng quyền lợi trước và sau nâng cấp

| Thuộc tính MED/SURG | V1: tai nạn trước 01/07 | V2: tai nạn từ 01/07 |
|---|---:|---:|
| Chi phí thuộc phạm vi | Chi phí đã xác minh theo D01 và quyền lợi tham gia | Chi phí đã xác minh theo D01 và sửa đổi liên quan |
| Khấu trừ | 2 triệu cho cùng một sự kiện | 1 triệu cho cùng một sự kiện |
| Phần doanh nghiệp chi trả sau khấu trừ | 80% | 90% |
| Trần MED theo sự kiện | 40 triệu | 60 triệu |
| Hạn mức năm MED và SURG dùng chung của Lan | 100 triệu | **Vẫn 100 triệu**, không cấp quỹ mới |
| Phần phục hồi chức năng REC | Chưa tham gia quyền lợi REC trong V1 | Được thêm theo E-01 cho tai nạn thuộc V2, có điều kiện riêng |

MED và SURG là hai quyền lợi khác nhau nhưng cùng dùng một quỹ năm 100. Các số tiền đã chi hoặc đang được phân bổ của SURG phải được xét khi phân bổ MED, và ngược lại. Việc thêm REC không có nghĩa REC được tự động hưởng cho tai nạn cũ; đề bài đã xác định rõ phạm vi E-01.

Phần tính REC không cần công thức riêng trong ca chính vì tai nạn đang xét không thuộc phần quyền lợi này. Nếu muốn tính cho tai nạn mới, cần đủ điều kiện, trần và quy tắc dùng hạn mức của REC; không suy từ MED.

### 2.4. Trình tự tính và sử dụng hạn mức

Với MED, đề bài chốt thứ tự: cộng chi phí hợp lệ của cùng sự kiện → khấu trừ một lần → áp tỷ lệ doanh nghiệp trả → áp trần sự kiện → giới hạn theo quỹ năm còn dành được cho hồ sơ.

Đề bài không có khấu trừ tích lũy năm, không có đồng chi trả theo một thứ tự khác và không có phục hồi hạn mức. Không gộp quy tắc từ sản phẩm khác vào bài toán này.

Một khoản phê duyệt giữ chỗ trong quỹ năm được gọi là **phân bổ**. Khi thanh toán thành công, chuyển đúng khoản đó từ phân bổ sang đã chi; không cộng cả hai. Một khoản đang chờ xác minh chưa được phân bổ không làm giảm số dư chỉ vì người nộp tự khai số tiền.

D05 giả định rằng các hồ sơ đủ điều kiện được phân bổ theo thứ tự quyết định được phê duyệt. Hai thao tác kiểm tra số dư và ghi nhận phân bổ phải nhất quán, tránh hai hồ sơ cùng sử dụng một phần tiền. Đây là quy tắc phân bổ của bài, không phải một thứ tự ưu tiên phổ quát trong mọi hợp đồng.

## 3. Dựng dòng thời gian trước khi nhìn số tiền

### 3.1. Dữ kiện sự kiện A

| Ngày, giờ Việt Nam | Sự việc | Giá trị phân tích |
|---|---|---|
| 01/01/2027, 00:00 | Bắt đầu năm bảo hiểm và V1 | Tạo kỳ và bộ cam kết ban đầu |
| 12/06/2027 | Lan gặp tai nạn A | Mốc chọn bộ quyền lợi cho A theo D01 |
| 20/06/2027 | Minh nộp YC-01 | Bắt đầu luồng thay đổi, chưa phải hiệu lực V2 |
| 25/06/2027 | YC-01 được chấp thuận có điều kiện hiệu lực đã nêu | Có quyết định, chưa đổi mốc áp dụng thành 25/06 |
| 26/06/2027 | E-01 được phát hành | Có tài liệu sửa đổi, không tự lấy ngày phát hành làm ngày hiệu lực |
| 01/07/2027, 00:00 | E-01 bắt đầu áp dụng theo phạm vi | Tai nạn mới đáp ứng quy tắc mới từ mốc này |
| 20/07/2027 | Tiếp nhận hồ sơ `HS-A` cho tai nạn 12/06 | Ngày vận hành, không đổi ngày tai nạn |
| 01/08/2027 | Tiếp nhận chứng từ bổ sung cho A | Xác minh dữ kiện thêm, không tự tạo sự kiện mới |

Tại ngày nhận HS-A, màn hình hiện V2 là đúng cho **cấu hình hiện tại**. Sai lầm là dùng cấu hình hiện tại để thay thế kết quả tra cứu cho A. Màn hình giải quyết quyền lợi cần hiển thị đồng thời phiên bản hiện tại và bộ căn cứ đã chọn cho sự kiện, với nhãn rõ ràng.

Thông báo điều chỉnh của AIA Việt Nam là ví dụ nguồn thực tế có nêu ngày bắt đầu áp dụng và danh sách sản phẩm liên quan. Bài học rút ra về phân tích là phải đọc cả phạm vi lẫn mốc, không lấy việc một tài liệu đã xuất hiện trên website để kết luận mọi hợp đồng được thay đổi giống nhau. [AIA Việt Nam — Thông báo điều chỉnh Quy tắc và Điều khoản](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/thong-bao-dieu-chinh-quy-tac-dieu-khoan-spbh.html).

### 3.2. Bản ghi chọn bộ cam kết

Đầu ra tối thiểu cho HS-A không chỉ là `version = V1`:

```text
Hợp đồng: H-27
Người được bảo hiểm: Lan
Quyền lợi: MED
Sự kiện: A, tai nạn ngày 12/06/2027
Kỳ hạn mức: [01/01/2027 00:00, 01/01/2028 00:00), giờ Việt Nam
Bộ căn cứ: D01 + D02 V1
Sửa đổi đã xem xét: E-01 / D04
Kết quả xét E-01: không áp cho A; hiệu lực từ 01/07, không hồi tố
Khấu trừ: 2 triệu/sự kiện
Tỷ lệ doanh nghiệp trả: 80% sau khấu trừ
Trần MED sự kiện: 40 triệu
Quỹ năm dùng chung: Lan / H-27 / MED-SURG / kỳ 2027, 100 triệu
Người nhận đã xác minh trong ca: Lan
```

Lưu bằng chứng ngày tai nạn và vị trí nội dung không hồi tố trong E-01. Mã `V1` không đủ nếu có nhiều biến thể cùng tên hoặc V1 của nhiều quyền lợi khác nhau.

### 3.3. Không tự chọn hồi tố theo hướng có lợi hoặc bất lợi

Nếu không có câu không hồi tố trong D04, dữ kiện bài toán sẽ thiếu một điều kiện quyết định. Không được tự áp V2 vì khách hàng mong đợi, cũng không tự khẳng định V1 chỉ vì ngày phát hành sửa đổi muộn.

Cần xác minh phạm vi áp dụng, điều kiện chuyển tiếp, nội dung chấp thuận và thẩm quyền. Nếu có một xác nhận sửa sai hành chính chứng minh quyền lợi đã được chấp thuận hiệu lực trước sự kiện, đó là nhánh khác với việc nâng quyền lợi mới cho tương lai. Không xóa dấu vết quyết định cũ khi có căn cứ tái xét; lưu cả căn cứ trước và sau, lý do cùng khoản điều chỉnh.

## 4. Giải ca chính: từ chi phí đến khoản chi thêm

### 4.1. Số liệu lần đầu

Chi phí MED cho A đã được xác minh thuộc phạm vi là **40**. Trước A, các hồ sơ khác trong quỹ năm chung của Lan đã chi **55**. Không còn phân bổ chưa thanh toán nào khác tại thời điểm quyết định lần đầu. Các điều kiện khác của MED và người nhận đã được xác minh, không có phần chi phí loại trừ trong 40.

V1 được áp dụng đầy đủ:

```text
Chi phí hợp lệ A: 40
Sau khấu trừ: max(40 - 2, 0) = 38
Phần doanh nghiệp trước trần: 38 × 80% = 30,4
Sau trần MED sự kiện: min(30,4; 40) = 30,4
Quỹ năm còn trước A: 100 - 55 = 45
Quyền lợi A lần đầu: min(30,4; 45) = 30,4
```

Giả sử 30,4 đã được thanh toán thành công cho Lan. Sổ quỹ năm lúc này:

| Thành phần | Số tiền |
|---|---:|
| Đã chi các hồ sơ khác | 55 |
| Đã chi A | 30,4 |
| Phân bổ chưa chi khác | 0 |
| Còn khả dụng | 14,6 |
| Tổng kiểm tra | 100 |

Không có việc tăng quỹ năm lên 150 trong đề bài. Nếu một màn hình ghi 150 thì phải xác minh nguồn, không sửa ngầm con số của bài để làm cho phép tính tiếp tục chạy.

### 4.2. Chứng từ bổ sung hợp lệ cho cùng tai nạn

Đợt ngày 01/08 bổ sung chi phí MED hợp lệ **15**, đã kiểm tra là khoản mới, thuộc A và chưa tính trước đây. Tổng chi phí hợp lệ A tăng từ 40 lên **55**.

Trong **nhánh chính**, không có hồ sơ khác chiếm 14,6 còn lại giữa hai lần xét:

```text
Tổng chi phí hợp lệ A: 40 + 15 = 55
Sau khấu trừ một lần: max(55 - 2, 0) = 53
Phần doanh nghiệp trước trần: 53 × 80% = 42,4
Sau trần MED sự kiện V1: min(42,4; 40) = 40
Quỹ năm dành được cho toàn bộ A: 100 - 55 của các hồ sơ khác = 45
Tổng quyền lợi A sau bổ sung: min(40; 45) = 40
Đã thanh toán cho A: 30,4
Khoản còn được chi thêm: max(40 - 30,4, 0) = 9,6
```

Sau khi chi thêm 9,6, tổng sử dụng quỹ là `55 + 30,4 + 9,6 = 95`, còn **5**.

Không tính riêng `15 - 2` rồi nhân 80%, vì khấu trừ trong bài có đơn vị **sự kiện**, không phải lượt tiếp nhận. Cũng không lấy 14,6 là trần tổng của A rồi trừ 30,4: 14,6 đã phản ánh khoản A đã chi, nên phép làm đó trừ chính A hai lần.

### 4.3. Cách viết tổng quát khi có khoản đã phân bổ

Để tính lại, tách rõ phần của A với phần của mọi hồ sơ khác:

```text
Nhu cầu quyền lợi lũy kế A
  = min(max(tổng chi phí hợp lệ A - 2, 0) × 80%, 40)

Dung lượng dành được cho toàn bộ A
  = max(100 - đã chi hồ sơ khác - phân bổ chưa chi hồ sơ khác, 0)

Tổng quyền lợi được phân bổ cho A
  = min(nhu cầu quyền lợi lũy kế A, dung lượng dành được cho toàn bộ A)

Phần tăng phân bổ cần xét
  = max(tổng quyền lợi được phân bổ cho A
        - đã chi A - phân bổ A đang còn hiệu lực, 0)
```

Trong ca chính, A không còn khoản phân bổ chưa chi tại thời điểm bổ sung, nên phần tăng phân bổ là 9,6. Nếu 9,6 đã được phân bổ nhưng chưa chuyển tiền, xử lý lại cùng bổ sung không được phân bổ thêm 9,6 một lần nữa.

Nếu phép tính mới cho tổng quyền lợi thấp hơn số đã chi, không dùng phép chặn phần tăng ở 0 để che sai lệch. Tách nhánh điều chỉnh, thu hồi hoặc tranh chấp theo căn cứ và thẩm quyền của sản phẩm; công thức ở đây chỉ tính **phần tăng**, không tự xử lý thu hồi.

### 4.4. Vì sao dùng V2 tạo một kết quả sai có vẻ hợp lý?

Nếu nhân viên lấy toàn bộ V2 cho tổng chi phí A là 55:

```text
Phép tính trộn sai sự kiện với V2:
  max(55 - 1, 0) × 90% = 48,6
  min(48,6; 60; 45) = 45
  Chi thêm bị đề nghị: 45 - 30,4 = 14,6

Kết quả đúng theo V1:
  Tổng A = 40
  Chi thêm = 9,6

Chênh lệch đề nghị sai: 14,6 - 9,6 = 5
```

Phép tính sai vẫn không vượt quỹ năm 100. Vì vậy, kiểm tra “không vượt hạn mức chung” chưa đủ bảo đảm tính đúng quyền lợi. Nó đã dùng sai khấu trừ, tỷ lệ và trần, làm A được đề nghị thêm 5 không đúng căn cứ giả định.

Chỉ thay trần 60 trở lại 40 cũng chưa phải cách sửa tổng quát; cần khóa cả bộ tham số cùng phạm vi, không trộn từng trường theo điều gì có lợi cho phép tính.

## 5. Các nhánh phải kiểm thử riêng

Các nhánh trong mục này dùng cùng dữ kiện nền nhưng là **ảnh chụp độc lập**. Không cộng kết quả của chúng vào sổ nhánh chính.

### 5.1. Hồ sơ B cạnh tranh quỹ năm

B là một sự kiện khác của Lan, đã xác minh độc lập. Nhu cầu quyền lợi B sau toàn bộ điều kiện và trần riêng là **12**. B cùng dùng quỹ năm MED-SURG 100. Xét từ thời điểm sau A đã chi 30,4 nhưng trước bổ sung A; còn 14,6.

| Nhánh theo D05 | Tăng cho A | Phân bổ cho B | Tổng quỹ sau quyết định | Còn |
|---|---:|---:|---:|---:|
| Bổ sung A được quyết định trước | 9,6 | 5 | 55 + 30,4 + 9,6 + 5 = 100 | 0 |
| B được phân bổ đủ 12 trước | 2,6 | 12 | 55 + 30,4 + 2,6 + 12 = 100 | 0 |

Trong nhánh B trước, dung lượng dành cho toàn bộ A là `100 - 55 - 12 = 33`. Tổng nhu cầu A sau trần riêng là 40, nhưng chỉ phân bổ tổng A được 33; A đã nhận 30,4 nên tăng thêm **2,6**.

Khoản chưa phân bổ của A là `40 - 33 = 7`. Không tự tạo quyền bảo đảm sẽ trả 7 về sau; trạng thái và khả năng xét tiếp phụ thuộc điều khoản, quy tắc phân bổ và diễn biến hồ sơ.

Nếu B cuối cùng bị bác có căn cứ và khoản 12 được giải phóng theo quy trình, phải xét lại phần còn thiếu của A. Trong ảnh chụp B-trước này, không có sử dụng nào khác và A đã được chi thêm 2,6: A có thể được xét tăng thêm `40 - 33 = 7`, không phải trả lại toàn bộ 9,6. Tổng A cuối cùng 40, các hồ sơ khác 55, còn 5.

Hai nhân viên không được cùng phân bổ trên cùng ảnh chụp 14,6 rồi ghi 9,6 và 12, làm tổng vượt 100. Dấu vết phải chỉ ra quyết định nào đã giành phần hạn mức nào và khi nào.

### 5.2. Cùng tập chứng từ được gửi qua kênh khác

Minh tải lại tập bổ sung ngày 01/08 qua cổng khách hàng sau khi đã gửi qua đại lý. Phải phân biệt:

- **Lần tiếp nhận mới:** có thể tạo bản ghi kênh và thời điểm mới.
- **Chứng từ mới về nghiệp vụ:** chỉ có khi nội dung chưa được tính, liên quan đúng sự kiện và được xác minh.
- **Quyền lợi tăng thêm:** chỉ phát sinh sau khi dữ kiện mới làm thay đổi kết quả có căn cứ.

Nếu đây là cùng khoản 15 đã được xét, chi phí lũy kế A vẫn 55. Giữ liên kết về hồ sơ gốc và quyết định đã có; không cộng thành 70, không tạo trần sự kiện mới, không cấp thêm tiền chỉ do khác mã tiếp nhận.

Tên tập tin, mã băm hoặc số điện thoại gửi là tín hiệu, không phải căn cứ duy nhất. Một hóa đơn có thể được chụp lại thành tập tin khác; ngược lại hai tệp cùng tên có thể chứa hai khoản khác nhau. Cần đối chiếu người, sự kiện, cơ sở phát hành, số chứng từ, nội dung và lịch sử đã sử dụng.

### 5.3. Điều trị sau nâng cấp nhưng vẫn do tai nạn A

Khách hàng yêu cầu thêm **8** cho phục hồi chức năng REC thực hiện tháng 7. D01/D04 trong đề bài xác định phạm vi của E-01 theo tai nạn và không hồi tố. Hồ sơ xác minh khoản này liên quan tai nạn 12/06, nên việc điều trị hoặc nộp chứng từ sau 01/07 không tự đưa A vào REC mới.

Kết quả cần ghi rõ: khoản REC này không thuộc phần quyền lợi được thêm cho A theo căn cứ giả định. Không nói chung rằng “mọi điều trị tháng 7 đều bị loại” hoặc “Lan không có bảo hiểm”. MED của A vẫn được giải quyết riêng theo V1; quyền lợi cho tai nạn mới phải xét riêng theo V2.

Nếu chưa xác minh khoản 8 thuộc A hay tai nạn khác, trạng thái đúng là cần xác minh quan hệ sự kiện. Không vừa giả định nó là A để từ chối REC, vừa coi là sự kiện mới để tính MED theo V2.

### 5.4. Tai nạn mới C sau hiệu lực V2

Đây là **ca độc lập**, không cộng với các sổ đã dùng hết ở các nhánh trên. Lan có tai nạn C ngày 10/07; MED hợp lệ là 20. Các hồ sơ khác trong quỹ năm đã dùng 55, không có giữ chỗ; C chưa được chi.

```text
V2 áp cho C:
  Sau khấu trừ = 20 - 1 = 19
  Phần doanh nghiệp trả = 19 × 90% = 17,1
  Sau trần sự kiện = min(17,1; 60) = 17,1
  Hạn mức năm còn = 100 - 55 = 45
  Quyền lợi C = min(17,1; 45) = 17,1
```

Hai hồ sơ A và C có thể cùng được xử lý vào một ngày nhưng dùng hai bộ tham số khác nhau. Đó là kết quả có thể đúng, không phải bất nhất cần ép về một phiên bản duy nhất.

### 5.5. Ngày sự kiện được sửa sau quyết định

Nếu có bằng chứng được xác minh cho thấy ngày 12/06 là nhập sai và tai nạn thật xảy ra ngày 12/07, không tự sửa hồ sơ rồi coi chưa từng có quyết định V1. Cần quy trình tái xét:

1. Giữ dữ kiện và quyết định cũ, gồm căn cứ từng dùng.
2. Lưu chứng cứ mới, người xác minh và quyết định sửa ngày có thẩm quyền.
3. Tra lại bộ cam kết, điều kiện và hạn mức theo dữ kiện được chấp nhận.
4. Đối chiếu khoản đã chi, khoản còn phân bổ và mọi hồ sơ liên quan.
5. Phê duyệt chênh lệch; tạo điều chỉnh có liên kết, không chi toàn bộ tổng mới lần nữa.

Nhánh này là sửa một dữ kiện nền có chứng cứ, không phải tự chọn ngày sau để hưởng mức cao hơn. Kết quả không được suy ra chỉ từ yêu cầu của người nộp.

## 6. Ví dụ hoàn chỉnh: bộ quyết định và tiêu chí nghiệm thu

### 6.1. Bảng quyết định theo vấn đề

| Vấn đề | Dữ kiện phải kiểm tra | Kết quả theo ca chính | Bằng chứng cần giữ |
|---|---|---|---|
| E-01 đã có hiệu lực chưa? | Chấp thuận, phát hành, hiệu lực, điều kiện | Có hiệu lực cho phạm vi từ 01/07 | D04 và quan hệ YC-01 |
| A dùng V1 hay V2? | Tai nạn 12/06, phạm vi không hồi tố | V1 | D01/D02/D04 và chứng cứ ngày |
| 15 là gì? | Khoản mới, liên quan A, chưa tính | Bổ sung cùng sự kiện | D06 và liên kết chứng từ |
| Khấu trừ thêm không? | Đơn vị khấu trừ theo sự kiện | Không khấu trừ lần hai | D01 và dòng tính lũy kế |
| Tổng A sau bổ sung? | Chi phí 55, bộ V1, hồ sơ khác 55 | 40 | Bảng tính có trần và quỹ |
| Chi thêm bao nhiêu? | Đã chi A 30,4, không có giữ chỗ khác | 9,6 | Quyết định/thanh toán gốc |
| Ai nhận? | Quyền lợi MED, Lan đã được xác minh | Lan | Căn cứ người nhận, dữ liệu thanh toán |
| Quỹ năm có được đặt lại? | D04 không đổi kỳ/quỹ 100 | Không | Sổ năm và phạm vi sửa đổi |

Không gộp trạng thái thành một cột “hợp lệ”. Tối thiểu phân biệt kết quả chọn nguồn, xác minh chứng từ, điều kiện phạm vi, tính quyền lợi, phân bổ quỹ và thanh toán.

### 6.2. Luồng xử lý không phụ thuộc màn hình mặc định

```mermaid
flowchart TD
    A["Tiếp nhận hồ sơ và liên kết sự kiện"] --> B["Xác minh người và ngày tai nạn"]
    B --> C["Tìm bộ cam kết theo phạm vi hiệu lực"]
    C --> D["Đọc sửa đổi và điều kiện hồi tố"]
    D --> E{"Đủ căn cứ chọn tham số?"}
    E -->|"Chưa"| F["Xác minh phần thiếu, không tự trộn phiên bản"]
    F --> C
    E -->|"Đủ"| G["Phân loại chứng từ mới hay đã tính"]
    G --> H["Tính tổng quyền lợi cùng sự kiện"]
    H --> I["Đối chiếu đã chi và phân bổ liên quan"]
    I --> J["Kiểm tra, ghi nhận phần tăng trong quỹ chung"]
    J --> K["Phê duyệt và xác minh người nhận"]
    K --> L["Thanh toán, đối soát và lưu căn cứ"]
```

### 6.3. Dữ liệu truy vết và các bất biến

Một quyết định phải dựng lại được từ mã hợp đồng, người, sự kiện, quyền lợi, kỳ hạn mức và bộ nguồn. Cần phân biệt phiên bản điều khoản, phiên bản dữ kiện hồ sơ và phiên bản quyết định; không bắt cả ba dùng chung một trường `version`.

Các bất biến của ca giả định:

- Tai nạn A không đổi phiên bản chỉ do nhân viên mở màn hình sau 01/07.
- Khấu trừ của V1 là 2 triệu, chỉ được áp một lần cho cùng A trong phép tính lũy kế.
- Tổng MED A theo V1 không vượt 40 khi các giả định không đổi.
- Tổng đã chi cộng phân bổ chưa chi hợp lệ trong quỹ MED-SURG của Lan không vượt 100.
- Một khoản phân bổ chuyển thành đã chi không làm tổng sử dụng tăng thêm lần nữa.
- Bản tiếp nhận trùng không tạo chi phí mới hoặc lệnh chi mới.
- Chấp thuận nâng quyền lợi, chấp thuận bồi thường và thành công thanh toán là các sự kiện nghiệp vụ khác nhau.
- Thay đổi người nhận tiền cần căn cứ riêng; không suy từ người gửi yêu cầu nâng cấp.

Khi đối soát thấy tổng đã chi A vượt tổng quyền lợi được tái xét, không xóa giao dịch để làm bất biến “đúng” trên báo cáo. Ghi ngoại lệ và luồng điều chỉnh có thẩm quyền.

### 6.4. Tiêu chí nghiệm thu đầu-cuối cho H-27

Bộ tiêu chí dưới đây là sản phẩm có thể bàn giao để kiểm thử cùng bảng quyết định và bản ghi nguồn. Mỗi dòng là một ảnh chụp độc lập từ dữ kiện nêu trong dòng; không cộng sổ của ca chính, B-trước, C hoặc nhánh giải phóng vào nhau. Đơn vị tiền là triệu đồng, giữ nguyên giả định D01–D06.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then): đầu ra và bằng chứng đạt |
|---|---|---|---|
| AC-01 | A ngày 12/06; E-01 chấp thuận 25/06, phát hành 26/06, hiệu lực 01/07 và không hồi tố | Nhận HS-A ngày 20/07, màn hình hiện V2 | Bản ghi chọn nguồn giữ D01+D02 V1, ghi đã xét D04; dùng đồng bộ khấu trừ 2, tỷ lệ 80%, trần 40; không lấy ngày nhận hay ngày phát hành làm mốc thay thế. |
| AC-02 | Không đủ chứng cứ xác định tai nạn trước hay sau biên 00:00 ngày 01/07 | Chọn bộ tham số để xét MED | Ghi rõ dữ kiện cần xác minh và đơn vị chịu trách nhiệm; chưa chốt V1/V2 hoặc tự từ chối từ sự thiếu chứng cứ. Các phần xử lý độc lập vẫn theo quy trình. |
| AC-03 | A dùng V1; chi phí hợp lệ 40; hồ sơ khác đã chi 55; không giữ chỗ khác; Lan đủ điều kiện nhận | Duyệt lần đầu rồi thanh toán thành công | Tổng A 30,4; chuyển đúng 30,4 từ phân bổ sang đã chi, quỹ đã dùng 85,4 và còn 14,6; quyết định, người nhận và kết quả chuyển tiền liên kết được. |
| AC-04 | A đã chi 30,4; bổ sung mới hợp lệ 15 cho cùng tai nạn; hồ sơ khác vẫn 55; không giữ chỗ khác | Xét và thanh toán phần bổ sung | Tổng A được tính lại bằng V1 là 40; tăng 9,6; tổng sử dụng 95, còn 5; không áp khấu trừ lần hai, không trả lại toàn bộ 40. |
| AC-05 | B đã giữ 12 trước phần bổ sung A, hồ sơ khác đã chi 55 và A đã chi 30,4 | Duyệt phần tăng A theo D05 | Dung lượng toàn bộ A 33; tăng 2,6; quỹ gồm đã chi và phân bổ đạt 100, còn 0; phần A chưa phân bổ 7 được theo dõi riêng, không được hứa chắc sẽ trả. |
| AC-06 | Nhánh B-trước: A đã nhận tổng 33; B bị bác có căn cứ và giải phóng đủ 12; không có sử dụng khác | Xét lại nhu cầu còn thiếu của A | Có thể duyệt thêm tối đa 7, không phải 9,6; sau thanh toán A đạt 40, tổng quỹ dùng 95 và còn 5; lưu căn cứ bác B, giải phóng và quyết định tăng A. |
| AC-07 | Khoản 15 của A đã được xác minh, tính và xử lý; cùng chứng từ gửi lại qua kênh khác | Tiếp nhận bản gửi lại | Lưu lần tiếp nhận và liên kết về hồ sơ gốc; chi phí lũy kế vẫn 55, không thêm khấu trừ, trần, phân bổ hoặc khoản chi mới. Nếu thực sự có chứng từ khác thì chuyển xác minh thay vì mặc định trùng. |
| AC-08 | Chi phí REC 8 phát sinh tháng 7 nhưng đã xác minh thuộc tai nạn A ngày 12/06; V1 chưa tham gia REC | Xét REC theo E-01 | Ghi phần REC không thuộc quyền lợi được thêm cho A theo D01/D04; không đổi ngày sự kiện, không từ chối chung MED hoặc kết luận mọi điều trị tháng 7 đều ngoài phạm vi. |
| AC-09 | C là ca độc lập ngày 10/07, MED hợp lệ 20; hồ sơ khác dùng 55, không giữ chỗ; C chưa được chi | Chọn nguồn và xét MED | Dùng V2 nhất quán: khấu trừ 1, tỷ lệ 90%, trần 60; kết quả 17,1 trong dung lượng 45. Không kéo số dư từ các nhánh đã đầy vào ca này. |
| AC-10 | Một khoản bổ sung của A đã được duyệt đúng; người nhận MED đã xác minh là Lan; lệnh chuyển tiền mất phản hồi | Thử lại hoặc đối soát việc chi | Đối chiếu quyết định, khoản phân bổ, mã lệnh và trạng thái kênh thanh toán trước hành động tiếp theo; nếu đã chi thì không chi lần hai, không tăng nghĩa vụ kinh tế. Không đổi người nhận thành Minh hoặc Thu chỉ từ vai trò nộp yêu cầu/thụ hưởng quyền lợi khác. |

Các lựa chọn thiết kế được kiểm bằng những dòng này: **khóa cả bộ cam kết** thay vì chọn riêng con số; **nhận diện cùng sự kiện** trước khi cộng bổ sung; **tách tổng quyền lợi và phần tăng** để không trừ lặp; **đối chiếu quỹ dùng chung tại lúc quyết định** thay vì đóng băng số dư ở ngày tai nạn; và **tách quyết định khỏi thanh toán** để thử lại không tạo tiền mới. Bằng chứng nghiệm thu phải chứa các mã liên kết và ảnh chụp số liệu, không chỉ một thông báo “xử lý thành công”.

## 7. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chọn phiên bản theo ngày tiếp nhận | A được tính V2 dù tai nạn thuộc V1 | Tra theo mốc được điều khoản quy định và lưu bằng chứng |
| Chọn đúng trần 40 nhưng dùng khấu trừ 1/tỷ lệ 90% | Bộ tham số không thuộc một cam kết nào đã xác minh | Khóa bộ tham số theo người, quyền lợi, hiệu lực và nguồn |
| Lấy ngày gửi YC-01 làm hiệu lực | Mở quyền lợi trước chấp thuận hoặc trước thời điểm đã cam kết | Tách yêu cầu, chấp thuận, phát hành và hiệu lực |
| Tự cho rằng sửa đổi luôn hoặc không bao giờ hồi tố | Áp sai phạm vi sửa đổi | Đọc nội dung, điều kiện chuyển tiếp và căn cứ chấp thuận |
| Xem điều trị sau nâng cấp là tai nạn mới | REC hoặc V2 bị áp cho chi phí thuộc A | Kiểm chứng quan hệ với sự kiện theo định nghĩa sản phẩm |
| Trừ khấu trừ lần nữa cho 15 bổ sung | Làm giảm quyền lợi không đúng đơn vị tính | Tính lại tổng cùng sự kiện, rồi trừ khoản đã chi/phân bổ |
| Cộng lại 15 gửi qua hai kênh | Trả trùng và chiếm quỹ sai | Kiểm tra chứng từ, lịch sử sử dụng và liên kết hồ sơ gốc |
| Dùng số dư 14,6 làm trần tổng A rồi trừ 30,4 | Trừ chính khoản A đã chi hai lần | Tách dung lượng cho toàn bộ A khỏi số tiền tăng thêm |
| Nâng cấp tạo lại quỹ 100 mới | Tổng sử dụng thực tế vượt cam kết | Giữ khóa kỳ và sổ cũ, chỉ thay phần D04 cho phép |
| Hai hồ sơ cùng đọc rồi ghi số dư | Tổng phân bổ vượt 100 dù từng hồ sơ tính đúng | Chốt quy tắc thứ tự và cập nhật quỹ nhất quán |
| Trả toàn bộ tổng 40 khi bổ sung | A nhận thêm 40 thay vì 9,6 | Đối chiếu tổng được hưởng với đã chi và phân bổ A |
| Trả cho Minh vì Minh nộp yêu cầu | Sai người nhận theo MED của ca | Xác minh người nhận từng quyền lợi, không suy từ người nộp |

## 8. Bài thực hành

Mỗi bài là một ca độc lập. Không cộng số tiền giữa các bài; đơn vị đều là triệu đồng.

### Bài 1: Chọn đúng bộ cam kết

Hợp đồng H-27 có V1 trước 01/07 và V2 từ 00:00 ngày 01/07, giờ Việt Nam. E-01 được chấp thuận 25/06, phát hành 26/06 và chỉ áp cho tai nạn từ ngày hiệu lực, không hồi tố. Các tai nạn và thời điểm dưới đây đã được xác minh.

| Hồ sơ | Ngày tai nạn | Ngày nhận |
|---|---|---|
| X | 12/06 | 20/07 |
| Y | 30/06, 23:59 | 02/07 |
| Z | 01/07, 00:00 | 05/07 |

V1 có khấu trừ 2, doanh nghiệp trả 80% sau khấu trừ, trần 40. V2 có khấu trừ 1, doanh nghiệp trả 90%, trần 60. Lập bảng phiên bản và ba tham số cho X/Y/Z. Giải thích vì sao ngày nhận không quyết định trong đề này. Nếu chưa xác minh được Z xảy ra trước hay sau 00:00, phải xử lý gì?

### Bài 2: Tính khoản bổ sung của sự kiện cũ

Tai nạn A thuộc V1. Quy tắc: khấu trừ 2/sự kiện, doanh nghiệp trả 80% sau khấu trừ, trần MED 40/sự kiện, quỹ năm chung 100. Trước A, hồ sơ khác đã chi 50, không có giữ chỗ.

- Lần đầu A có chi phí hợp lệ 30 và đã được chi đúng.
- Sau đó thêm chi phí hợp lệ 25 cho cùng A, không phải chứng từ trùng.
- Không phát sinh sử dụng hoặc giữ chỗ khác giữa hai lần.

Tính chi lần đầu, tổng quyền lợi A sau bổ sung, chi thêm và tổng quỹ đã dùng. Nêu hai phép tính sai thường gặp và cách phát hiện.

### Bài 3: Cạnh tranh hạn mức và giải phóng giữ chỗ

Trở lại ca chính: hồ sơ khác đã chi 55, A đã chi 30,4, tổng nhu cầu MED A sau bổ sung và trần riêng là 40. Quỹ năm chung 100. Hồ sơ B cùng quỹ đã được phân bổ 12 nhưng chưa thanh toán; giả định D05 cho phép giữ chỗ này và B được quyết định trước phần tăng A.

1. Tính tổng A được phân bổ và phần tăng A.
2. Giả sử phần tăng A đã được thanh toán đúng, B sau đó bị bác có căn cứ, giải phóng toàn bộ 12. Không có thay đổi nào khác. A có thể được xét thêm tối đa bao nhiêu trong các giả định này? Quỹ còn bao nhiêu sau khi trả đủ phần đó?
3. Nếu lệnh chuyển khoản cho A được thử lại vì mất phản hồi, số tiền kinh tế của quyết định có được tăng không? Cần đối soát trạng thái nào trước khi tạo lệnh khác?

### Bài 4: Soạn bản ghi quyết định và câu trả lời khách hàng

Minh đề nghị dùng V2 cho khoản MED của A vì chứng từ bổ sung đến ngày 01/08. Tai nạn 12/06 đã được xác minh; E-01 có hiệu lực 01/07, không hồi tố. MED V1: khấu trừ 2, doanh nghiệp trả 80%, trần 40. Tổng chi phí hợp lệ A 55, các hồ sơ khác đã chi 55, A đã nhận 30,4, không có giữ chỗ khác. Lan là người được bảo hiểm và người nhận MED đã xác minh; Thu chỉ được chỉ định cho quyền lợi tử vong riêng.

Soạn:

- Một bản ghi nội bộ có bộ nguồn, phiên bản, phép tính, khoản còn trả và người nhận.
- Một đoạn giải thích ngắn, không đổ lỗi khách hàng và không nói “nâng cấp không có tác dụng”.
- Ba dữ kiện nếu thay đổi sẽ khiến kết quả cần được tái xét; không tự biến chúng thành quyền hồi tố.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Hồ sơ | Bộ cam kết | Khấu trừ/sự kiện | Phần doanh nghiệp trả | Trần MED |
|---|---|---:|---:|---:|
| X | V1 | 2 | 80% | 40 |
| Y | V1 | 2 | 80% | 40 |
| Z | V2 | 1 | 90% | 60 |

Đề bài chọn theo tai nạn và đã xác định chính xác biên hiệu lực. Ngày nhận chỉ cho biết lúc quy trình hồ sơ bắt đầu. Nếu mốc Z chưa được chứng minh, tạm giữ kết quả chọn tham số ở trạng thái cần xác minh; ghi thiếu chứng cứ gì, ai xác minh, không tự chọn ngày có lợi/bất lợi và không tự kết luận từ chối.

**Bài 2**

```text
Lần đầu:
  (30 - 2) × 80% = 22,4
  min(22,4; 40; 100 - 50) = 22,4

Sau bổ sung:
  Tổng chi phí = 30 + 25 = 55
  (55 - 2) × 80% = 42,4
  Tổng A = min(42,4; 40; 100 - 50) = 40
  Chi thêm = 40 - 22,4 = 17,6

Tổng quỹ đã dùng = 50 + 22,4 + 17,6 = 90
Còn = 10
```

Sai thứ nhất: áp khấu trừ 2 lên 25 bổ sung rồi nhân 80%, được 18,4; nó không phải phần tăng đúng 17,6 vì chưa tính lại cả trần sự kiện. Sai thứ hai: trả lại tổng 40 mà không trừ 22,4 đã chi; kết quả tổng A 62,4 vượt trần 40. Ngoài ra, lấy số dư 27,6 sau lần đầu làm trần tổng A rồi trừ 22,4 là trừ A hai lần.

**Bài 3**

```text
Dung lượng toàn bộ A = 100 - 55 - 12 = 33
Tổng A được phân bổ = min(40; 33) = 33
Phần tăng A = 33 - 30,4 = 2,6

B bị bác và giải phóng 12:
  A đã nhận tổng 33
  A còn nhu cầu theo trần = 40 - 33 = 7
  Có thể xét thêm 7 khi không có sử dụng khác
  Tổng sử dụng cuối = 55 + 33 + 7 = 95
  Quỹ còn 5
```

Phản hồi chuyển khoản bị mất không tự tạo quyền nhận tiền mới. Đối soát mã quyết định, khoản đã phân bổ, mã lệnh/giao dịch, trạng thái tại kênh thanh toán và trạng thái đã chi. Nếu đã chi thành công thì không chi lần hai. Nếu chưa xác định kết quả, xử lý theo luồng đối soát/thử lại có kiểm soát, không tạo quyết định mới chỉ để vượt trạng thái chờ.

**Bài 4**

Bản ghi cần thể hiện H-27/Lan/MED/A ngày 12/06, bộ D01+D02 V1; đã xem E-01 nhưng không áp cho A do phạm vi từ 01/07 và không hồi tố. Tổng A là `min((55 - 2) × 80%; 40; 100 - 55) = 40`; khoản còn trả `40 - 30,4 = 9,6`. Người nhận MED là Lan đã xác minh, không tự trả cho Minh hay Thu. Lưu kỳ năm 2027 và sổ dùng chung để kiểm quỹ còn 5 sau khi chi.

Ví dụ giải thích: “Quyền lợi nâng cấp đã có hiệu lực từ ngày 01/07 cho các tai nạn thuộc phạm vi sửa đổi. Tai nạn ngày 12/06 của Lan được xét theo bộ quyền lợi trước thời điểm đó, dù chứng từ bổ sung được nộp sau. Với các khoản đã xác minh, tổng MED cho sự kiện này là 40 triệu; đã chi 30,4 triệu nên phần bổ sung được xét trả là 9,6 triệu cho Lan theo hồ sơ người nhận.”

Ba dữ kiện có thể làm cần tái xét: ngày tai nạn được sửa có chứng cứ và thẩm quyền; một xác nhận hợp lệ khác làm thay đổi phạm vi hiệu lực; chi phí/chứng từ hoặc dữ liệu sử dụng, giữ chỗ của quỹ thay đổi sau xác minh. Mỗi nhánh cần kiểm tra căn cứ và tác động, không mặc nhiên kết luận được thêm tiền. Thay người nộp hoặc nộp lại cùng chứng từ không phải một quyền hồi tố.

</details>

## 9. Câu hỏi tự kiểm tra

1. Vì sao “đã nâng quyền lợi” và “được dùng V2 cho A” là hai kết luận khác nhau?
2. Trong đề bài, điều trị thực hiện sau 01/07 có tự làm tai nạn 12/06 trở thành sự kiện V2 không?
3. Tại sao không lấy 14,6 còn trong quỹ sau lần đầu làm trần tổng A rồi trừ 30,4 đã chi?
4. Một bản sao chứng từ qua kênh khác khác một khoản chi phí mới như thế nào?
5. Khi B được phân bổ trước, vì sao A có thể chỉ tăng 2,6 dù trần MED A là 40?
6. Nếu sửa ngày sự kiện được chấp nhận sau chi trả, cần bảo toàn những dấu vết nào và không được tự làm điều gì?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Kết luận thứ nhất nói về luồng thay đổi hợp đồng. Kết luận thứ hai cần phạm vi hiệu lực của sửa đổi, người/quyền lợi và sự kiện cụ thể. E-01 của đề bài áp cho tai nạn từ 01/07, không hồi tố; A ngày 12/06 vẫn dùng V1.
2. Không. D01/D04 giả định nhóm chi phí theo tai nạn. Ngày điều trị hoặc tiếp nhận không tự tạo tai nạn khác. Nếu một sản phẩm thật có định nghĩa hoặc mốc khác, phải đọc đúng căn cứ đó thay vì dùng quy tắc bài này cho mọi sản phẩm.
3. 14,6 đã được tính sau khi trừ A 30,4. Dùng nó làm trần tổng A rồi trừ A tiếp là trừ hai lần. Tính dung lượng cho toàn bộ A từ 100 trừ hồ sơ khác 55, được 45; hoặc tính phần tăng từ số dư với một công thức tương đương không trừ lặp.
4. Bản sao là một lần tiếp nhận khác của nội dung đã tính, cần liên kết hồ sơ và lịch sử. Khoản mới phải được xác minh nội dung chưa sử dụng, liên quan đúng người/sự kiện và thuộc phạm vi. Không chỉ dựa vào tên hay băm tập tin.
5. Trần 40 không dành riêng 40 tiền mặt cho A. Khi quỹ 100 đã có hồ sơ khác 55 và B giữ 12, tổng dung lượng cho A chỉ 33. A đã được chi 30,4, nên phần tăng là 2,6 theo thứ tự đã chốt trong D05.
6. Giữ dữ kiện, bộ nguồn và quyết định cũ; lưu chứng cứ mới, người xác minh, phê duyệt sửa, quyết định tái xét, khoản đã chi/phân bổ và chênh lệch. Không âm thầm sửa quá khứ, chi toàn bộ tổng mới lần nữa hoặc tự suy ra quyền thu hồi từ một phép tính âm.

</details>

## 10. Checklist rà soát tình huống nâng quyền lợi

- [ ] Đã phân biệt bên mua, người được bảo hiểm, người thụ hưởng và người nhận khoản đang xét.
- [ ] Đã xác minh mã sự kiện, ngày xảy ra và quan hệ của từng chi phí với sự kiện.
- [ ] Đã tách ngày yêu cầu, chấp thuận, phát hành, hiệu lực và tiếp nhận hồ sơ.
- [ ] Có đủ nguồn chứng minh phạm vi, chuyển tiếp hoặc hồi tố của sửa đổi.
- [ ] Bộ tham số áp dụng cùng quyền lợi, người và khoảng hiệu lực, không trộn V1/V2.
- [ ] Đã đọc biên thời gian, múi giờ và định nghĩa sự kiện theo sản phẩm.
- [ ] Đã phân biệt bổ sung hợp lệ với chứng từ hoặc yêu cầu đã tính.
- [ ] Khấu trừ và trần được áp đúng đơn vị sự kiện, không áp lại theo lượt nộp.
- [ ] Công thức lũy kế đối chiếu khoản A đã chi và phân bổ chưa chi, không trừ hai lần.
- [ ] Quỹ năm giữ nguyên khóa kỳ và lịch sử; nâng cấp không tự cấp lại tiền.
- [ ] Các hồ sơ dùng chung quỹ có phân bổ nhất quán và thứ tự được xác nhận.
- [ ] Đã giữ riêng các nhánh A-trước, B-trước, giải phóng và tai nạn mới C.
- [ ] Quyết định, người nhận, lệnh thanh toán và kết quả đối soát có liên kết.
- [ ] Có thể giải thích vì sao áp hoặc không áp sửa đổi bằng dữ kiện và điều khoản cụ thể.
- [ ] Các điểm chưa đủ chứng cứ được giao xác minh, không che bằng giả định ngầm.
- [ ] Kết quả tái xét bảo toàn lịch sử và chỉ xử lý chênh lệch có căn cứ.

## 11. Ghi nhớ

Trong ca chính, V2 đã có hiệu lực khi HS-A được tiếp nhận nhưng A vẫn dùng V1 vì tai nạn xảy ra 12/06 và E-01 không hồi tố. Sau bổ sung hợp lệ, tổng MED A là 40, đã chi 30,4 nên chi thêm 9,6 nếu chưa có hồ sơ khác cạnh tranh quỹ. Nếu B đã giữ 12 trước, phần tăng A chỉ 2,6; đây là tác động của quỹ chung, không phải đổi V1 thành V2.

Một quyết định đúng cần cả **cam kết lịch sử** lẫn **dữ liệu sử dụng hiện tại của đúng quỹ**. Không đóng băng số dư ở ngày tai nạn, không viết lại điều khoản theo ngày xử lý và không biến một bản tiếp nhận mới thành quyền lợi mới.

## Tài liệu tham khảo

Các nguồn được mở đối chiếu ngày 17/12/2026. Nguồn dưới đây hỗ trợ cách đọc tài liệu và quản lý sửa đổi; không phải nguồn của mã, công thức hoặc các số tiền giả định trong bài.

1. [NAIC — What is an Insurance Endorsement or Rider?](https://content.naic.org/article/consumer-insight-what-insurance-endorsement-or-rider): sửa đổi có thể thay đổi phạm vi và giới hạn; cần đối chiếu với hợp đồng gốc. Bối cảnh Hoa Kỳ, không thay cho căn cứ hợp đồng hoặc pháp luật áp dụng tại Việt Nam.
2. [AIA Việt Nam — Thông báo điều chỉnh Quy tắc và Điều khoản](https://www.aia.com.vn/vi/ve-chung-toi/truyen-thong/thong-bao/thong-bao-dieu-chinh-quy-tac-dieu-khoan-spbh.html): ví dụ thực tế thông báo có ngày áp dụng và danh sách sản phẩm; phải xác minh phạm vi đối với hợp đồng cụ thể.
3. [South Carolina Department of Insurance — Understanding Your Insurance Policy](https://doi.sc.gov/957/Understanding-Your-Insurance-Policy): gợi ý đọc thông tin hợp đồng, phạm vi, điều kiện, định nghĩa và sửa đổi như các phần liên quan. Bối cảnh Hoa Kỳ; không suy thành thứ tự ưu tiên pháp lý cho mọi hợp đồng.
