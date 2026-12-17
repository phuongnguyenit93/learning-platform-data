# Nghiệm thu cùng tình huống với hai khóa dùng quy chế khác nhau

> **Trọng tâm bài học:** Nghiệm thu cùng dữ kiện nghiệp vụ trên hai khóa để chứng minh hệ thống chọn đúng chương trình và phiên bản quy chế của từng người học. **Nguyên tắc cốt lõi:** Khác biệt đầu ra phải truy được về điều khoản có hiệu lực tại đúng cơ sở đào tạo; các bất biến dùng chung về sức chứa, lịch sử điểm và tín chỉ vẫn phải được bảo toàn.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi thiết lập dữ liệu đối chiếu hai khóa.
- Xác định bộ chính sách áp dụng từ cơ sở đào tạo, chương trình được gán, thời điểm sự kiện và điều khoản chuyển tiếp.
- Tính và đối chiếu đầu ra về tải, tiên quyết, học cải thiện, điểm đại diện, hạn phúc khảo và tín chỉ hoàn thành cho K24/K25.
- Kiểm chứng bất biến khi hai khóa tranh suất cuối hoặc nhận lời mời từ danh sách chờ, kể cả gửi lại yêu cầu.
- Lập biên bản nghiệm thu có đầu vào, kết quả mong đợi, bằng chứng và nhánh thiếu/xung đột chính sách để phòng đào tạo xác nhận.

## 1. Phạm vi và ranh giới bài học

Một hệ thống học vụ có thể xử lý đúng sinh viên khóa mới nhưng làm sai sinh viên khóa cũ nếu chỉ dùng một bộ quy tắc được đánh dấu là “hiện hành”. Cũng có thể xảy ra chiều ngược lại: sửa lỗi cho khóa cũ khiến khóa mới được đăng ký vượt tải hoặc dùng sai kết quả học lại.

Nghiệm thu theo hai khóa không đơn giản là chạy cùng ca kiểm thử hai lần. Cần chứng minh rằng:

- Hai người học có dữ kiện nghiệp vụ tương đương, chỉ khác những thuộc tính cần thiết để xác định quy chế và chương trình áp dụng.
- Mỗi kết quả được suy ra từ đúng cơ sở đào tạo, đúng phiên bản chính sách, đúng chương trình của khóa và đúng thời điểm nghiệp vụ.
- Những quy tắc dùng chung, như không vượt sức chứa lớp học phần, vẫn được giữ khi hai khóa tương tác với cùng tài nguyên.
- Khác biệt về kết quả là có chủ đích và giải thích được, không phải do dữ liệu chuẩn bị thiếu hoặc do cấu hình thay đổi giữa các lần chạy.

Bài học tập trung vào nghiệm thu nghiệp vụ đào tạo: đăng ký, tiên quyết, xếp lịch, tranh suất, danh sách chờ, học lại, phúc khảo, công nhận tín chỉ và xét hoàn thành chương trình. Không trình bày lại các kỹ thuật BA cơ bản.

> Toàn bộ cơ sở đào tạo, mã chính sách, ngưỡng điểm và thời hạn dưới đây là dữ liệu học tập giả định. Không dùng các con số này làm quy định cho trường thật. Khi triển khai, phải thay bằng văn bản đã được cơ sở đào tạo phê duyệt, kể cả điều khoản chuyển tiếp và thẩm quyền ngoại lệ.

## 2. Xác định đúng đối tượng trước khi đối chiếu quy chế

| Đối tượng | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Cơ sở đào tạo | Nơi ban hành hoặc chấp thuận các chính sách áp dụng | `MH`, Học viện Minh Hải giả định |
| Khóa | Nhóm tuyển sinh dùng để xác định chương trình và nhánh quy chế | `K24`, `K25` |
| Chương trình áp dụng | Tập yêu cầu phải hoàn thành, cấu trúc tín chỉ và ánh xạ tương đương của người học | `CT-CNTT-K24-v1`, `CT-CNTT-K25-v1` |
| Học phần | Đơn vị học thuật có mã, số tín chỉ và quan hệ tiên quyết trong chương trình | `DB201`, Cơ sở dữ liệu, 3 tín chỉ |
| Kỳ học | Khoảng quản lý đào tạo mà các lớp học phần được mở và người học đăng ký | `HK1-2026` |
| Lớp học phần | Lần tổ chức giảng dạy một học phần trong kỳ, có lịch và sức chứa | `DB201-HK1-2026-01` |
| Lần đăng ký | Bản ghi một người học đăng ký một lớp học phần, có trạng thái và lịch sử xử lý riêng | `REG-A-DB201-02` |
| Lần thi | Một lần dự thi hoặc đánh giá được gắn với lần đăng ký theo chính sách thi | `EX-A-DB201-02-1` |
| Kết quả công nhận | Quyết định quy đổi học tập trước đó sang yêu cầu cụ thể của chương trình | `REC-A-001` |

Các nhầm lẫn cần loại bỏ ngay trong nghiệm thu:

- Đổi từ lớp học phần này sang lớp khác không có nghĩa là đổi học phần.
- Học lại tạo lần đăng ký mới. Không ghi đè lần đăng ký trước để biến lịch sử trượt thành lịch sử đạt.
- Phúc khảo một bài thi không tự tạo một lần thi mới; đây là xét lại kết quả của lần thi được chỉ định.
- Tín chỉ được công nhận có thể đáp ứng một yêu cầu học tập mà không tạo lớp học phần, lần đăng ký hoặc lần thi tại trường.
- Khóa không đồng nghĩa với kỳ học. Cả `K24` và `K25` đều có thể học trong `HK1-2026`.

## 3. Bộ hồ sơ giả định dùng xuyên suốt

### 3.1. Phạm vi và thời gian

Học viện `MH` mở kỳ `HK1-2026`. Hai sinh viên `A24` và `B25` cùng ngành CNTT, lần lượt thuộc `K24` và `K25`. Không có miễn trừ cá nhân, không bảo lưu, không chuyển ngành, không nợ học phí và không bị hạn chế đăng ký, trừ khi một ca nêu khác.

Các mốc dưới đây dùng múi giờ `Asia/Ho_Chi_Minh`, độ chính xác đến giây:

| Mốc | Giá trị giả định |
|---|---|
| Thời điểm kiểm tra đăng ký chính | `2026-08-20T09:00:00+07:00` |
| Cửa sổ đăng ký | Từ `2026-08-17T08:00:00+07:00` đến trước `2026-08-24T17:00:00+07:00` |
| Công bố điểm dùng trong ca phúc khảo | `2026-12-01T10:00:00+07:00` |
| Quy ước khoảng hiệu lực | Bao gồm mốc bắt đầu, không bao gồm mốc kết thúc: `[từ, đến)` |

Mỗi ca là một nhánh độc lập, phải phục hồi dữ liệu đầu vào trước khi chạy ca tiếp theo. Không cộng 15 tín chỉ của ca tải học tập với kết quả đăng ký ở ca tranh suất hoặc ca tiên quyết.

### 3.2. Hồ sơ ràng buộc quy chế

| Thuộc tính | Sinh viên A24 | Sinh viên B25 |
|---|---|---|
| Cơ sở đào tạo | `MH` | `MH` |
| Khóa | `K24` | `K25` |
| Chương trình được gán | `CT-CNTT-K24-v1` | `CT-CNTT-K25-v1` |
| Chính sách học vụ | `HV-K24-v1` | `HV-K25-v1` |
| Chính sách vận hành đăng ký dùng chung | `DK-HK1-2026-v1` | `DK-HK1-2026-v1` |
| Điều khoản chuyển tiếp | Giữ `HV-K24-v1` cho các tình huống trong bài | Không áp dụng nhánh K24 |

Trong bộ dữ liệu này, hai chính sách học vụ và chính sách vận hành có hiệu lực cho các sự kiện được nêu từ `2026-08-01T00:00:00+07:00` đến trước `2027-08-01T00:00:00+07:00`. Việc có một chính sách mới hơn trong kho văn bản không tự làm mất ràng buộc đã được phê duyệt của A24.

Ràng buộc chương trình được lưu trong hồ sơ áp dụng của từng sinh viên, không suy ngược từ tên lớp hành chính. Nếu hồ sơ có quyết định đổi chương trình, phải có thời điểm hiệu lực, phạm vi chuyển đổi và cách xử lý kết quả đã tích lũy; bài này không giả định có quyết định như vậy.

### 3.3. Các điều khoản cần nghiệm thu

Mã `Rxx` là mã điều khoản nội bộ của bộ đề giả định, dùng để truy vết kết quả.

| Điều khoản | `HV-K24-v1` và chương trình K24 | `HV-K25-v1` và chương trình K25 |
|---|---|---|
| `R01` Tải đăng ký | Tối đa 18 tín chỉ trong kỳ | Tối đa 16 tín chỉ trong kỳ |
| `R02` Tiên quyết DB201 | Phải hoàn thành PR101; chấp nhận kết quả công nhận PR101 đã phê duyệt và ánh xạ vào chương trình | Phải hoàn thành PR101; với kết quả công nhận cần thêm minh chứng thực hành đã được duyệt |
| `R03` Học lại học phần đã đạt | Được đăng ký cải thiện nếu điểm học phần dưới 7,0/10 | Được đăng ký cải thiện nếu điểm học phần dưới 6,0/10 |
| `R04` Kết quả dùng khi tổng hợp học lại | Dùng điểm cao nhất trong các lần đăng ký đã hoàn tất hợp lệ | Dùng điểm của lần đăng ký hoàn tất hợp lệ mới nhất, kể cả thấp hơn lần trước |
| `R05` Hạn phúc khảo | 168 giờ từ thời điểm công bố điểm, nhận yêu cầu khi thời điểm nhận nhỏ hơn hạn cuối | 120 giờ từ thời điểm công bố điểm, nhận yêu cầu khi thời điểm nhận nhỏ hơn hạn cuối |
| `R06` Công nhận PR101 | Kết quả ngoài trường được phê duyệt có thể hoàn thành yêu cầu PR101 và làm bằng chứng tiên quyết | Cần kết quả ngoài trường được phê duyệt và minh chứng thực hành được duyệt mới hoàn thành yêu cầu PR101 |

Những quy tắc dùng chung theo `DK-HK1-2026-v1`:

| Mã | Nội dung đã chốt trong bộ đề |
|---|---|
| `D01` Tính tải | Chỉ cộng tín chỉ của các lần đăng ký đang `CONFIRMED` trong kỳ; không cộng yêu cầu bị từ chối, đã hủy hoặc đang chờ suất |
| `D02` Trùng lịch | Không xác nhận hai lớp có buổi học bắt buộc giao nhau; các ca trong bài dùng cùng ngày, cùng cơ sở, cùng múi giờ |
| `D03` Sức chứa | Số lần đăng ký `CONFIRMED` không vượt sức chứa lớp; không giữ chỗ chỉ vì người học đang xem màn hình |
| `D04` Hàng chờ | Chỉ đưa người đang đáp ứng các điều kiện học vụ vào hàng chờ khi lớp hết chỗ; thứ tự theo số tiếp nhận do hệ thống cấp, không theo đồng hồ máy khách |
| `D05` Mời nhận suất | Suất trống được giữ cho một lời mời có hạn 12 giờ; người học phải xác nhận trước hạn và được kiểm tra lại các điều kiện đang áp dụng |
| `D06` Xử lý điểm thay đổi | Quyết định phúc khảo đã duyệt cập nhật kết quả dẫn xuất; không tự hủy đăng ký đã xác nhận hoặc quyết định tốt nghiệp đã ban hành, mà tạo hồ sơ rà soát theo thẩm quyền |

Các quy tắc không được mô tả ở đây không được tự suy ra. Chẳng hạn, không dùng hạn phúc khảo để suy ra hạn đóng học phí; không dùng quy tắc học cải thiện để kết luận quyền thi lại sau khi vắng thi.

## 4. Thiết kế phép đối chiếu có thể giải thích

### 4.1. Cùng tình huống không có nghĩa là cùng mọi khóa dữ liệu

Hai sinh viên không thể có cùng mã hồ sơ hay cùng lần đăng ký. “Cùng tình huống” ở đây nghĩa là tương đương về dữ kiện quyết định: cùng tải hiện tại, cùng điểm đầu vào, cùng học phần muốn đăng ký, cùng trạng thái phê duyệt và cùng thời điểm sự kiện. Các khác biệt có chủ đích là khóa, chương trình và nhánh chính sách.

Nên tách đầu vào thành ba nhóm:

1. **Ngữ cảnh áp dụng:** cơ sở đào tạo, sinh viên, khóa, chương trình, loại hình đào tạo và các quyết định chuyển tiếp.
2. **Dữ kiện nghiệp vụ:** điểm, kết quả công nhận, lớp học phần, tải đang xác nhận, lịch và sức chứa.
3. **Sự kiện cần xử lý:** yêu cầu đăng ký, chấp nhận lời mời, gửi phúc khảo hoặc tổng hợp kết quả, kèm thời điểm và mã yêu cầu chống ghi trùng.

Chỉ đổi nhóm thứ nhất khi cần chứng minh một khác biệt giữa hai khóa. Khi đổi cả điểm lẫn quy chế, không thể biết kết quả khác nhau do đâu.

### 4.2. Quy trình xác định chính sách cho một quyết định

```mermaid
flowchart TD
    A["Nhận sự kiện và thời điểm nghiệp vụ"] --> B["Xác định MH và hồ sơ người học"]
    B --> C["Lấy chương trình được gán và quyết định chuyển tiếp"]
    C --> D["Chọn phiên bản chính sách đúng phạm vi và hiệu lực"]
    D --> E{"Có đúng một bộ chính sách áp dụng?"}
    E -->|Không| F["Dừng quyết định và báo thiếu hoặc xung đột cấu hình"]
    E -->|Có| G["Kiểm tra học phần, lớp, lần đăng ký và lần thi liên quan"]
    G --> H["Ra quyết định và cập nhật trong phạm vi được phép"]
    H --> I["Lưu kết quả, lý do, phiên bản và bằng chứng đầu vào"]
    F --> J["Ghi nhận lỗi cấu hình để người có thẩm quyền xử lý"]
```

Không chọn chính sách chỉ bằng “ngày hôm nay” hoặc “phiên bản lớn nhất”. Cũng không mặc định mọi điều khoản đều khóa theo thời điểm nhập học: trong bài, giới hạn tải đi theo nhánh học vụ của khóa, còn sức chứa và hàng chờ đi theo chính sách vận hành của kỳ.

Nếu không tìm thấy phiên bản phù hợp, hoặc có hai phiên bản cùng hiệu lực nhưng không có quan hệ thay thế rõ ràng, kết quả đúng là tạm dừng quyết định để xử lý cấu hình. Không tự rơi về quy chế mới nhất và báo “đăng ký thành công”.

### 4.3. Gói bằng chứng tối thiểu

Đối với mỗi ca, biên bản cần chỉ ra được:

- Mã ca, phiên bản dữ liệu chuẩn bị, sinh viên và chương trình được áp dụng.
- Học phần, lớp học phần, kỳ học; lần đăng ký hoặc lần thi nếu liên quan.
- Sự kiện và thời điểm quyết định, không chỉ thời điểm mở trang.
- Chính sách, phiên bản và điều khoản đã được dùng; mã quyết định công nhận hoặc ngoại lệ nếu có.
- Kết quả mong đợi, kết quả thực tế, thay đổi trạng thái và dữ liệu không được phép thay đổi.
- Với ca đồng thời: thứ tự tiếp nhận, mã yêu cầu, số suất trước/sau và trạng thái lời mời.

Thông báo “không hợp lệ” không đủ làm bằng chứng nghiệm thu. Cần biết bị chặn vì thiếu tiên quyết, vượt tải hay hết chỗ; đây là các hướng xử lý khác nhau cho sinh viên và phòng đào tạo.

## 5. Bộ ca nghiệm thu đối chiếu

### Ca 01. Cùng tải hiện tại, khác giới hạn của khóa

**Dữ kiện độc lập:** A24 và B25 mỗi người có 15 tín chỉ `CONFIRMED` trong `HK1-2026`. Cả hai yêu cầu học phần 3 tín chỉ, đã đạt tiên quyết, không trùng lịch, lớp còn ít nhất hai chỗ. Không có ngoại lệ vượt tải.

| Kiểm tra | A24 | B25 |
|---|---|---|
| Tải sau khi thêm | 15 + 3 = 18 | 15 + 3 = 18 |
| So với giới hạn | 18 ≤ 18 | 18 > 16 |
| Kết quả | Xác nhận đăng ký | Từ chối do vượt tải |
| Tải được lưu | 18 tín chỉ | Giữ 15 tín chỉ |
| Truy vết | `HV-K24-v1/R01`, `D01` | `HV-K25-v1/R01`, `D01` |

**Điểm nghiệm thu:** B25 không bị đưa vào hàng chờ vì lỗi của B25 là không đủ điều kiện học vụ, không phải thiếu chỗ. Việc từ chối không được tạo khoản học phí như một đăng ký thành công. Việc tạo thông báo yêu cầu bổ sung tín chỉ được xét riêng theo quy trình học phí, không suy ra từ ca này.

**Biên cần thử:** Với học phần 3 tín chỉ, tải hiện tại 15 của K24 và 13 của K25 đều phải được chấp nhận nếu các điều kiện khác đạt; tải 16 của K24 hoặc 14 của K25 đều phải bị từ chối. Điều kiện là tổng sau thêm không lớn hơn trần, không phải nhỏ hơn trần.

### Ca 02. Cùng quyết định công nhận, khác mức bằng chứng tiên quyết

**Dữ kiện độc lập:** Mỗi người có một kết quả học tập ngoài trường được phê duyệt, quy đổi thành `PR101` 3 tín chỉ. Mỗi hồ sơ đều có ánh xạ đến đúng yêu cầu PR101 của chương trình đang áp dụng. Minh chứng thực hành đang `PENDING`, chưa được duyệt. Không có kết quả PR101 học tại MH. Tải mỗi người là 9 tín chỉ, DB201 còn chỗ và không trùng lịch.

| Kiểm tra | A24 | B25 |
|---|---|---|
| Yêu cầu PR101 của chương trình đã hoàn thành? | Có, theo `R06` của K24 | Chưa, còn thiếu minh chứng thực hành |
| Đủ tiên quyết DB201? | Có | Không |
| Đăng ký DB201 | Xác nhận | Từ chối, nêu rõ thiếu minh chứng được duyệt |

Không diễn giải kết quả thành “học phần ngoài trường luôn được/không được chấp nhận”. Khác biệt nằm ở yêu cầu bằng chứng của chương trình và quy chế đang áp dụng. Nếu kết quả công nhận chỉ có chữ “đã duyệt” nhưng chưa xác định quy đổi vào yêu cầu nào của chương trình B25, dữ kiện chưa đủ để kết luận hoàn thành tiên quyết.

**Biến thể:** Duyệt minh chứng thực hành của B25, sau đó gửi lại yêu cầu bằng mã yêu cầu mới. Nếu các điều kiện khác không đổi, B25 phải được xác nhận theo `HV-K25-v1/R02, R06`. Không sửa lần yêu cầu bị từ chối trước thành chưa từng bị từ chối.

**Phân biệt quan trọng:** Đang đăng ký PR101 trong cùng kỳ không phải đã hoàn thành PR101. Bộ đề không cho phép học song hành, vì vậy chỉ có lần đăng ký PR101 đang học thì cả hai khóa đều chưa đủ tiên quyết DB201.

### Ca 03. Cùng trùng lịch, cả hai khóa cùng bị chặn

**Dữ kiện độc lập:** Mỗi người đã có một lớp bắt buộc học ngày `2026-09-15` từ 09:00 đến 10:30. Lớp DB201 muốn thêm có buổi bắt buộc cùng ngày từ 10:00 đến 11:30. Cả hai đáp ứng tiên quyết, còn tải và còn chỗ.

Hai khoảng giao nhau từ 10:00 đến 10:30. Cả A24 và B25 đều bị từ chối theo `DK-HK1-2026-v1/D02`. Việc K24 được tối đa nhiều tín chỉ hơn không cho phép K24 bỏ qua xung đột lịch.

**Biên cần thử:** Đổi giờ bắt đầu của DB201 thành 10:30, giữ nguyên các dữ kiện khác. Với quy ước khoảng `[bắt đầu, kết thúc)`, không có phút giao nhau nên không chặn vì trùng giờ. Ca này không kết luận về thời gian di chuyển giữa cơ sở; cả hai buổi được xác định ở cùng cơ sở và bộ đề không có quy tắc đệm di chuyển.

**Điểm nghiệm thu:** Hệ thống phải xét các buổi học cụ thể trong kỳ, không chỉ so chuỗi “thứ Ba”, không chỉ xét lịch thi và không chỉ so mã học phần.

### Ca 04. Hai khóa tranh một suất cuối của cùng lớp

**Dữ kiện độc lập:** Lớp `DB201-HK1-2026-01` có sức chứa 40, đã có 39 đăng ký `CONFIRMED`, không có lời mời giữ suất còn hiệu lực. A24 và B25 đều đủ tiên quyết, không trùng lịch, mỗi người đang có 9 tín chỉ. Mỗi người gửi một yêu cầu hợp lệ gần đồng thời.

**Kết quả bắt buộc:**

- Chỉ một trong hai yêu cầu được chuyển sang `CONFIRMED`.
- Tổng số đăng ký xác nhận cuối cùng là 40, không phải 41.
- Người còn lại được vào hàng chờ nếu yêu cầu có chọn tham gia hàng chờ; nếu không, trả kết quả hết chỗ, không tự xác nhận.
- Không có ưu tiên K24 hay K25 trong bộ đề. Không ấn định A24 phải thắng khi thứ tự xử lý thực tế không được kiểm soát.

Đây là phép thử dùng chung tài nguyên, không phải hai bản sao lớp có cùng số lượng. Nếu dựng mỗi khóa một lớp riêng có một chỗ trống thì cả hai đăng ký được là đúng, nhưng ca đó không kiểm tra tranh suất cuối.

**Chạy lại:** Gửi lại cùng mã yêu cầu của người đã thành công phải trả về cùng quyết định, không tăng số đăng ký lên 41 và không tạo thêm lần đăng ký. Đổi mã yêu cầu nhưng vẫn đăng ký trùng cùng lớp phải được xử lý theo ràng buộc đăng ký duy nhất, không tạo suất thứ hai cho cùng người.

**Bằng chứng cần giữ:** hai mã yêu cầu, lớp chung, số tiếp nhận, kết quả của từng yêu cầu và số xác nhận sau cùng. Không chấp nhận báo cáo chỉ có hai ảnh màn hình “còn 1 chỗ” trước khi bấm đăng ký.

### Ca 05. Hàng chờ phải kiểm tra lại nhánh quy chế khi nhận suất

**Dữ kiện độc lập:** Lớp DB201 đầy. Mỗi người đang có 9 tín chỉ và đáp ứng mọi điều kiện khác, nên đều đủ điều kiện vào hàng chờ. B25 có số tiếp nhận 101, A24 có số 102. Sau đó mỗi người được xác nhận thêm 6 tín chỉ ở các lớp khác, không trùng lịch DB201. Tải hiện tại của mỗi người trở thành 15 tín chỉ.

Một chỗ DB201 được giải phóng. Theo `D04, D05`, hệ thống gửi lời mời đầu tiên cho B25, giữ đúng một suất trong 12 giờ. Lời mời chưa phải là lần đăng ký `CONFIRMED`.

| Thao tác | Kết quả mong đợi |
|---|---|
| B25 xác nhận lời mời trước hạn | Kiểm tra lại tải: 15 + 3 = 18 > 16; không xác nhận đăng ký |
| Xử lý lời mời B25 không còn đủ điều kiện | Kết thúc lời mời với lý do vượt tải, giải phóng quyền giữ suất; không xóa lịch sử số tiếp nhận 101 |
| Mời A24 đang ở vị trí kế tiếp | Cấp lời mời mới cho A24 theo chính sách vận hành |
| A24 xác nhận trước hạn | 15 + 3 = 18 ≤ 18; xác nhận nếu các điều kiện khác vẫn đạt |

Trong ca này, trạng thái minh họa là `WAITING → OFFERED → INELIGIBLE` đối với B25 và `WAITING → OFFERED → CONFIRMED` đối với A24. Tên trạng thái sản phẩm có thể khác nhưng phải phân biệt được đang chờ, đang được mời và đã đăng ký.

**Bất biến sức chứa:** Trong khi một lời mời còn hiệu lực giữ suất, yêu cầu đăng ký trực tiếp của người thứ ba không được lấy chính suất đó. Số đăng ký xác nhận cộng số suất đang được giữ bởi lời mời hợp lệ không được vượt 40.

**Biên thời gian:** Lời mời gửi `2026-08-21T09:00:00+07:00` hết hiệu lực lúc `2026-08-21T21:00:00+07:00`. Chấp nhận ở đúng mốc 21:00:00 là quá hạn theo quy ước `[từ, đến)`. Sau hết hạn, một yêu cầu gửi lại không được hồi sinh lời mời cũ; cần xử lý hàng chờ theo lượt hiện tại.

### Ca 06. Cùng điểm đã đạt, khác quyền đăng ký cải thiện

**Dữ kiện độc lập:** Mỗi người đã hoàn thành một lần đăng ký `MA101`, 3 tín chỉ, với điểm học phần hợp lệ 6,5/10. Cả hai muốn đăng ký lại để cải thiện trong lớp mới của `HK1-2026`, còn tải, không trùng lịch và còn chỗ. Bộ đề xác định 6,5 là điểm đạt.

| Kiểm tra | A24 | B25 |
|---|---|---|
| Điều kiện `R03` | 6,5 < 7,0 | 6,5 không nhỏ hơn 6,0 |
| Quyền đăng ký cải thiện | Được | Không được |
| Dữ liệu kết quả cũ | Giữ nguyên lần đăng ký có điểm 6,5 | Giữ nguyên lần đăng ký có điểm 6,5 |

Không mô tả trường hợp B25 là “hết chỗ”, “chưa đạt tiên quyết” hoặc “trượt học phần”. B25 đã đạt nhưng không thuộc phạm vi được học cải thiện của phiên bản chính sách này.

**Biên cần thử:** Điểm đúng 7,0 của K24 và đúng 6,0 của K25 đều không thuộc điều kiện “dưới” ngưỡng. Ca học lại do trượt cần điều khoản riêng; không suy từ quyền học cải thiện của người đã đạt.

### Ca 07. Cùng hai lần học hợp lệ, khác kết quả dùng để tổng hợp

**Dữ kiện độc lập:** Mỗi người có hai lần đăng ký hợp lệ của học phần 3 tín chỉ `MA101`: lần đầu 5,0, lần sau 4,0. Cả hai lần đều đã hoàn tất, lần sau muộn hơn lần đầu và quyền đăng ký lại đã được xác minh. Theo dữ liệu giả định, điểm đạt là từ 4,0 trở lên. Hai lần thi gắn với hai lần đăng ký khác nhau, không phải hai kết quả cùng một bài thi do phúc khảo.

| Đầu ra theo `R04` | A24 | B25 |
|---|---|---|
| Điểm đại diện MA101 | max(5,0; 4,0) = 5,0 | Điểm lần hoàn tất mới nhất = 4,0 |
| Tín chỉ hoàn thành của MA101 | 3 | 3 |
| Số tín chỉ của MA101 được cộng vào tổng yêu cầu | 3, không phải 6 | 3, không phải 6 |
| Hai kết quả gốc | Giữ cả hai | Giữ cả hai |

Để kiểm tra tác động tổng hợp, giả định ngoài MA101 mỗi người có đúng 9 tín chỉ đã đạt, tổng tích `điểm × tín chỉ` là 63. Bộ đề chỉ dùng trung bình theo thang 10 cho phép đối chiếu này:

```text
A24: (63 + 5,0 × 3) / (9 + 3) = 78 / 12 = 6,50
B25: (63 + 4,0 × 3) / (9 + 3) = 75 / 12 = 6,25
```

Không gọi các giá trị này là GPA thang 4, không tự quy đổi sang xếp loại tốt nghiệp. Công thức trung bình thực tế, học phần bị loại khỏi mẫu số và quy tắc làm tròn phải lấy từ chính sách của cơ sở đào tạo.

**Điểm nghiệm thu:** Không sửa điểm gốc 5,0 thành 4,0 khi tính cho B25. Thay đổi nằm ở lựa chọn kết quả dùng cho tổng hợp, có thể truy ngược về lần đăng ký nguồn.

### Ca 08. Cùng thời điểm gửi phúc khảo, khác thời hạn

**Dữ kiện độc lập:** Điểm của mỗi người được công bố lúc `2026-12-01T10:00:00+07:00`. Mỗi người gửi yêu cầu phúc khảo được hệ thống nhận lúc `2026-12-07T10:00:00+07:00`, tức sau 144 giờ. Không có quyết định gia hạn.

| Kiểm tra theo `R05` | A24 | B25 |
|---|---|---|
| Hạn cuối | `2026-12-08T10:00:00+07:00` | `2026-12-06T10:00:00+07:00` |
| 144 giờ so với hạn | 144 < 168 | 144 ≥ 120 |
| Tiếp nhận hồ sơ phúc khảo | Có | Không, đã quá hạn |

Tiếp nhận không đồng nghĩa với tăng điểm. Điểm đang công bố vẫn giữ nguyên trong lúc chờ xử lý. Hồ sơ phải tham chiếu đúng lần thi, bài thi hoặc thành phần điểm được yêu cầu xem xét, cùng phiên bản công bố; không chỉ ghi mã học phần chung.

**Biên cần thử:** Thử thời điểm nhỏ hơn hạn cuối một giây và đúng hạn cuối của mỗi khóa. Đồng hồ trình duyệt không phải nguồn tính hạn; dùng thời điểm tiếp nhận có thẩm quyền của hệ thống. Bộ đề tính theo giờ liên tục, không theo ngày làm việc, nên không tự loại cuối tuần ra khỏi phép tính.

**Tác động sau quyết định:** Nếu phúc khảo được duyệt thay đổi điểm một lần thi, phải tổng hợp lại điểm học phần của đúng lần đăng ký rồi áp dụng `R04` để xác định kết quả đại diện của từng khóa. Nếu phát hiện tác động đến đăng ký hoặc quyết định đã ban hành, thực hiện `D06`; không âm thầm xóa lịch sử hay tự thu hồi văn bằng.

### Ca 09. Cùng tín chỉ công nhận, khác mức hoàn thành chương trình

**Dữ kiện độc lập:** Mỗi người đã hoàn thành các yêu cầu khác của chương trình tương ứng. Để rút gọn bài tập, cả hai chương trình đều yêu cầu 120 tín chỉ và đều còn thiếu đúng yêu cầu bắt buộc `PR101` 3 tín chỉ. Mỗi người có 117 tín chỉ hợp lệ ngoài PR101, không có học phần dùng để bù PR101. Hồ sơ công nhận ngoài trường giống ca 02: đã duyệt quy đổi PR101 nhưng minh chứng thực hành vẫn `PENDING`.

| Kiểm tra | A24 | B25 |
|---|---|---|
| PR101 được tính hoàn thành? | Có, theo `R06` của K24 | Chưa, theo `R06` của K25 |
| Tín chỉ đáp ứng yêu cầu chương trình | 117 + 3 = 120 | 117 |
| Đạt điều kiện học tập trong ca này? | Có | Chưa |
| Phản hồi cần hiển thị | Đã đủ các yêu cầu học tập được mô tả | Còn thiếu PR101 và minh chứng thực hành được duyệt |

Không kết luận chỉ từ tổng tín chỉ hiển thị trên hồ sơ học tập ngoài trường. Phải kiểm tra tín chỉ đó có được dùng cho đúng yêu cầu của đúng chương trình hay chưa, và không cộng trùng một kết quả vào hai yêu cầu độc lập khi không có chính sách cho phép.

Kết quả “đủ điều kiện học tập” không tự động có nghĩa là đã tốt nghiệp. Các điều kiện khác, danh sách xét, thẩm quyền phê duyệt và quyết định tốt nghiệp là các bước riêng. Trong bộ đề này, không tạo quyết định tốt nghiệp chỉ vì phép tính đạt 120.

## 6. Ma trận đối chiếu và các ca lỗi chọn chính sách

### 6.1. Ma trận đầu ra tóm tắt

| Ca | Điểm thay đổi có chủ đích | A24 | B25 | Điều phải giữ giống nhau |
|---|---|---|---|---|
| 01 | Trần tải theo khóa | Được thêm 3 tín chỉ | Bị chặn | Không đổi tải nếu bị chặn |
| 02 | Bằng chứng tiên quyết | Được đăng ký DB201 | Thiếu minh chứng | Dùng đúng ánh xạ PR101 |
| 03 | Không có khác biệt chính sách | Chặn trùng lịch | Chặn trùng lịch | Cùng quy tắc giao khoảng |
| 04 | Chỉ khác hồ sơ khóa | Một trong hai nhận suất | Một trong hai nhận suất | Tổng xác nhận không vượt 40 |
| 05 | Kiểm tra tải lúc nhận suất | Có thể xác nhận | Bị chặn tại tải 15 | Không chiếm hai lần một suất |
| 06 | Ngưỡng học cải thiện | Được ở điểm 6,5 | Không được ở điểm 6,5 | Không ghi đè kết quả cũ |
| 07 | Chọn kết quả học lại | 5,0; trung bình 6,50 | 4,0; trung bình 6,25 | Chỉ cộng 3 tín chỉ MA101 |
| 08 | Hạn phúc khảo | Trong hạn | Quá hạn | Tiếp nhận chưa phải đổi điểm |
| 09 | Hoàn thành PR101 từ công nhận | Đủ yêu cầu học tập | Chưa đủ | Không tự ban hành tốt nghiệp |

Ca 04 không có kết quả cố định “A24 thành công, B25 thất bại”. Nghiệm thu dựa trên bất biến và thứ tự tiếp nhận đã thực sự ghi nhận. Nếu cần kiểm tra hai nhánh thành công một cách xác định, chạy hai lượt riêng có điều khiển thứ tự A24 trước rồi B25 trước.

### 6.2. Ca âm về phạm vi và phiên bản

| Dữ kiện gây lỗi | Hành vi mong đợi | Dấu hiệu không được chấp nhận |
|---|---|---|
| Thiếu hồ sơ gán chương trình của A24 | Dừng quyết định, báo thiếu ngữ cảnh áp dụng | Tự gán chương trình của K25 |
| Hai phiên bản học vụ cùng hiệu lực cho K24 mà không có thứ tự thay thế | Báo xung đột cấu hình để xử lý | Chọn ngẫu nhiên hoặc theo thứ tự dữ liệu trả về |
| Văn bản mang mã gần giống nhưng của cơ sở `XY` | Không dùng cho sinh viên MH | Dùng chỉ vì có tiêu đề “quy chế tín chỉ” |
| Tạo `HV-K25-v2` nhưng chưa đến ngày hiệu lực | Không dùng v2 cho sự kiện trước mốc đó | Dùng phiên bản có số lớn nhất |
| Văn bản mới có hiệu lực nhưng không thay đổi nhánh K24 theo điều khoản chuyển tiếp | Giữ ràng buộc K24 đã phê duyệt | Chuyển tất cả sinh viên sang quy chế mới |
| Tra lại quyết định đăng ký đã xác nhận của A24 | Hiển thị chính sách và dữ kiện tại lúc ra quyết định | Tính lại bằng cấu hình hiện tại rồi trình bày như kết quả cũ |
| Điểm mới được sửa sau quyết định đăng ký | Ghi nhận tác động cần rà soát theo D06 | Xóa đăng ký và lý do cũ mà không có quyết định |

Phân biệt **tra lại quyết định lịch sử** với **đánh giá một yêu cầu mới**. Cái đầu cần tái hiện cơ sở ra quyết định cũ. Cái sau sử dụng chính sách và dữ kiện có hiệu lực cho sự kiện mới, cùng những ràng buộc chuyển tiếp phù hợp. Không dùng cơ chế lưu ảnh chụp cũ để bỏ qua việc kiểm tra lại khi nhận suất ở ca 05.

## 7. Cách tổ chức buổi nghiệm thu với phòng đào tạo

### 7.1. Trước khi chạy

Người phụ trách học vụ xác nhận bộ điều khoản, chương trình từng khóa, danh mục ánh xạ và trường hợp chuyển tiếp. Người phụ trách điểm, đăng ký và xét tốt nghiệp xác nhận các đầu ra trong phạm vi của mình. Nếu một điều khoản như “lấy điểm cao nhất” chưa rõ áp dụng trên lần thi hay lần đăng ký, phải làm rõ trước khi dùng làm kết quả chuẩn.

Chuẩn bị hai bộ hồ sơ tương đương và một lớp chung cho ca tranh suất. Khóa dữ liệu thử theo từng ca; tránh dùng những hồ sơ đã bị thay đổi bởi các lần chạy trước. Việc thử gần đồng thời phải ghi lại thứ tự tiếp nhận thay vì dựa vào thứ tự người kiểm thử bấm nút.

### 7.2. Trong khi chạy

Mỗi ca cần xem cả màn hình lẫn kết quả nghiệp vụ phía sau:

- Trạng thái lần đăng ký và số tín chỉ thực sự được tính tải.
- Sức chứa còn lại và suất đang được giữ bởi lời mời.
- Yêu cầu chương trình đã hoặc chưa hoàn thành từ công nhận tín chỉ.
- Điểm nguồn, kết quả đại diện và tổng hợp sau học lại hoặc phúc khảo.
- Mã chính sách, điều khoản và lý do được trả cho sinh viên, cán bộ học vụ.

Một màn hình thông báo thành công trong khi lần đăng ký chưa xác nhận là sai. Một lần đăng ký đã xác nhận nhưng thông báo lỗi khiến người học gửi lại cũng cần xử lý; ca gửi lại phải chứng minh không tạo bản ghi trùng hoặc chiếm thêm suất.

### 7.3. Tiêu chí chấp nhận

Chỉ coi bộ ca đã đạt khi:

1. Các đầu ra khác nhau giữa K24 và K25 đúng theo những điều khoản đã nêu, có bằng chứng truy vết.
2. Các quy tắc dùng chung không bị vô hiệu hóa bởi nhánh quy chế của khóa.
3. Ca thời gian thử được cả trước hạn và đúng hạn; ca điểm thử được cả dưới ngưỡng và đúng ngưỡng.
4. Không vượt sức chứa, không cộng trùng tín chỉ, không tạo trùng lần đăng ký và không mất lịch sử lần học/lần thi.
5. Những quyết định bị chặn không để lại trạng thái thành công hoặc tác động tài chính như một đăng ký đã xác nhận.
6. Các ca thiếu hoặc xung đột chính sách không được xử lý bằng cách ngầm chọn phiên bản khác.
7. Người có thẩm quyền học vụ của MH đã đối chiếu kết quả với đúng bộ văn bản giả định hoặc bộ văn bản thật được thay thế khi triển khai.

Nếu chỉ ca 01 đạt nhưng ca 07 sai do toàn hệ thống luôn lấy điểm cao nhất, chưa thể nghiệm thu tính đúng theo hai khóa. Ngược lại, việc hai khóa cùng bị chặn ở ca 03 là bằng chứng đúng của một quy tắc chung, không phải lỗi thiếu phân nhánh.

## Sản phẩm mẫu: Biên bản đối chiếu tải đăng ký đầu-cuối

Đây là **mẫu kết quả mong đợi**, không phải báo cáo một lần chạy hệ thống thật. Dùng nhánh độc lập của ca 01: thời điểm `2026-08-20T09:00:00+07:00`, hồ sơ A24/B25 đúng bảng 3.2, mỗi người có 15 tín chỉ xác nhận, chưa có DB201, đủ tiên quyết và không trùng lịch. Lớp chung `DB201-HK1-2026-01` có sức chứa 40, đang có 38 đăng ký xác nhận và không có suất giữ bởi lời mời. DB201 là học phần 3 tín chỉ thuộc chương trình của cả hai; không có ngoại lệ vượt tải.

### Đầu ra biên bản hoàn chỉnh

| Trường bằng chứng | Nhánh A24 | Nhánh B25 |
|---|---|---|
| Mã ca / phiên bản dữ liệu thử | `NT-TWO-COHORT-01 / FIX-v1` | `NT-TWO-COHORT-01 / FIX-v1` |
| Mã yêu cầu riêng | `REQ-A24-DB-001` | `REQ-B25-DB-001` |
| Cơ sở / khóa / chương trình | `MH / K24 / CT-CNTT-K24-v1` | `MH / K25 / CT-CNTT-K25-v1` |
| Bộ chính sách áp dụng | `HV-K24-v1/R01` và `DK-HK1-2026-v1/D01–D03` | `HV-K25-v1/R01` và `DK-HK1-2026-v1/D01–D03` |
| Kiểm tra tải | 15 + 3 = 18 ≤ 18 | 15 + 3 = 18 > 16 |
| Quyết định / lý do | Xác nhận; đạt trần cho phép | Từ chối; vượt trần 16 tín chỉ |
| Lần đăng ký sau xử lý | Tạo đúng một lần `REG-A24-DB-001`, `CONFIRMED` | Không tạo lần đăng ký `CONFIRMED`; giữ lịch sử yêu cầu bị từ chối |
| Tải sau xử lý | 18 | 15 |
| Dữ liệu phải giữ | Các lần đăng ký cũ không đổi | Các lần đăng ký cũ không đổi; không vào hàng chờ vì chưa đủ điều kiện học vụ |
| Tác động học phí | Chỉ chuyển đăng ký đã xác nhận sang quy trình học phí theo phạm vi tích hợp đã phê duyệt; không tự đặt số tiền trong biên bản này | Không phát sinh khoản học phí như đăng ký thành công |

Trình tự: nhận và lưu hai mã yêu cầu → xác định hồ sơ áp dụng → kiểm tra tải và các điều kiện khác → ghi quyết định → đối chiếu dữ liệu sau xử lý. Có thể xử lý A24 trước rồi B25: số xác nhận của lớp tăng từ 38 lên 39 và giữ 39 sau yêu cầu B25. Gửi lại `REQ-A24-DB-001` phải trả về cùng quyết định và cùng mã lần đăng ký; tải vẫn 18, số xác nhận vẫn 39.

### Tiêu chí Given–When–Then dùng để ký đối chiếu

| Mã | Given: dữ kiện đã chốt | When: sự kiện | Then: kết quả kiểm chứng được |
|---|---|---|---|
| `M01` | A24 thuộc K24, có 15 tín chỉ; các điều kiện khác đạt | Nhận `REQ-A24-DB-001` | Xác nhận đúng một lần; tải bằng 18; lưu `HV-K24-v1/R01` |
| `M02` | B25 thuộc K25, cùng tải 15 và cùng DB201 | Nhận `REQ-B25-DB-001` | Từ chối do vượt tải; tải vẫn 15; lưu `HV-K25-v1/R01`; không giữ suất |
| `M03` | A24 đã được xác nhận theo M01 | Gửi lại cùng mã yêu cầu | Trả lại kết quả cũ; không tạo thêm lần đăng ký, suất hoặc tác động học phí lặp |
| `M04` | Nhánh độc lập: thiếu hồ sơ gán chương trình A24 | Nhận yêu cầu mới của A24 | Dừng vì thiếu ngữ cảnh; không dùng chương trình K25 thay thế và không xác nhận |

**Phân tích thiết kế:**

1. Giữ tải và học phần giống nhau nhưng lưu chương trình/chính sách riêng để chứng minh chênh lệch đến từ R01, không phải từ dữ liệu thử khác nhau.
2. Ghi đồng thời quyết định và trạng thái sau xử lý để tránh “từ chối trên màn hình nhưng vẫn chiếm suất”. Yêu cầu bị từ chối vẫn có lịch sử riêng, không bị đánh đồng với lần đăng ký đã xác nhận.
3. Tách mã yêu cầu khỏi mã lần đăng ký để đối chiếu việc gửi lại mà không tạo tác động lặp. Một mã học phần DB201 không đủ nhận diện giao dịch của từng người.
4. M04 kiểm tra biên thiếu ngữ cảnh: dừng để xử lý cấu hình tốt hơn tự chọn bộ quy chế gần giống. Mẫu này chưa thay thế ca tranh suất cuối vì B25 vốn không đủ tải; muốn kiểm chứng cạnh tranh phải chạy ca 04 với hai người đều đủ điều kiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cả hai khóa dùng bản quy chế có số phiên bản lớn nhất | Bỏ qua phạm vi và chuyển tiếp; A24 có thể bị từ chối sai ở tải 18 | Sai: chọn “mới nhất”. Đúng: tra `MH + chương trình được gán + thời điểm sự kiện + chuyển tiếp`, lưu mã điều khoản; thiếu hoặc xung đột thì dừng |
| Đổi cả điểm và tải khi so hai khóa | Không xác định được kết quả khác nhau do quy chế hay do hồ sơ | Dùng hai bộ dữ kiện quyết định tương đương như ca 01; phục hồi dữ liệu theo từng ca, chỉ đổi ngữ cảnh áp dụng cần đối chiếu |
| Dựng hai lớp riêng để thử một suất cuối | Không có tài nguyên chung nên cả hai thành công vẫn không kiểm chứng sức chứa | Dùng đúng một mã lớp, 39/40 suất và hai người đủ điều kiện; đối chiếu tổng cuối bằng 40 cùng thứ tự tiếp nhận và các mã yêu cầu |
| Đưa B25 vượt tải vào hàng chờ hoặc xác nhận ngay khi được mời | Coi hàng chờ là miễn điều kiện; dữ kiện đã thay đổi từ lúc xếp hàng | Tách `WAITING`, `OFFERED`, `CONFIRMED`; kiểm tra lại tải/tiên quyết/lịch lúc nhận suất và kết thúc lời mời không còn hợp lệ như ca 05 |
| Đúng hạn cuối vẫn nhận phúc khảo vì chỉ so ngày trên màn hình | Làm mất quy ước `[từ, đến)` và múi giờ, tiếp nhận sai hạn | Tính từ thời điểm công bố có thẩm quyền; nhận khi thời điểm hệ thống nhận nhỏ hơn hạn cuối, thử cả trước hạn một giây và đúng hạn |
| Sửa kết quả gốc hoặc tạo lần học mới sau phúc khảo | Nhầm lần thi với lần đăng ký; mất dấu điểm gốc và tính sai kết quả đại diện | Phúc khảo tham chiếu lần thi cụ thể, giữ phiên bản công bố cũ; tổng hợp lại đúng lần đăng ký rồi áp dụng R04 theo từng khóa, không ghi đè lịch sử |
| Thấy tổng 120 tín chỉ là cho tốt nghiệp | Bỏ qua ánh xạ yêu cầu, minh chứng và thẩm quyền; B25 có thể được tính PR101 sai | Đối chiếu yêu cầu của `CT-CNTT-K25-v1` và `HV-K25-v1/R06`, chỉ ghi hoàn thành PR101 khi đủ minh chứng đã duyệt; tách đủ điều kiện học tập khỏi quyết định tốt nghiệp |

## Bài thực hành

Các bài độc lập, dùng bộ quy tắc giả định của MH; không cộng dồn thay đổi giữa các bài. Nộp bảng kết quả và lý do theo điều khoản, không chỉ thông báo thành công/thất bại.

### Bài 1. Chọn đúng bộ chính sách

**Đầu vào:** Hai hồ sơ ở bảng 3.2 xử lý yêu cầu đăng ký lúc `2026-08-20T09:00:00+07:00`. Ngoài các chính sách trong bài, kho có `HV-K25-v2` của MH chỉ hiệu lực từ `2026-09-01T00:00:00+07:00`, không hồi tố; một văn bản `HV-K24-v1` cùng tên nhưng thuộc cơ sở `XY`. Điều khoản chuyển tiếp K24 không đổi.

**Đầu ra:** Lập hai dòng ghi cơ sở, chương trình, chính sách học vụ và chính sách vận hành dùng cho A24/B25. Giải thích vì sao loại từng văn bản gây nhiễu; nêu hành vi nếu hồ sơ chương trình của A24 bị thiếu, không tự gán bù.

### Bài 2. Tải đạt trần nhưng trùng lịch

**Đầu vào:** A24 có 15 tín chỉ, B25 có 13 tín chỉ đang xác nhận, cùng muốn thêm DB201 3 tín chỉ; tiên quyết và mọi điều kiện khác đạt, lớp còn ít nhất hai chỗ. Mỗi người đã có một buổi bắt buộc ngày `2026-09-15` từ 09:00 đến 10:30. DB201 có buổi bắt buộc cùng cơ sở và cùng ngày từ 10:00 đến 11:30. Biến thể độc lập chỉ đổi DB201 sang 10:30–12:00; phục hồi tải ban đầu trước biến thể.

**Đầu ra:** Lập bảng 4 kết quả cho hai người ở hai nhánh: tải dự kiến, quyết định, tải lưu sau xử lý và mã điều khoản. Giải thích tại sao đạt trần không miễn kiểm tra lịch và tại sao chạm mốc 10:30 không phải giao khoảng.

### Bài 3. Nhận suất từ hàng chờ có người đăng ký xen vào

**Đầu vào:** Một lớp DB201 có 39/40 đăng ký xác nhận. A24/B25 trước đây đều đủ điều kiện vào hàng chờ ở tải 9; B25 số 101, A24 số 102. Nay tải mỗi người là 15 vì đã thêm 6 tín chỉ hợp lệ ở các lớp khác, không trùng lịch. B25 có lời mời gửi `2026-08-21T09:00:00+07:00`, chấp nhận lúc 10:00 cùng ngày. Sau khi xử lý B25, A24 được mời lúc 10:01, chấp nhận lúc 11:00. Người C đủ điều kiện, không nằm trong hàng chờ, yêu cầu đăng ký trực tiếp lúc 10:30. Các điều kiện khác không đổi; mỗi sự kiện có mã yêu cầu riêng.

**Đầu ra:** Lập dòng thời gian gồm trạng thái lời mời, số xác nhận và số suất đang giữ sau từng sự kiện. Nêu kết quả cho B25, C, A24 và tải cuối của A24/B25; kiểm tra gửi lại cùng mã chấp nhận thành công của A24 không chiếm thêm suất. Không tự giả định quyền chen hàng cho C.

### Bài 4. Phúc khảo và chọn lại điểm đại diện

**Đầu vào:** Mỗi người có hai lần đăng ký MA101 hợp lệ đã hoàn tất, mỗi lần gắn đúng lần thi của mình: lần đầu điểm 5,0, lần sau điểm 4,0; quyền học lại đã xác minh. Kết quả lần sau công bố `2026-12-01T10:00:00+07:00`; mỗi người gửi phúc khảo lần thi của lần đăng ký sau vào `2026-12-05T10:00:00+07:00`. Ngày 10/12, quyết định phúc khảo đúng thẩm quyền sửa điểm lần sau thành 4,5; điểm lần đầu vẫn 5,0. Phúc khảo không đổi thứ tự hoàn tất hai lần đăng ký. MA101 có 3 tín chỉ; ngoài MA101, mỗi người có 9 tín chỉ đã đạt với tổng tích điểm × tín chỉ bằng 63. Chỉ tính trung bình thang 10 theo công thức của ca 07 và giữ kết quả chính xác, chưa làm tròn.

**Đầu ra:** Xác định tiếp nhận trong hạn của từng khóa, điểm đại diện và lần đăng ký nguồn sau quyết định, trung bình mới và số tín chỉ MA101 được cộng. Liệt kê dữ liệu lịch sử phải giữ và cách xử lý nếu phát hiện quyết định đã ban hành chịu tác động; không tự xóa quyết định cũ.

<details>
<summary>Đáp án gợi ý 4 bài thực hành</summary>

1. **Bài 1:** A24 dùng `MH / CT-CNTT-K24-v1 / HV-K24-v1 / DK-HK1-2026-v1`; B25 dùng `MH / CT-CNTT-K25-v1 / HV-K25-v1 / DK-HK1-2026-v1`. V2 chưa hiệu lực tại sự kiện nên bị loại; văn bản XY sai cơ sở dù trùng tên; K24 giữ nhánh chuyển tiếp đã phê duyệt. Thiếu chương trình A24 thì dừng quyết định để bổ sung ngữ cảnh, không dùng chương trình B25. Các lựa chọn này dựa trên phạm vi và hiệu lực, không dựa vào số phiên bản.

2. **Bài 2:**

   | Nhánh | A24 | B25 |
   |---|---|---|
   | DB201 10:00–11:30 | Dự kiến 18 ≤ 18 nhưng từ chối D02; tải lưu 15 | Dự kiến 16 ≤ 16 nhưng từ chối D02; tải lưu 13 |
   | DB201 10:30–12:00 | Xác nhận, tải lưu 18 theo R01/D01; không giao lịch D02 | Xác nhận, tải lưu 16 theo R01/D01; không giao lịch D02 |

   Nhánh đầu giao nhau 10:00–10:30; mọi điều kiện phải đồng thời đạt. Nhánh sau chạm đầu/cuối nhưng không có thời gian chung theo khoảng nửa mở; không tự thêm thời gian di chuyển vì cùng cơ sở và bộ đề không quy định đệm.

3. **Bài 3:** Sau lời mời 09:00, lớp có 39 xác nhận + 1 suất giữ cho B25. Lúc 10:00, B25 vượt tải vì 15 + 3 > 16: lời mời thành `INELIGIBLE`, còn 39 + 0, tải B25 vẫn 15. Lúc 10:01, mời A24 thì có 39 + 1; hạn của lời mời mới là 22:01 cùng ngày. C lúc 10:30 không được xác nhận vì suất đang giữ, không được chen vào lời mời A24. Lúc 11:00, A24 đạt 15 + 3 = 18 và còn hạn: lời mời chuyển `CONFIRMED`, lớp 40 + 0, tải A24 bằng 18. Gửi lại cùng mã trả lại đúng lần đăng ký đó; không tăng lên 41 hay cộng tải A24 thành 21. Lịch sử số tiếp nhận 101 của B25 vẫn được giữ.

4. **Bài 4:** Hai yêu cầu đến sau 96 giờ, trước cả hạn K24 là 08/12 lúc 10:00 và K25 là 06/12 lúc 10:00, nên đều được tiếp nhận. Quyết định sửa lần sau làm điểm của đúng lần đăng ký đó thành 4,5; A24 vẫn chọn 5,0 từ lần đầu theo điểm cao nhất, B25 chọn 4,5 từ lần sau hoàn tất mới nhất. Trung bình A24 là `(63 + 5 × 3) / 12 = 6,50`; B25 là `(63 + 4,5 × 3) / 12 = 6,375`, chưa làm tròn. Mỗi người chỉ cộng 3 tín chỉ MA101 vì kết quả đại diện của cả hai vẫn đạt. Giữ hai lần đăng ký, các lần thi, bản công bố 4,0 của lần sau, quyết định phúc khảo và bản công bố sau sửa; lưu phiên bản tổng hợp mới cùng nguồn. Nếu có tác động đến quyết định đã ban hành, lập hồ sơ rà soát theo D06 và thẩm quyền, không âm thầm hủy hay viết lại lịch sử.

</details>

## Câu hỏi tự kiểm tra

### Đề bài

Dùng nguyên bộ chính sách giả định trong bài, xem mỗi câu là một nhánh độc lập:

1. A24 có 16 tín chỉ, B25 có 14 tín chỉ. Mỗi người thêm học phần 2 tín chỉ; mọi điều kiện khác đều đạt. Ai được đăng ký?
2. B25 đã có kết quả công nhận PR101 và ánh xạ đúng chương trình, nhưng minh chứng thực hành vừa bị từ chối. Lớp DB201 còn 10 chỗ. Có nên cho B25 vào hàng chờ không?
3. A24 và B25 đều có hai lần đăng ký đã hoàn tất của một học phần: lần đầu 4,0; lần sau 5,5. Điểm nào được chọn cho từng người? Hai kết quả giống nhau có chứng minh hệ thống chọn đúng chính sách không?
4. B25 có lời mời nhận suất gửi lúc `2026-08-21T09:00:00+07:00`, yêu cầu chấp nhận được hệ thống nhận lúc `2026-08-21T21:00:00+07:00`. B25 vẫn đủ tải. Có được xác nhận từ lời mời đó không?
5. Một yêu cầu phúc khảo được nhận lúc `2026-12-06T09:59:59+07:00`, với thời điểm công bố như ca 08. Kết quả tiếp nhận của hai khóa là gì?
6. Ở ca 09, cán bộ chỉ nhìn thấy tổng 120 tín chỉ gồm cả tín chỉ ngoài trường, rồi tự chuyển B25 sang “đủ điều kiện học tập”. Còn thiếu phép kiểm tra nào?
7. Vì sao hồ sơ phúc khảo chỉ ghi mã học phần DB201 chưa đủ để xác định kết quả cần xem xét, và vì sao không tự tạo lần đăng ký mới?

<details>
<summary>Đáp án gợi ý 7 câu hỏi tự kiểm tra</summary>

1. Cả hai được đăng ký: A24 đạt đúng 18, B25 đạt đúng 16. Đây là phép thử dấu bằng ở trần tải.
2. Không. B25 thiếu điều kiện tiên quyết theo nhánh đang áp dụng; hàng chờ không phải cơ chế vượt qua việc thiếu điều kiện học vụ.
3. Cả hai chọn 5,5, nhưng vì lý do khác nhau: cao nhất đối với A24, mới nhất đối với B25. Chỉ ca này không phân biệt được hai cách triển khai; cần ca điểm lần sau thấp hơn như ca 07.
4. Không. Lời mời hết hạn ở đúng thời điểm đó. Đủ tải không kéo dài hiệu lực lời mời.
5. Cả hai được tiếp nhận: yêu cầu đến trước hạn 120 giờ của B25 một giây và trước hạn 168 giờ của A24. Chưa có kết luận về thay đổi điểm.
6. Phải kiểm tra kết quả công nhận đã đáp ứng yêu cầu PR101 của chương trình K25 chưa, gồm minh chứng thực hành đã được duyệt và ràng buộc không cộng trùng. Trong dữ kiện ca 09, yêu cầu đó chưa hoàn thành.
7. Cùng DB201 có thể có nhiều lớp, nhiều lần đăng ký và nhiều lần thi. Hồ sơ phải chỉ ra lần thi/bài thi hoặc thành phần điểm cùng phiên bản công bố liên quan; phúc khảo là xem xét lại kết quả đã có, không phải học lại nên không tạo lần đăng ký mới hay cộng thêm tín chỉ.

</details>

## Checklist nghiệm thu

- [ ] Hai hồ sơ ghi đúng MH, khóa, chương trình được gán và quyết định chuyển tiếp, không suy từ lớp hành chính.
- [ ] Từng sự kiện chỉ ra chính sách học vụ và vận hành đúng phạm vi, phiên bản, thời gian hiệu lực; ca thiếu/xung đột đều dừng rõ lý do.
- [ ] Dữ liệu đầu vào tương đương theo từng ca và được phục hồi giữa các nhánh độc lập; chỉ khác các thuộc tính có chủ đích.
- [ ] Học phần, lớp, kỳ, lần đăng ký, lần thi và kết quả công nhận có định danh đúng đối tượng, không ghi đè lịch sử.
- [ ] Tải ở đúng trần và vượt trần cho cả hai khóa cho kết quả đúng; yêu cầu bị từ chối không đổi tải hay phát sinh học phí như đăng ký thành công.
- [ ] Tiên quyết kiểm tra theo chương trình từng khóa, trạng thái minh chứng và ánh xạ PR101; thử lại sau phê duyệt bằng yêu cầu mới.
- [ ] Lịch giao nhau bị chặn, lịch chạm đầu/cuối được phân biệt theo khoảng nửa mở trong đúng múi giờ và cơ sở.
- [ ] Ca tranh suất dùng một lớp chung; xác nhận cộng suất đang giữ không vượt sức chứa; gửi lại yêu cầu không tạo tác động lặp.
- [ ] Khi nhận suất, kiểm tra lại điều kiện và hạn lời mời; người khác không lấy suất đang giữ; lời mời hết hạn không được hồi sinh.
- [ ] Học lại và phúc khảo chọn đúng kết quả nguồn theo R03–R05, thử trước/đúng ngưỡng và trước/đúng hạn, giữ lịch sử công bố và quyết định.
- [ ] Công nhận tín chỉ đáp ứng đúng yêu cầu chương trình, không cộng trùng; tách kết luận đủ điều kiện học tập khỏi quyết định tốt nghiệp.
- [ ] Biên bản lưu cả mong đợi, thực tế, điều khoản, trạng thái trước/sau và bằng chứng; người có thẩm quyền đào tạo xác nhận phạm vi đã nghiệm thu.

## Kết luận

Giá trị của nghiệm thu hai khóa không nằm ở số lượng ảnh chụp hay số lượt chạy, mà ở khả năng giải thích cùng một dữ kiện theo hai ngữ cảnh học vụ đã được phê duyệt. Mỗi quyết định phải trả lời được: **cơ sở nào, sinh viên thuộc chương trình nào, dùng phiên bản chính sách nào, tại sự kiện nào, dựa trên bằng chứng nào và đã thay đổi những gì**.

Khi các câu trả lời đó rõ ràng, có thể kiểm chứng cả khác biệt hợp lệ giữa các khóa lẫn những bất biến dùng chung như sức chứa, tính duy nhất của đăng ký, lịch sử điểm và tín chỉ không bị cộng trùng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khung và khái niệm, **không phải nguồn của các ngưỡng giả định R01–R06/D01–D06**. Khi nghiệm thu tại trường thật, bổ sung bộ văn bản do chính cơ sở đó phê duyệt, phiên bản áp dụng cho từng khóa và các văn bản sửa đổi/chuyển tiếp có liên quan; không coi bài này là kết luận về hiệu lực pháp lý hiện tại.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT: Ban hành Quy chế đào tạo trình độ đại học.** Tra khung quy chế đào tạo và đối chiếu văn bản học vụ của cơ sở trước khi lập bộ kết quả chuẩn cho từng khóa. Nguồn chính thức: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT: Quy định về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra khung chương trình để xác định bộ yêu cầu được ban hành cần đưa vào hồ sơ chương trình của từng khóa, thay vì chỉ đối chiếu tổng tín chỉ. Nguồn chính thức: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203478&pageid=27160).
3. **European Commission, ECTS Users’ Guide 2015, mục 4 về mobility and credit recognition.** Tra cách đối chiếu kết quả học tập đã được đánh giá với yêu cầu chương trình tiếp nhận và ghi nhận tín chỉ; dùng tham khảo khái niệm cho ca 02/09, không áp dụng nguyên số tín chỉ ECTS thành quy định của MH. Nguồn chính thức: [Publications Office of the European Union](https://op.europa.eu/en/publication-detail/-/publication/da7467e6-8450-11e5-b8b7-01aa75ed71a1).
