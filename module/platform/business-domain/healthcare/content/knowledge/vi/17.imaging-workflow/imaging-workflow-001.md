# Liên kết chỉ định hình ảnh với lịch thực hiện và danh sách công việc

> **Trọng tâm bài học:** Nối đúng chỉ định, lịch dịch vụ và công việc bằng định danh có nguồn, phạm vi và phiên bản, để từng bên biết mình đang nhận trách nhiệm nào. **Nguyên tắc cốt lõi:** Giữ chỗ, chấp nhận công việc, xác nhận hoạt động, phát hành báo cáo và thu tiền là các bằng chứng riêng; đổi lịch hoặc nhận lại thông điệp không tự tạo thêm dịch vụ, quyền hay nghĩa vụ phí.

## Mục tiêu học tập

- Phân biệt chỉ định, lịch hẹn tiếp nhận, lịch dịch vụ, công việc, dòng danh sách và bản ghi đầu ra.
- Lập chuỗi tham chiếu có nguồn cấp mã, phiên bản và căn cứ xác nhận giữa các đối tượng.
- Chỉ ra ai giữ trách nhiệm trong lúc chưa xếp lịch, đang giữ chỗ, chờ nhận việc hoặc đang đổi lịch.
- Đặc tả gửi lặp, phản hồi cũ, lịch trùng, nghi hồ sơ trùng, hủy và bản đầu ra đính chính mà không làm mất lịch sử.
- Đối chiếu số lượng yêu cầu và nghĩa vụ tài chính riêng với số dòng màn hình, lần gửi hoặc phiên bản kết quả.

## 1. Phạm vi: nối đúng yêu cầu, thời gian và trách nhiệm

Trong luồng hình ảnh của một cơ sở y tế, một yêu cầu dịch vụ đã được xác nhận có thể xuất hiện trên hệ thống quản lý lượt, màn hình xếp lịch và danh sách công việc của đơn vị tiếp nhận. Ba màn hình không nhất thiết cùng dùng một mã, cùng cập nhật một lúc hoặc cùng có quyền kết luận một việc đã hoàn thành. Nếu chỉ nối bằng tên người bệnh và ngày hẹn, phần mềm dễ hiển thị bản lịch cũ, giao việc hai lần hoặc gắn đầu ra vào nhầm yêu cầu.

Bài thuộc `BUSINESS_DOMAIN_HEALTHCARE`, vận dụng nền tảng BA đã có trong `BUSINESS_ANALYSIS` vào chuỗi hồ sơ → lịch hẹn → lượt → chỉ định → lịch dịch vụ → công việc → bản ghi đầu ra và viện phí/bảo hiểm. Trọng tâm là **định danh, phạm vi, phiên bản, chủ việc, giữ chỗ, quyền và khả năng đối soát**; không trình bày lại phương pháp BA tổng quát.

> **Ranh giới bắt buộc:** Mọi người, tổ chức, mã, giờ, số tiền, giá dịch vụ và quy tắc trong bài đều giả lập. Các dịch vụ A/B chỉ là mã trừu tượng. Quyết định chuyên môn được xem là đầu vào đã do người có thẩm quyền cung cấp; bài không hướng dẫn lựa chọn chỉ định theo triệu chứng, vận hành thiết bị, thông số, thủ thuật, diễn giải ảnh, chẩn đoán hay điều trị. Xác nhận hoạt động trong ví dụ chỉ là dữ kiện từ nguồn được phép, không phải hướng dẫn tạo ra hoạt động thực tế. Không dùng dữ liệu học tập để liên hệ, đặt lịch hoặc xử lý hồ sơ thật.

## 2. Một chuỗi hiển thị nhưng nhiều đối tượng độc lập

### 2.1. Những câu hỏi không thể trả lời bằng một mã duy nhất

| Đối tượng | Câu hỏi nó trả lời | Mã giả lập | Điều không thể suy ra từ nó |
|---|---|---|---|
| Chủ thể và hồ sơ đại diện | Bản ghi đang nói đến người quy ước nào? | `SUB-I01`, `HS-I01` | Hai hồ sơ trùng tên chưa chắc là cùng chủ thể |
| Lịch hẹn tiếp nhận | Người dùng đã được bố trí đến cơ sở vào mốc nào? | `LH-TN-I01` | Không bảo đảm mọi dịch vụ trong lượt đã có lịch riêng |
| Lượt phục vụ | Ngữ cảnh tiếp nhận nào đang quản lý yêu cầu? | `LK-I01` | Lượt kết thúc không chứng minh đã trả kết quả hoặc tất toán |
| Chỉ định dịch vụ | Yêu cầu nào đã được vai trò có quyền xác lập? | `CD-I-A`, `CD-I-B` | Có chỉ định không có nghĩa đã giữ được chỗ |
| Lịch dịch vụ | Khoảng thời gian và bộ nguồn lực hành chính nào được cam kết? | `LICH-I-A` | Lịch được xác nhận chưa phải bằng chứng dịch vụ đã thực hiện |
| Công việc điều phối | Đơn vị nào phải tiếp nhận và theo dõi phạm vi nào? | `CV-I-A` | Việc đã gửi không phải bên nhận đã chấp nhận trách nhiệm |
| Dòng danh sách công việc | Người có quyền đang nhìn thấy phiên bản nào của việc? | `WL-I-A` | Một dòng hiển thị không tự cấp quyền bắt đầu công việc |
| Bản ghi đầu ra hình ảnh | Nguồn đầu ra nào đã được khai báo cho hoạt động đã xác nhận? | `OUT-I-A` | Có metadata đầu ra chưa đồng nghĩa đã có bản báo cáo được phát hành |
| Bản báo cáo kết quả | Bản nào được vai trò có quyền phát hành, bản nào đã thay thế? | `BC-I-A/v1`, `BC-I-A/v2` | Hai phiên bản không có nghĩa hai lần cung cấp dịch vụ |
| Dòng phí và tiền | Nghĩa vụ của bên nào và giao dịch nào đã xảy ra? | `PHI-I-A`, `THU-I01` | Đã thu tiền không chứng minh lịch, việc hoặc đầu ra đã hoàn thành |

Tên “danh sách công việc” trong bài là khái niệm sản phẩm ở mức nghiệp vụ: danh sách các việc được lọc cho người dùng hoặc đơn vị. Không coi mọi dòng trong danh sách ấy là một loại đối tượng kỹ thuật của cùng một chuẩn, và không dùng bài này làm cấu hình thiết bị.

### 2.2. Cùng người bệnh không đồng nghĩa cùng yêu cầu

Một lượt có thể có hai chỉ định độc lập A/B; hai chỉ định có thể được xếp khác thời gian. Cũng có thể một chỉ định cần nhiều công việc hành chính. Những quan hệ đó do chính sách cơ sở và phạm vi được phê duyệt quyết định, không được suy ra từ việc các dòng nằm cạnh nhau trên màn hình.

Với ca chính của bài, quy ước rõ: mỗi chỉ định có một lịch dịch vụ hiện hành và một công việc điều phối hiện hành; mọi lần đổi chỉ cập nhật phiên bản, không tự tạo nhu cầu dịch vụ mới. Đây là giả định để kiểm thử, không phải quy tắc chung cho mọi loại dịch vụ hình ảnh.

### 2.3. Tách ba góc nhìn hệ thống

Có thể dùng các tên HIS, RIS và kho đầu ra như nhãn cho ba vùng trách nhiệm:

- **Vùng quản lý yêu cầu/lượt:** sở hữu định danh hồ sơ, ngữ cảnh lượt và chỉ định đã được xác nhận.
- **Vùng điều phối hình ảnh:** quản lý lịch dịch vụ, công việc, chấp nhận trách nhiệm và danh sách theo vai trò.
- **Vùng quản lý đầu ra:** cung cấp bản ghi đầu ra và báo cáo với mã nguồn, phiên bản, trạng thái phát hành.

Một phần mềm có thể đảm nhiệm nhiều vùng; cũng có cơ sở chia nhiều sản phẩm cho một vùng. BA cần ghi **ai sở hữu dữ kiện nào**, không chỉ ghi tên hệ thống. Bài không yêu cầu triển khai hay kết nối hệ thống thật.

## 3. Hợp đồng định danh trước khi thiết kế màn hình

### 3.1. Mã phải đi cùng nơi cấp và loại đối tượng

Chuỗi `I-001` đứng một mình không đủ làm khóa đối soát. Hai cơ sở hoặc hai loại bản ghi có thể cùng dùng chuỗi đó. Một khóa nghiệp vụ nên làm rõ ít nhất:

| Thành phần | Ví dụ giả lập | Tại sao cần |
|---|---|---|
| Phạm vi tổ chức | `CS-I-DEMO` | Tránh ghép mã từ cơ sở khác |
| Nguồn cấp mã | `HIS-DEMO`, `COORD-DEMO` | Phân biệt mã gốc và mã được hệ thống nhận gán thêm |
| Loại đối tượng | `ORDER`, `APPOINTMENT`, `TASK`, `WORKLIST` | Không dùng mã lịch thay mã chỉ định |
| Giá trị mã | `CD-I-A` | Tra được đúng đối tượng trong nguồn |
| Phiên bản tham chiếu | `v1`, `v2` | Biết xác nhận đang áp dụng cho nội dung nào |
| Thời điểm hiệu lực/ghi nhận | Theo các trường riêng | Không lấy giờ nhận bản tin làm giờ sự kiện đã xảy ra |

Một mã tiếp nhận nội bộ của đơn vị hình ảnh, nếu có, cần có nguồn cấp và bảng liên kết tới chỉ định gốc. Không thay mã chỉ định gốc bằng mã ấy, không coi nó là mã người bệnh hoặc mã lịch. Việc đổi lịch không mặc nhiên cấp một chỉ định mới.

### 3.2. Bảng liên kết là đối tượng có lịch sử

| Liên kết | Dữ liệu phải giữ | Điều kiện để dùng làm hiện hành |
|---|---|---|
| Hồ sơ ↔ lượt | Mã hồ sơ nguồn, ánh xạ đã xác minh, mã lượt | Ánh xạ còn hiệu lực; không dựa trên nghi trùng chưa kết luận |
| Chỉ định ↔ lượt | Mã/phiên bản chỉ định, nguồn yêu cầu, lượt | Đúng chủ thể và phạm vi tổ chức đã được xác nhận |
| Chỉ định ↔ lịch dịch vụ | Phần việc được xếp, mã/phiên bản lịch, căn cứ | Không vượt phạm vi chỉ định hiện hành; chỗ còn hiệu lực |
| Chỉ định ↔ công việc | Phạm vi, đơn vị theo dõi, nguồn/phiên bản | Đúng bên nhận, đúng quyền và có chủ việc |
| Công việc ↔ dòng danh sách | Mã việc, phiên bản được chiếu, thời điểm làm mới | Dòng hiển thị chưa bị thay thế; hành động phải kiểm lại ở nguồn |
| Đầu ra ↔ chỉ định/hoạt động | Mã nguồn đầu ra, mã chỉ định, mã hoạt động đã xác nhận | Liên kết do nguồn có quyền xác nhận, không suy từ ngày hoặc tên |

Nếu một liên kết sai, cần sự kiện đính chính có người đề nghị, người duyệt, bản trước/sau và lý do. Không sửa trực tiếp lịch sử đầu ra để làm khớp báo cáo. Một quyết định xác nhận hai hồ sơ là trùng cũng không tự cho phép chuyển khoản thu, thay đổi chỉ định hoặc phát hành lại kết quả.

## 4. Mô hình liên kết và trách nhiệm tối thiểu

```mermaid
flowchart LR
    H["Hồ sơ và ánh xạ đã được xác minh"] --> E["Lượt phục vụ"]
    E --> O["Chỉ định có quyền và phiên bản"]
    O --> L["Lịch dịch vụ có hiệu lực"]
    L --> G["Giữ chỗ theo bộ nguồn lực"]
    O --> T["Công việc có chủ và phạm vi"]
    L --> T
    T --> W["Dòng danh sách theo quyền"]
    T --> X["Xác nhận hoạt động từ nguồn có thẩm quyền"]
    X --> I["Bản ghi đầu ra trừu tượng"]
    I --> R["Báo cáo và chuỗi phiên bản"]
    O --> F["Dòng phí và điều chỉnh"]
    F --> M["Nghĩa vụ từng bên và chứng từ tiền"]
```

Sơ đồ là đường truy vết nghiệp vụ, không phải trình tự vận hành chuyên môn. Mũi tên tới hoạt động không hướng dẫn bắt đầu hoặc thực hiện dịch vụ; nó chỉ cho biết bản ghi xác nhận phải tham chiếu đúng việc và yêu cầu. Không bắt buộc mọi cơ sở dùng quan hệ hoặc tên trạng thái giống sơ đồ.

### 4.1. Bản ghi liên kết cần giữ gì?

Một bản ghi quản trị cho ca học tập có thể bao gồm:

- Mã liên kết, phạm vi cơ sở, mã hồ sơ/lượt đã xác minh.
- Chỉ định gốc và phiên bản nội dung được phép xếp lịch.
- Lịch, phiên bản lịch, khoảng thời gian, mã bộ nguồn lực và trạng thái giữ chỗ.
- Công việc, phạm vi độc quyền, hàng đợi nhóm, người đang theo dõi.
- Mã/phiên bản dòng danh sách được chiếu cho bên nhận.
- Trạng thái chấp nhận trách nhiệm, người xác nhận, thời điểm nguồn và thời điểm ghi nhận.
- Mã tương quan của lần gửi, dấu nội dung để phát hiện cùng mã nhưng khác nội dung.
- Mã quyết định thay đổi, bản bị thay, lý do và việc đối soát còn mở.

Không gom toàn bộ dữ liệu nhạy cảm vào bản ghi này vì “để phòng khi cần”. Vai trò xếp lịch có thể chỉ cần mã, danh mục dịch vụ trừu tượng, trạng thái và đầu mối; nội dung báo cáo chuyên môn không phải đầu vào để họ tự đánh giá.

### 4.2. Phạm vi công việc phải đủ cụ thể

Nếu chỉ ghi “xử lý CD-I-A”, hai nhóm có thể nhận hai bản khác nhau rồi cùng nghĩ mình có quyền làm toàn bộ. Phạm vi nên chỉ ra mã chỉ định, phần được giao, đơn vị, phiên bản và loại trách nhiệm. “Theo dõi lịch”, “tiếp nhận công việc” và “quản lý đầu ra” là ba trách nhiệm khác nhau.

Nếu cần chia thành nhiều việc, phải xác định quan hệ cha–con và quy tắc tổng hợp. Không tự nhân số lượng tính phí theo số việc con. Ca chính không chia phần thực hiện; tình huống có phần đã làm được chuyển sang rà soát có thẩm quyền, không áp dụng tự động nhánh đổi lịch trước thực hiện.

## 5. Tách trạng thái chỉ định, lịch, việc và đầu ra

### 5.1. Các trục trả lời các câu hỏi riêng

| Trục | Trạng thái thiết kế minh họa | Bằng chứng mà trục ấy phản ánh |
|---|---|---|
| Chỉ định | Chờ xác nhận, có hiệu lực, hủy có căn cứ, nhập nhầm | Quyết định yêu cầu do đúng vai trò xác nhận |
| Lịch dịch vụ | Chưa xếp, giữ tạm, đã xác nhận, thay thế, đã hủy | Cam kết về thời gian và nguồn lực hành chính |
| Công việc | Chờ bên nhận, đã nhận, đang theo dõi, kết thúc, ngoại lệ | Trách nhiệm của một phạm vi công việc |
| Dòng danh sách | Chờ phát hành, hiện hành, cũ cần làm mới, thu hồi | Trạng thái bản chiếu dữ liệu cho vai trò |
| Hoạt động thực tế | Chưa có xác nhận, có xác nhận hợp lệ, cần đối soát | Dữ kiện từ nguồn chịu trách nhiệm; không do lịch suy ra |
| Đầu ra/báo cáo | Chưa có bản ghi, đã có metadata, phát hành, thay thế | Nguồn và phiên bản đầu ra do vai trò có thẩm quyền cung cấp |
| Tài chính | Chưa ghi phí, đã ghi nghĩa vụ, thu một phần, chờ hoàn, còn phải thu | Sổ phí, phân bổ và chứng từ đã được đối chiếu |

Các nhãn trên là thiết kế của ví dụ, **không phải bảng mã FHIR dùng nguyên xi**. Nếu tích hợp, nhóm triển khai cần ánh xạ riêng theo phiên bản chuẩn và khả năng hệ thống; không ép một cột trạng thái dùng cho cả bảy trục.

### 5.2. Bốn suy luận phải cấm trong đặc tả

1. **Lịch đã xác nhận → đã thực hiện:** sai; lịch chỉ nói đã có cam kết xếp lịch.
2. **Có dòng danh sách → đã nhận trách nhiệm:** sai; cần sự kiện chấp nhận theo đúng phạm vi.
3. **Công việc hoàn tất → báo cáo đã phát hành:** sai; tiêu chí hoàn tất của từng việc phải rõ.
4. **Có đầu ra → đã thu đủ:** sai; nghĩa vụ và tiền phải đối chiếu riêng từng bên.

Nếu hệ thống nguồn báo một trạng thái mâu thuẫn với trục khác, không tự san bằng tất cả. Tạo vụ việc đối soát, ghi nguồn nào nói điều gì ở phiên bản/thời điểm nào và ai xử lý tiếp.

## 6. Giữ chỗ và xác nhận lịch là hai cam kết khác nhau

### 6.1. Hợp đồng giữ chỗ

Một giữ chỗ hành chính cần xác định:

| Nội dung | Ví dụ | Điểm kiểm soát |
|---|---|---|
| Mục đích giữ | Cho `CD-I-A/v1` | Không dùng cùng giữ chỗ cho yêu cầu khác |
| Phạm vi | Bộ nguồn lực quy ước `RES-I-02`, 09:30–09:50 | Đây là khung học tập, không phải thời lượng chuyên môn |
| Người giữ | `DP-I-02`, vai trò điều phối | Có quyền trên nguồn lực/cơ sở ấy |
| Hiệu lực | Từ 09:02 đến trước 09:07 | Xác nhận ở 09:07 không được dùng giữ chỗ đã hết hạn |
| Trạng thái | Đang giữ, đã chuyển thành cam kết, giải phóng, hết hạn | Có dấu vết một lần chuyển và không chiếm chỗ hai lần |
| Phiên bản căn cứ | Chỉ định v1, đề nghị đổi lịch v2 | Thay phạm vi phải kiểm lại căn cứ |

Giờ và khoảng thời gian phải có múi giờ. Ca chính dùng ngày giả lập D, mọi giờ đều UTC+07:00 và các khoảng không kéo qua ngày. Không trộn giờ thiết bị, giờ hệ thống nhận và giờ hiệu lực thành một trường.

### 6.2. Kiểm tra lại tại điểm xác nhận

Màn hình từng thấy chỗ trống không bảo đảm hiện vẫn còn chỗ. Khi xác nhận, hệ thống phải kiểm lại phiên bản, quyền, hiệu lực giữ và công suất theo chính sách ca. Hai điều phối viên cùng nhìn một chỗ không được cùng nhận thông báo đã đặt thành công nếu ca chỉ cho một cam kết.

Bài chỉ nêu điều kiện nghiệm thu nghiệp vụ: một bên thắng hợp lệ, bên còn lại nhận trạng thái cần chọn lại; không mất chủ việc, không thu thêm hoặc tạo thêm chỉ định. Cách triển khai khóa/giao dịch thuộc thiết kế kỹ thuật riêng, không phải nội dung thao tác trên hệ thống thật của bài.

### 6.3. Chỗ cũ, chỗ mới và điểm chuyển hiệu lực

Đổi lịch cần hai câu trả lời riêng:

- Chỗ mới đã được giữ đủ căn cứ để cam kết chưa?
- Bên đang giữ lịch cũ đã ghi nhận việc thay thế và không còn phát hành bản công việc cũ như hiện hành chưa?

Trong ca học tập, giữ chỗ mới không đồng nghĩa hai lịch cùng có quyền thực hiện. Khi chưa hoàn tất điểm chuyển có kiểm soát, công việc có nhãn ngoại lệ và vẫn có đầu mối theo dõi. Không dùng thông báo “đổi thành công” cho một nửa giao dịch.

Đây là kiểm soát ghi nhận và phân phối dữ liệu. Một ngoại lệ trên phần mềm không phải chỉ đạo trì hoãn hoặc dừng chăm sóc; trường hợp thực tế cần quyết định có thẩm quyền ngoài phạm vi bài.

## 7. Danh sách công việc là bản chiếu, không phải nguồn sự thật cho mọi trục

### 7.1. Một dòng tối thiểu có thể kiểm chứng

```text
Dòng danh sách: WL-I-A/v2
Chỉ định nguồn: HIS-DEMO|CD-I-A/v1
Hồ sơ/lượt: HS-I01 / LK-I01
Lịch hiện hành: LICH-I-A/v2, D 09:30–09:50 UTC+07:00
Phạm vi: một công việc điều phối của dịch vụ trừu tượng A
Công việc: CV-I-A/v2
Bên nhận: hàng đợi NHOM-I-B
Tình trạng: đã nhận theo xác nhận ACK-I-A-02
Dữ liệu nguồn cập nhật tới: D 09:06 UTC+07:00
Cảnh báo: nội dung chuyên môn không hiển thị cho vai trò điều phối
```

Đây là mẫu hiển thị, không phải schema liên thông hay chỉ dẫn vận hành. Người dùng không được lấy nội dung một dòng đã lưu ảnh làm căn cứ thay cho kiểm tra quyền/phiên bản tại thời điểm thao tác.

### 7.2. Lọc danh sách phải gắn vai trò và phạm vi

- Điều phối toàn cơ sở thấy các mã và trạng thái cần để giải quyết xung đột lịch, không mặc nhiên thấy toàn bộ nội dung báo cáo.
- Người được giao ở nhóm B chỉ thấy việc còn thuộc phạm vi mình nhận; bản đã bị thay phải có dấu cũ hoặc rời danh sách hành động.
- Đơn vị nguồn cần theo dõi gửi/nhận và ngoại lệ, không được giả danh người nhận để bấm xác nhận.
- Viện phí thấy căn cứ dịch vụ, điều chỉnh và trạng thái phối hợp cần thiết, không cần dữ liệu ảnh để tính tổng.
- Vai trò kiểm toán được cấp phạm vi theo nhiệm vụ; mở được nhật ký không tự có quyền sửa bản ghi.

Lọc giao diện không thay thế kiểm tra quyền khi xử lý. Yêu cầu dùng bản dòng cũ, hoặc gửi từ người không còn phân công, phải được từ chối phù hợp và ghi dấu vết; không chỉ ẩn nút rồi coi đã bảo vệ xong.

### 7.3. Hai màn hình khác nhau có thể cùng đúng ở hai thời điểm

Màn hình A chốt lúc 09:04 còn thấy v1; màn hình B cập nhật 09:06 thấy v2. Báo cáo phải nêu mốc dữ liệu. Tuy nhiên, khi A yêu cầu hành động lúc 09:07, nguồn xử lý phải kiểm bản hiện hành, không cho bản ảnh chụp cũ thay thế điều kiện có hiệu lực.

Không sửa lại ảnh chụp 09:04 để làm như nó đã thấy dữ kiện 09:06. Lưu kết luận lần trước và bản đối soát mới với lý do chạy lại.

## 8. Sản phẩm mẫu: một lần đổi lịch và một lần hủy

### 8.1. Bộ dữ kiện đóng

Cơ sở `CS-I-DEMO` dùng hồ sơ `HS-I01`, chủ thể giả lập `SUB-I01`, lịch tiếp nhận `LH-TN-I01` và lượt `LK-I01`. Hai chỉ định do nguồn có quyền xác nhận là `CD-I-A/v1` và `CD-I-B/v1`; bài không mô tả căn cứ chuyên môn của chúng.

Quy tắc học tập:

1. A và B là hai dịch vụ độc lập, mỗi dịch vụ có một công việc điều phối.
2. Đổi lịch A không đổi nội dung chỉ định hoặc giá đã chấp thuận.
3. Chỉ một lịch dịch vụ hiện hành được cấp cho cùng phạm vi của A.
4. B được người có thẩm quyền phê duyệt hủy toàn bộ trước mọi hoạt động; nguồn tiếp nhận xác nhận không có phần đã làm. Chính sách giả lập không phí hủy.
5. Nghĩa vụ bên bảo hiểm trong bảng đã được chấp thuận trong ca; đây không phải tỷ lệ BHYT thực tế. Bảo hiểm chưa trả tiền.
6. Không có thuế, giảm giá khác, phí đổi lịch, phí in, phí gửi bản tin, chi phí bên thứ ba hoặc tiền thuộc phạm vi ngoài ca.

### 8.2. Danh mục ban đầu

| Đối tượng | Thuộc chỉ định | Tình trạng đầu ca | Nguồn phụ trách |
|---|---|---|---|
| `LICH-I-A/v1` | A | D 09:00–09:20, nguồn lực quy ước `RES-I-01` | Điều phối lịch |
| `CV-I-A/v1` | A | Đã gửi tới nhóm A, chưa có xác nhận hoạt động | Chủ việc nội bộ `DP-I-01` |
| `WL-I-A/v1` | A | Dòng phát hành cho nhóm A theo lịch v1 | Nguồn danh sách công việc |
| `LICH-I-B/v1` | B | D 10:00–10:20, đã xác nhận lịch | Điều phối lịch |
| `CV-I-B/v1` | B | Chờ bên nhận; chưa có phần đã làm | Chủ việc nội bộ `DP-I-03` |
| `WL-I-B/v1` | B | Dòng chờ theo lịch v1 | Nguồn danh sách công việc |

Khung giờ trong bảng là dữ liệu kiểm thử nguồn lực hành chính. Không dùng nó để suy ra thời lượng dịch vụ hay mức độ ưu tiên chuyên môn.

### 8.3. Dòng sự kiện đổi lịch A

| Mốc | Sự kiện được cung cấp | Kết quả ghi nhận hợp lệ | Điều không được suy ra |
|---|---|---|---|
| D 08:50 | Nguồn quản lý tài nguyên được phép báo `RES-I-01` không nhận lịch theo cấu hình giả lập | Mở vụ việc lịch `EX-I-A`; DP-I-01 theo dõi, v1 giữ lịch sử nhưng không được trình như phương án còn sẵn sàng | Không tự đổi chỉ định, không kết luận về tình trạng người bệnh |
| D 09:02 | DP-I-02 giữ `RES-I-02` cho A, 09:30–09:50; giữ tới trước 09:07 | Tạo giữ chỗ `H-I-A/v1` cho đúng A/v1; CV-I-A còn chủ nội bộ | Chưa báo đã đổi lịch hoặc nhóm mới đã nhận |
| D 09:03 | Người khác gửi đề nghị cho cùng chỗ một cam kết | Bên xử lý trả xung đột trong ca; không tạo cam kết thứ hai | Không tạo hai thông báo thành công từ ảnh chụp chỗ trống |
| D 09:04 | Nhóm A xác nhận đã ghi nhận bản lịch cũ bị thay, không có hoạt động đã bắt đầu trong phạm vi ca | Lưu `ACK-I-OLD/v1`, người/giờ/phạm vi; vẫn chờ nhận ở nhóm B | Xác nhận bên cũ chưa phải bên mới chấp nhận |
| D 09:05 | Nhóm B có quyền chấp nhận đúng A/v1, đề nghị lịch mới và phạm vi công việc | Lưu `ACK-I-A-02`; kiểm lại giữ chỗ và phiên bản tại nguồn | Không lấy tên nhóm trên màn hình làm bằng chứng thay cho ACK |
| D 09:06 | Đủ hai phản hồi, giữ còn hạn, nguồn cam kết lịch v2 | `LICH-I-A/v2` hiện hành; v1 bị thay; `CV-I-A/v2` và `WL-I-A/v2` trỏ đúng lịch/phạm vi; đóng ngoại lệ đổi lịch sau đọc lại | Không cấp thêm chỉ định hoặc dòng phí |
| D 09:08 | Bản tin phát hành v1 tới lại | Ghi nhận lần tới muộn, không đưa v1 trở lại hiện hành; đối chiếu mã nguồn và phiên bản | Không chọn bản đến sau làm bản có hiệu lực sau |
| D 09:09 | Cùng thông báo ACK-I-A-02 được gửi lại | Tra về xác nhận cũ, giữ một lần đổi trách nhiệm; thêm dấu vết truyền lại nếu cần | Không tạo CV-I-A thứ hai hoặc chiếm thêm chỗ |

Nếu không nhận được xác nhận bên cũ hoặc bên mới trước khi giữ chỗ hết hạn, DP-I-01 vẫn theo dõi `EX-I-A`; giữ chỗ mới hết hiệu lực theo quy tắc đã định. Hệ thống hiển thị còn thiếu phản hồi nào, không tự ghi thành công. Quyết định xử lý tiếp thuộc đúng người có thẩm quyền, không do hết thời gian chờ mà suy ra.

### 8.4. Hủy B và giữ chuỗi bằng chứng

D 09:12, nguồn có quyền gửi quyết định `QD-HUY-I-B/v1`. Đơn vị tiếp nhận xác nhận `CV-I-B` chưa có phần đã làm và chưa có bản ghi đầu ra. Sau kiểm tra đúng phạm vi/phiên bản, nguồn chỉ định ghi B đã hủy; lịch B chuyển hủy ở v2; công việc và dòng danh sách có phiên bản kết thúc tương ứng.

Những việc vẫn phải làm riêng:

- Giải phóng giữ chỗ hoặc cam kết B theo cùng sự kiện có liên kết, không giải phóng chỗ A.
- Giữ `LICH-I-B/v1`, `CV-I-B/v1` và các lần gửi để giải thích vì sao từng có dòng trên danh sách.
- Lập đề nghị điều chỉnh `PHI-I-B`, có viện phí nhận việc và phê duyệt theo vai trò.
- Theo dõi nghĩa vụ hoàn riêng; “B đã hủy” không phải “đã chi hoàn”.

Nếu sau đó tới một xác nhận hoạt động có thời điểm nguồn trước 09:12, không tự bỏ qua hoặc xóa. Mở mâu thuẫn, giữ cả hai bằng chứng và giao đúng vai trò đối chiếu. Các số tiền hủy toàn bộ trong ca chỉ được giữ khi dữ kiện chưa thực hiện của ca còn đúng.

### 8.5. Hoạt động và đầu ra A là đầu vào từ nguồn được phép

Tại D 10:05, nguồn được giao cung cấp xác nhận hợp lệ cho một hoạt động của A. Nguồn đầu ra khai báo `OUT-I-A`, liên kết tới A và hoạt động ấy. Bài chỉ kiểm mã, phạm vi và phiên bản, không mô tả nội dung hoặc cách tạo hình ảnh.

D 10:20, vai trò phát hành cung cấp metadata `BC-I-A/v1`. D 10:40 có `BC-I-A/v2` đính chính thông tin hành chính, cùng hoạt động, cùng phạm vi dịch vụ; v2 thay v1 và giữ chuỗi nguồn. Danh sách điều phối chỉ được phản ánh trạng thái phối hợp cần thiết. Việc xem nội dung báo cáo là quyền riêng, không được cấp chỉ vì từng xếp lịch A.

Kết quả đếm cuối ca:

| Loại đếm | Kết quả | Lý do không đếm theo màn hình |
|---|---:|---|
| Chỉ định lịch sử | 2 | A có hiệu lực, B đã hủy; không xóa B |
| Lịch dịch vụ định danh | 2 | A và B, mỗi lịch có lịch sử phiên bản |
| Công việc điều phối định danh | 2 | Đổi lịch A cập nhật phạm vi/phiên bản, không tạo nhu cầu mới |
| Dòng danh sách định danh | 2 | Bản chiếu v1/v2 không phải hai dịch vụ |
| Lịch dịch vụ còn hiệu lực sau đổi/hủy | 1 | Chỉ A/v2; B/v2 là trạng thái hủy |
| Hoạt động được xác nhận hợp lệ | 1 | Chỉ A; lịch B từng xác nhận không tạo hoạt động |
| Bản ghi đầu ra trừu tượng | 1 | OUT-I-A được nguồn khai báo |
| Bản báo cáo và phiên bản | 1 báo cáo, 2 phiên bản | V2 sửa hành chính, không có hoạt động mới |

### 8.6. Bộ đầu ra bàn giao và lý do thiết kế

Biên bản BI-I01 được chốt lúc **D 10:50 UTC+07:00**, sau khi đã có bằng chứng hoàn tiền thành công. Đây là bản tổng hợp cho người nghiệm thu được cấp quyền, không phải màn hình chung cho mọi vai trò. Biên bản tham chiếu các bảng chi tiết ở mục 8–9 thay vì sao chép nội dung chuyên môn.

| Phạm vi | Kết luận tại mốc chốt | Bằng chứng bắt buộc và việc còn mở |
|---|---|---|
| Định danh/ngữ cảnh | Hai chỉ định CD-I-A/v1, CD-I-B/v1 cùng đúng HS-I01/LK-I01 theo nguồn đã xác minh | Giữ nguồn cấp mã và ánh xạ; không có kết luận gộp hồ sơ khác |
| Lịch A | LICH-I-A/v2 là lịch hiện hành, 09:30–09:50; v1 bị thay | H-I-A còn hạn tại cam kết 09:06, ACK-I-OLD/v1 và ACK-I-A-02 đúng phạm vi; bản tin v1 lúc 09:08 chỉ là lịch sử |
| Việc và danh sách A | CV-I-A/v2, WL-I-A/v2 cùng trỏ CD-I-A/v1 và lịch v2; NHOM-I-B đã nhận đúng phần điều phối | DP-I-01 đóng EX-I-A sau kiểm tra lại; dấu nhận lặp 09:09 không tạo lần nhận việc thứ hai. Dòng cũ không cấp quyền hành động |
| B đã hủy | CD-I-B hủy đúng căn cứ, lịch/công việc/dòng danh sách kết thúc theo phiên bản; không có phần hoạt động được xác nhận | QD-HUY-I-B/v1 và xác nhận nguồn chưa thực hiện; giữ bản gốc và giải phóng đúng chỗ B |
| Đầu ra A | Một hoạt động, một OUT-I-A; một báo cáo với v2 hiện hành và v1 được giữ | Xác nhận nguồn 10:05, metadata 10:20/10:40 và quan hệ thay thế; không cấp quyền đọc nội dung cho người chỉ điều phối |
| Tài chính | Phí ròng 1.000.000; NB chịu 400.000, BH chịu 600.000; NB thực nộp 600.000, đã hoàn 200.000, giữ ròng 400.000 | PHI-I-B, DC-I-B, quyết định hoàn và HOAN-I-B thành công; BH thực nhận 0, còn phải thu 600.000 do đầu mối viện phí theo dõi |

Biên bản ở 09:06 chỉ được kết luận phần đổi lịch đã kiểm chứng tại mốc đó. Nó chưa thể ghi hoạt động 10:05, bản báo cáo 10:40 hoặc khoản hoàn 10:50 là sự kiện đã biết. Một trạng thái hiện hành không được dùng để viết lại ảnh chụp cũ.

Bốn lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Giữ chỉ định, phiên bản hóa lịch và việc:** CD-I-A/v1 không đổi khi chỉ thay khung giờ. Các chuỗi phiên bản riêng giúp đếm đúng hai chỉ định lịch sử và tránh coi LICH-I-A/v2 là yêu cầu dịch vụ thứ ba.
2. **Một điểm chuyển có kiểm tra lại:** hai ACK không tự cộng thành cam kết nếu giữ chỗ đã hết hạn. Gắn việc cam kết 09:06 với giữ còn hiệu lực, nguồn và quyền giúp tránh hai nhóm cùng hiểu mình đang có phạm vi hiện hành; DP-I-01 vẫn theo dõi khi thiếu căn cứ.
3. **Danh sách là bản chiếu có mốc dữ liệu:** giữ WL v1/v2 và kiểm lại nguồn khi thao tác cho phép nhận diện một bản hiển thị cũ mà không xóa lịch sử. Quyền nhìn dòng không được biến thành quyền xem báo cáo hay sửa nguồn.
4. **Tách sổ nghĩa vụ khỏi chứng từ tiền:** giảm phí B 500.000 gồm NB 200.000 đã nộp và BH 300.000 chưa nộp. Chỉ khoản NB có căn cứ hoàn; BH giảm công nợ, còn 600.000 của A tiếp tục phải thu. Một bản báo cáo sửa hành chính không tác động sổ phí.

Bộ tiêu chí Given–When–Then dưới đây kiểm chứng chính bộ đầu ra này; các tiêu chí rộng hơn vẫn giữ ở mục 12.

| Mã | Given — Dữ kiện | When — Thao tác | Then — Đầu ra cần nghiệm thu |
|---|---|---|---|
| SP-I01 | A/v1, lịch cũ và giữ H-I-A còn hiệu lực; ACK đúng phiên bản đã đủ | Nguồn cam kết lúc 09:06 rồi đọc lại | LICH-I-A/v2, CV-I-A/v2, WL-I-A/v2 nhất quán; chỉ định vẫn CD-I-A/v1; EX-I-A đóng đúng phạm vi |
| SP-I02 | Lịch v2 đã có hiệu lực; bản phát hành v1 tới lại lúc 09:08 | Cập nhật danh sách | Giữ v2 hiện hành, lưu lần nhận v1; không thêm công việc, chỗ hoặc phí |
| SP-I03 | B hủy hợp lệ, DC-I-B đã ghi, khoản hoàn mới được duyệt | Xuất bảng tiền trước chi | 1.000.000 = 600.000 đang giữ + 600.000 phải thu − 200.000 phải hoàn; số đã hoàn là 0 |
| SP-I04 | HOAN-I-B thành công đúng nguồn và người nhận lúc 10:50 | Nhận lại cùng xác nhận thành công | Chỉ một lần chi 200.000; giữ ròng 400.000, phải thu BH 600.000, không báo đã tất toán |
| SP-I05 | Người xem chỉ có quyền điều phối; BC-I-A/v2 là bản sửa cùng hoạt động | Xem dòng WL và yêu cầu mở nội dung báo cáo | Chỉ có trường phối hợp trong phạm vi; nội dung ngoài quyền bị từ chối, có dấu vết; không thêm phí cho v2 |

**Nhánh biên độc lập:** nếu ACK bên mới chỉ hợp lệ sau khi H-I-A hết hạn, không dùng SP-I01 để kết luận thành công. Giữ EX-I-A mở, DP-I-01 theo dõi, xác định lại nguồn lực và những xác nhận cần làm mới theo quyền. Nếu nguồn báo có phần đã thực hiện trước hủy B, không giữ phép tính hủy toàn bộ như một đáp án cố định: mở đối soát, bảo toàn bằng chứng và chuyển đúng vai trò quyết định phạm vi; bảng tiền phải được tính lại từ căn cứ đã xác nhận.

## 9. Đối soát viện phí không đi theo số lịch hoặc dòng danh sách

### 9.1. Bảng gốc của ca

| Dịch vụ giả lập | Phí đã ghi ban đầu | Người bệnh chịu | Bảo hiểm chịu | NB đã nộp | BH đã trả |
|---|---:|---:|---:|---:|---:|
| A | 1.000.000 | 400.000 | 600.000 | 400.000 | 0 |
| B | 500.000 | 200.000 | 300.000 | 200.000 | 0 |
| **Tổng** | **1.500.000** | **600.000** | **900.000** | **600.000** | **0** |

Phiếu `THU-I01` ghi nhận 600.000 từ người nộp giả lập đã được xác minh, phân bổ 400.000 cho A và 200.000 cho B. Không có khoản thu ngoài ca. Đổi lịch A không đổi mức phí; gửi lại dòng danh sách hoặc phát hành BC-I-A/v2 không tạo thêm phí.

### 9.2. Hủy B: giảm nghĩa vụ khác hoàn tiền

Viện phí ghi điều chỉnh `DC-I-B = -500.000` tham chiếu PHI-I-B và quyết định hủy. Nghĩa vụ NB giảm 200.000, nghĩa vụ BH giảm 300.000. Phần BH này chưa nhận nên là giảm nghĩa vụ phải thu, không phải khoản chi hoàn BH.

| Thành phần sau điều chỉnh, trước chi hoàn | Người bệnh | Bảo hiểm | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ hiện hành | 400.000 | 600.000 | 1.000.000 |
| Tiền đã nhận | 600.000 | 0 | 600.000 |
| Tiền đã hoàn | 0 | 0 | 0 |
| Phải thu còn lại | 0 | 600.000 | 600.000 |
| Phải trả hoàn đã duyệt | 200.000 | 0 | 200.000 |

Đối chiếu tại mốc này: **1.000.000 = 600.000 + 600.000 − 200.000**. Không bù 200.000 dư của người nộp cho 600.000 còn phải thu BH để báo tiền đã khớp. Quyền nhận hoàn cần dựa vào chứng từ nguồn và phê duyệt, không chỉ dựa vào mã hồ sơ người bệnh.

### 9.3. Sau xác nhận hoàn thành công

D 10:50, nguồn chi xác nhận giao dịch `HOAN-I-B = 200.000` thành công, đúng người nhận được duyệt và có tham chiếu THU-I01. Chỉ lúc ấy mới ghi đã hoàn thực tế:

```text
Phí ròng                         1.500.000 − 500.000 = 1.000.000
Trách nhiệm NB/BH                   400.000 + 600.000 = 1.000.000
Tiền người bệnh giữ ròng            600.000 − 200.000 =   400.000
Bảo hiểm thực nhận                                          0
Phải thu bảo hiểm                                    600.000
Đối chiếu                         400.000 + 600.000 = 1.000.000
```

Nếu mất phản hồi chi hoàn, sổ chưa được tự giảm 200.000. Ghi “chờ đối soát giao dịch”, giữ chủ việc và truy mã giao dịch cũ trước khi xem xét lần xử lý tiếp. Không gửi một yêu cầu mới chỉ để vượt qua trạng thái chưa rõ, không báo chắc chắn đã chi hay chưa chi nếu nguồn chưa xác nhận.

Chốt lịch hoặc kết thúc công việc A/B có thể đã xong trong khi công nợ BH 600.000 vẫn mở. Báo cáo phải nói rõ phạm vi hoàn tất, không đổi tài khoản thành tất toán chỉ vì danh sách công việc đã sạch.

## 10. Ngoại lệ cần nằm trong yêu cầu từ đầu

| Ngoại lệ | Cách xử lý dữ liệu | Chủ việc và bằng chứng còn thiếu |
|---|---|---|
| Hai lịch cho cùng phạm vi A cùng hiển thị hiện hành | Khoanh vùng nghi trùng, đối chiếu nguồn và phiên bản; chưa tạo thêm quyền hành động từ bản thứ hai | Điều phối nguồn xác định lịch hợp lệ; lưu lịch sử quyết định |
| Hai hồ sơ cùng tên nhưng chưa xác minh | Không tự gộp; chặn ghi liên kết chưa đủ căn cứ và mở vụ việc định danh | Quản trị hồ sơ xác nhận theo quy trình; không suy ra quyết định chăm sóc |
| Mã chỉ định ở HIS khác mã tiếp nhận đơn vị hình ảnh | Tra bảng liên kết với nguồn cấp và phạm vi; không ghép theo vị trí dòng | Chủ tích hợp nghiệp vụ xác nhận ánh xạ có quyền |
| ACK đúng mã nhưng sai phiên bản lịch | Lưu tới muộn hoặc mâu thuẫn; không dùng làm xác nhận v2 | Bên nhận xác nhận lại phạm vi hiện hành |
| Một bên mất kết nối khi đổi lịch | Giữ ngoại lệ và chủ việc, báo đúng phần đã/ chưa cam kết | Cần phản hồi nguồn và đọc lại; không giả thành công toàn bộ |
| Dòng cũ vẫn còn trong danh sách nhóm A | Đánh dấu cũ/thu hồi theo chính sách, hành động xử lý phải kiểm lại hiện hành | Nguồn danh sách xác nhận đã phản ánh v2; không dùng ẩn màn hình làm bằng chứng duy nhất |
| Có xác nhận đã làm một phần trước đề nghị đổi | Không áp nhánh chưa thực hiện; giữ hoạt động đã xác nhận và chuyển rà soát có thẩm quyền | Đơn vị nguồn xác định phần còn lại và phạm vi được thay |
| Đầu ra tham chiếu B đã hủy | Không tự gắn sang A; giữ bản tin gốc, mở đối soát định danh/phạm vi/thời điểm | Nguồn phát hành và chủ yêu cầu kết luận liên kết đúng |
| BC-I-A/v2 tới trước metadata v1 | Giữ nguồn và quan hệ thay thế; xác minh phiên bản thiếu thay vì dựng lịch sử giả | Đơn vị đầu ra cung cấp bằng chứng chuỗi phiên bản |
| Quyền người nhận hết hạn sau xếp lịch | Không gửi thêm dữ liệu vượt quyền; có người quản lý bàn giao lại công việc | Chủ phân công cập nhật hợp lệ, không xóa trách nhiệm cũ trước tiếp nhận |
| Hủy B đã có phê duyệt nhưng hoàn lỗi | Trạng thái hủy và giảm nghĩa vụ giữ theo căn cứ; việc hoàn còn mở riêng | Thu ngân/đối soát theo giao dịch và người có quyền xử lý |
| Thông báo thành công được gửi lại | Đối chiếu khóa nghiệp vụ/nguồn/nội dung, không cộng thêm lần hiệu lực hoặc tiền | Lưu dấu lần nhận lại; cùng khóa khác nội dung phải mở xung đột |

Thời hạn rà soát ngoại lệ cần có người phụ trách, mốc kiểm lại và tuyến hỗ trợ. Không biến mục tiêu thời gian hành chính thành mức độ khẩn cấp chuyên môn hoặc nghĩa vụ pháp lý tự suy ra.

## 11. Ma trận quyền và ba lớp dấu vết

### 11.1. Quyền trên hành động, không chỉ trên màn hình

| Vai trò giả lập | Được làm trong phạm vi ca | Không được suy ra là có quyền |
|---|---|---|
| Nguồn xác nhận yêu cầu | Cung cấp chỉ định/phiên bản và quyết định thay đổi thuộc thẩm quyền | Không mặc nhiên được ghi hộ chấp nhận bên nhận hoặc chứng từ chi |
| Điều phối lịch | Xem mã/trạng thái cần thiết, giữ chỗ, đề nghị hoặc cam kết theo phân quyền | Không sửa nội dung chuyên môn hoặc tự công nhận đã thực hiện |
| Đầu mối nhóm tiếp nhận | Chấp nhận trách nhiệm đúng phạm vi và phiên bản được giao | Không tự sửa người bệnh/lượt nguồn hoặc cấp quyền cho nhóm khác |
| Quản trị định danh | Xác minh và ghi ánh xạ theo quyết định có quyền | Không dùng ánh xạ để tự chuyển tiền, hủy dịch vụ hoặc sửa kết quả |
| Nguồn phát hành đầu ra | Khai báo mã, liên kết và phiên bản do mình sở hữu | Không tự cộng khoản phí theo số phiên bản |
| Viện phí/thu ngân | Đối soát dòng phí và thu/hoàn theo quyền tách biệt | Không coi hủy lịch là phê duyệt hoàn hoặc quyền đọc ảnh |
| Kiểm toán được giao | Tra lịch sử và nguồn theo mục đích cho phép | Không chỉnh trực tiếp bản ghi để làm hết ngoại lệ |

Quyền cần còn hiệu lực tại lúc thao tác; ghi rõ phạm vi cơ sở, mã việc và hành động. Người từng được xem v1 không tự được tải v2 nếu quyền đã bị thu hồi. Cũng không gửi bản sao qua một kênh khác để né giới hạn quyền.

### 11.2. Dấu vết nghiệp vụ

Lưu sự kiện nào làm lịch v2 có hiệu lực, bên nào nhận trách nhiệm, quyết định nào hủy B, phần nào đã được xác nhận và ai xử lý ngoại lệ. Nhật ký cần dựng lại trạng thái tại một mốc chứ không chỉ hiển thị giá trị cuối.

### 11.3. Dấu vết nguồn và phiên bản

Lưu tài nguyên nguồn, mã/phiên bản, nội dung được xác nhận, quan hệ thay thế và người tạo/sửa. Thay ngày giờ trên lịch không thay phiên bản của chỉ định nếu chỉ định không đổi; báo cáo cần phân biệt hai chuỗi này.

### 11.4. Dấu vết truy cập

Lưu ai xem/xuất/thử thay đổi dữ liệu, mục đích hoặc căn cứ khi chính sách yêu cầu, thời điểm và kết quả cho phép/từ chối. Không ghi nội dung nhạy cảm dư thừa vào log chỉ để chứng minh có truy cập. Nhật ký truy cập không thay cho quyết định nghiệp vụ, và bản quyết định không thay cho chứng từ tiền.

## 12. Tiêu chí nghiệm thu vận hành của ca học tập

| Mã | Dữ kiện/Thao tác | Kết quả quan sát được |
|---|---|---|
| AC-I01 | LICH-I-A được tạo từ A/v1 | Giữ được tham chiếu hồ sơ/lượt/chỉ định nguồn và phạm vi; không dùng mã lịch làm mã chỉ định |
| AC-I02 | Gửi lại cùng yêu cầu phát hành WL-I-A/v1 | Một công việc/dòng định danh; có dấu lần gửi lại, không thêm phí |
| AC-I03 | Có H-I-A đang hiệu lực nhưng chưa ACK hai bên | Không báo đổi lịch hoàn tất; EX-I-A còn DP-I-01 theo dõi |
| AC-I04 | Hai người tranh một chỗ chỉ cho một cam kết | Tối đa một giữ/cam kết hiệu lực theo chính sách ca; bên không thành công có phản hồi và việc tiếp theo |
| AC-I05 | Đủ ACK, đúng phiên bản, giữ còn hạn tại 09:06 | LICH-I-A/v2 hiện hành, CD-I-A/v1 không đổi; bản lịch cũ bị thay có lịch sử, nhóm mới thấy đúng dòng theo quyền |
| AC-I06 | Bản tin v1 tới lúc 09:08 sau khi v2 có hiệu lực | Không phục hồi v1 thành hiện hành hoặc cấp thêm quyền hành động |
| AC-I07 | Người chỉ có vai trò điều phối yêu cầu đọc báo cáo chi tiết | Bị từ chối nếu ngoài phạm vi; vẫn có tóm tắt phối hợp cần thiết theo chính sách |
| AC-I08 | Có quyết định hủy B nhưng chưa xác nhận chưa có phần đã làm | Không tự áp nhánh hủy trước thực hiện; giữ chủ đối soát và bằng chứng thiếu |
| AC-I09 | B hủy hợp lệ và mới duyệt hoàn | Giữ phí nguồn, điều chỉnh -500.000, phải hoàn NB200.000; đã hoàn vẫn 0 |
| AC-I10 | HOAN-I-B thành công rồi tới lại cùng thông báo | Chỉ một lần chi200.000; tiền NB ròng400.000, phải thu BH600.000 |
| AC-I11 | BC-I-A/v2 sửa hành chính, không có hoạt động mới | Giữ v1/v2 và liên kết thay thế; không tạo hoạt động hoặc phí thứ hai |
| AC-I12 | HS-I01 và hồ sơ khác bị nghi trùng | Không tự gộp hoặc sửa liên kết tiền/kết quả; có vụ việc định danh theo quyền |
| AC-I13 | Xuất báo cáo tại 09:04 và 09:06 | Hai ảnh chụp có mốc/phiên bản riêng; không viết lại dữ kiện tương lai vào bản cũ |
| AC-I14 | Lượt kết thúc trong khi BH chưa trả | Trạng thái lượt không tự tất toán; công nợ600.000 có người theo dõi |

Tiêu chí “không thực hiện trùng” trong bài được nghiệm thu ở mức quyền/phạm vi và dữ liệu đầu vào đã được xác nhận. Không dùng việc hệ thống chỉ có một dòng làm bằng chứng rằng ngoài thực tế chắc chắn không xảy ra hoạt động thứ hai; nếu có phản ánh khác phải mở đối soát nguồn.

## 13. Các câu hỏi BA cần chốt với cơ sở trước khi bàn giao đặc tả

1. Mã chỉ định gốc, mã tiếp nhận đơn vị hình ảnh, mã lịch và mã công việc do ai cấp, có duy nhất trong phạm vi nào?
2. Một yêu cầu có thể có bao nhiêu lịch/công việc cùng hiệu lực, cho phạm vi nào? Ai có quyền quyết định ngoại lệ?
3. Sự kiện nào chứng minh bên nhận đã nhận trách nhiệm, sự kiện nào chỉ là nhận kỹ thuật?
4. Khi đổi lịch, điều kiện nào làm bản cũ hết quyền hành động và bản mới được cam kết? Nếu một bên chưa phản hồi thì ai giữ việc?
5. Danh sách cập nhật tới mốc nào, xử lý ảnh chụp cũ thế nào và làm sao kiểm quyền khi thao tác?
6. Ai xác minh ánh xạ hồ sơ trùng hoặc đầu ra sai liên kết? Những thay đổi nào cần phê duyệt riêng?
7. Định nghĩa hoàn tất của từng việc là gì; có đòi bản báo cáo đã phát hành, xác nhận người nhận hay chỉ hết phần điều phối?
8. Giá và phân bổ từng bên lấy từ đâu, đổi lịch có tác động gì theo chính sách đã duyệt, căn cứ nào mới cho ghi giảm/hoàn?
9. Chứng từ, nhật ký và bản nguồn cần được lưu theo chính sách nào? Vai trò nào được tra và xuất những trường nào?
10. Báo cáo phải tách số chỉ định, lịch, công việc, hoạt động, đầu ra, phiên bản và dòng tiền như thế nào để không gây hiểu nhầm?

Không tự điền câu trả lời bằng giả định của ca học tập. Với dự án thật, các chủ sở hữu nghiệp vụ, bảo vệ dữ liệu, chuyên môn và tài chính phải xác nhận phần thuộc trách nhiệm của mình.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa yêu cầu |
|---|---|---|
| Nối lịch theo họ tên và ngày | Ghép hai người hoặc hai yêu cầu thành một | Dùng khóa có nguồn, loại đối tượng, phạm vi và ánh xạ đã xác minh |
| Mỗi lần đổi lịch tạo chỉ định mới | Nhân nhu cầu, công việc và khoản thu | Giữ chỉ định khi phạm vi không đổi; lịch có phiên bản và căn cứ thay |
| Danh sách luôn lấy bản đến cuối | Phản hồi cũ có thể phục hồi lịch hết hiệu lực | So phiên bản/hiệu lực từ nguồn, tách giờ nhận với giờ sự kiện |
| Xem được dòng là được quyền hành động | Người hết phân công hoặc ngoài phạm vi vẫn xử lý | Kiểm quyền/phiên bản tại điểm xử lý, không chỉ trên bộ lọc |
| Giữ chỗ được coi là xác nhận cuối | Hết hạn hoặc tranh chỗ nhưng vẫn báo thành công | Có trạng thái giữ, hạn và lần cam kết kiểm lại riêng |
| Bên cũ im lặng được coi đã dừng | Hai bên có thể hiểu cùng sở hữu phạm vi | Có xác nhận bàn giao đúng phạm vi hoặc ngoại lệ có chủ, không suy từ im lặng |
| Hủy lịch tự hủy chỉ định và hoàn tiền | Mất yêu cầu hợp lệ hoặc chi tiền chưa duyệt | Tách quyết định và vòng đời, chỉ liên kết các hồ sơ xử lý |
| Có metadata đầu ra là báo cáo đã phát hành | Người dùng tin rằng đã có bản được phép sử dụng | Tách đầu ra, báo cáo, phiên bản và trạng thái phát hành |
| Kết quả v2 là một dịch vụ mới | Thu trùng do đính chính hành chính | Đếm theo hoạt động/căn cứ phí hợp lệ, giữ chuỗi phiên bản |
| Cộng phải thu BH vào tiền đã nhận | Báo thu đủ khi còn công nợ | Trình nghĩa vụ, thu/hoàn và phải thu từng bên; dùng chứng từ để tăng thực nhận |
| Xóa lịch/dòng cũ cho sạch màn hình | Không tái dựng được vì sao từng có giao việc | Giữ lịch sử, chỉ đổi bản hiện hành và phạm vi hành động |
| Log chép toàn bộ nội dung báo cáo | Lộ dữ liệu cho người chỉ cần kiểm việc | Nhật ký tối thiểu theo mục đích, tham chiếu bản nguồn thay sao chép dư thừa |

## Bài thực hành

Các bài sau là các nhánh riêng, không cộng dữ kiện vào ca chính hoặc cộng tiền giữa các bài.

### Bài 1 — Cùng mã ngắn, khác nguồn

Hệ thống học tập nhận ba dòng: `HIS-A|ORDER|I-001/v2` cho HS-X/LK-X; `HIS-B|ORDER|I-001/v1` cho HS-Y/LK-Y; `SCHED-A|APPOINTMENT|I-001/v1` đang khai báo tham chiếu HIS-A nhưng chưa ghi phiên bản. Nhân viên đề nghị ghép cả ba do cùng chuỗi I-001.

Hãy lập bảng loại đối tượng và nguồn, chỉ ra quan hệ nào chưa đủ căn cứ, người cần xác minh và dữ liệu tối thiểu trước khi dùng dòng lịch làm hiện hành. Nêu vì sao không được tự sửa HS-Y thành HS-X.

### Bài 2 — Giữ chỗ hết hạn và phản hồi cũ

Chỉ định `CD-EX2/v1` có lịch cũ L/v3. Đề nghị đổi L/v4 dùng giữ H4 từ 13:00 đến trước 13:05. Bên cũ xác nhận bàn giao lúc 13:02; bên mới gửi phản hồi đúng v4 lúc 13:06, hệ thống nhận 13:07. Lúc 13:04, một bản ACK cho L/v3 cũng tới lại. Chưa có chứng cứ giữ H4 được gia hạn hoặc cam kết trước hết hạn. Chủ vụ việc là DP-EX2. Mọi giờ của bài này cùng ngày D và dùng UTC+07:00.

Hãy mô tả trạng thái có thể kết luận ở 13:07, phản hồi nào không đủ dùng, người vẫn theo dõi và bằng chứng phải có để cam kết phương án mới. Không coi phản hồi đúng phiên bản là tự vượt được hết hạn giữ chỗ.

### Bài 3 — Hủy một dịch vụ đã thu một phần theo bên

Tài khoản giả lập có dịch vụ X giá 900.000, NB chịu300.000/BH600.000 và dịch vụ Y giá300.000, NB chịu100.000/BH200.000. NB đã nộp400.000 phân bổ đủ phần mình; BH mới trả200.000 cho X. Y được hủy toàn bộ trước thực hiện theo quyết định hợp lệ, không phí hủy; chưa hoàn NB. Lịch X đổi hai phiên bản nhưng nội dung/giá không đổi.

Lập bảng sau điều chỉnh, trước hoàn và sau hoàn NB100.000 được xác nhận thành công. Tính phí ròng, nghĩa vụ từng bên, tiền giữ ròng, phải thu và phải hoàn. Giải thích vì sao không hoàn BH200.000 cho Y hoặc thu thêm X do đổi lịch.

### Bài 4 — Báo cáo sửa và danh sách cũ

Ca `CD-EX4/v1` có đúng một hoạt động đã được nguồn xác nhận; OUT-EX4 liên kết đúng mã, báo cáo R/v1 rồi R/v2 sửa thông tin hành chính, không có hoạt động mới. Giá ca500.000, NB200.000 đã nộp, BH300.000 đã chấp thuận nhưng chưa nộp. Dòng danh sách W/v5 vẫn tham chiếu lịch cũ L/v2 trong khi nguồn điều phối đã xác nhận L/v3. Người xem có quyền điều phối nhưng không có quyền đọc nội dung báo cáo hoặc sửa nguồn phát hành.

Thiết kế bảng đối soát ít nhất bốn dòng cho yêu cầu/lịch/công việc/đầu ra-tài chính; xác định nguồn sửa và quyền của người xem. Viết ba tiêu chí kiểm chứng: bản danh sách cũ không cấp thêm quyền hành động; R/v2 không tạo phí mới; công nợ không biến thành tiền thực nhận.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ba khóa không trùng đối tượng:

| Khóa được quan sát | Loại/nguồn | Kết luận |
|---|---|---|
| HIS-A / ORDER / I-001 / v2 | Chỉ định của HIS-A cho HS-X/LK-X | Có thể làm một đầu tham chiếu khi nguồn và quyền được xác nhận |
| HIS-B / ORDER / I-001 / v1 | Chỉ định khác nguồn, thuộc HS-Y/LK-Y | Không đồng nhất với dòng đầu chỉ vì cùng chuỗi ngắn |
| SCHED-A / APPOINTMENT / I-001 / v1 | Lịch của SCHED-A khai báo dựa trên HIS-A | Thiếu phiên bản chỉ định được tham chiếu và căn cứ xác nhận, chưa đủ kết luận lịch hiện hành hợp lệ |

Cần nguồn điều phối cùng chủ yêu cầu xác minh mã chỉ định đầy đủ, phiên bản áp dụng, HS-X/LK-X, phạm vi và hiệu lực lịch, chủ việc và bằng chứng bên nhận. Quản trị định danh chỉ tham gia khi thật sự có bất đồng chủ thể. Không có căn cứ sửa HS-Y thành HS-X hay gộp hai hồ sơ; làm vậy là thay dữ kiện để ép khớp thay vì xác minh quan hệ.

**Bài 2.** Tại 13:07, chưa có đủ căn cứ cam kết L/v4: H4 hết hiệu lực từ 13:05, còn ACK bên mới có thời điểm 13:06. ACK v3 tới lại không xác nhận v4. Không được gọi L/v3 còn sẵn sàng chỉ vì chưa cam kết v4; phải hiển thị đúng tình trạng nguồn đã cung cấp và ngoại lệ đang mở.

DP-EX2 tiếp tục theo dõi, ghi bên cũ đã phản hồi lúc 13:02 và điều còn thiếu. Người có quyền cần xác minh trạng thái giữ/cam kết ở nguồn, kiểm tra công suất và quyền hiện tại, tạo hoặc gia hạn giữ hợp lệ nếu chính sách cho phép, rồi lấy lại các xác nhận bị ảnh hưởng. Nếu phạm vi/giờ/phiên bản đổi, phản hồi cũ không tự chuyển sang bản mới. Hệ thống giữ mọi lần gửi/nhận để chứng minh vì sao chưa thành công; hết hạn không phải sự kiện thay người chịu trách nhiệm.

**Bài 3.** Sau hủy Y, nghĩa vụ còn X 900.000 = NB 300.000 + BH 600.000. Phần BH của Y 200.000 chưa được nộp nên chỉ giảm nghĩa vụ của Y, không có khoản chi hoàn BH.

| Mốc | Phí ròng | Nghĩa vụ NB / BH | Tiền NB / BH đang giữ ròng | Phải thu NB / BH | Phải hoàn NB |
|---|---:|---|---|---|---:|
| Đã điều chỉnh, chưa chi hoàn | 900.000 | 300.000 / 600.000 | 400.000 / 200.000 | 0 / 400.000 | 100.000 |
| Hoàn NB 100.000 được xác nhận | 900.000 | 300.000 / 600.000 | 300.000 / 200.000 | 0 / 400.000 | 0 |

Trước hoàn: 900.000 = 600.000 + 400.000 − 100.000. Sau hoàn: 900.000 = 500.000 + 400.000. Giữ phí gốc Y, điều chỉnh liên kết, phân bổ phiếu thu và chứng từ hoàn. Hai phiên bản lịch X không tạo phạm vi mới nên không được thu thêm; khoản BH 200.000 đã nhận là của X, vẫn được đối soát đúng nguồn.

**Bài 4.** Một bảng đối soát tối thiểu:

| Dòng | Dữ kiện dùng để kết luận | Nguồn/chủ xử lý và ranh giới quyền |
|---|---|---|
| Yêu cầu | CD-EX4/v1, một hoạt động đã được nguồn xác nhận | Chủ yêu cầu cung cấp phiên bản; người điều phối không tự nhân bản hoạt động |
| Lịch | L/v3 đã được nguồn điều phối xác nhận | Nguồn lịch xác minh hiệu lực v3; giữ L/v2 là lịch sử |
| Công việc/danh sách | W/v5 còn trỏ L/v2, chưa khớp nguồn hiện hành | Người điều phối lập hồ sơ lệch; nguồn danh sách làm mới rồi đọc lại; không dùng W cũ cấp thêm quyền |
| Đầu ra/báo cáo | Một OUT-EX4, R/v1 và R/v2 cùng hoạt động | Nguồn phát hành giữ chuỗi thay thế; người điều phối chỉ xem metadata trong quyền, không sửa hoặc mở nội dung |
| Tài chính | Phí 500.000 = NB 200.000 đã nộp + BH 300.000 chưa nộp | Viện phí theo dõi phải thu 300.000; không thêm phí vì R/v2 hoặc làm mới W |

Ba tiêu chí nghiệm thu:
- Given W/v5 dùng L/v2 trong khi nguồn đã xác nhận L/v3, When có yêu cầu thao tác từ W/v5, Then kiểm lại hiện hành/quyền, từ chối hành động dựa trên bản cũ và giao hồ sơ làm mới có chủ; không chỉ ẩn dòng rồi bỏ theo dõi.
- Given R/v2 chỉ sửa hành chính trên cùng hoạt động, When cập nhật metadata hiện hành, Then giữ R/v1, liên kết thay thế và một căn cứ phí 500.000, không thêm hoạt động hay phí.
- Given BH mới chấp thuận 300.000 chưa chuyển tiền, When xuất đối soát, Then thực nhận 200.000, phải thu BH 300.000, không công bố đã thu đủ 500.000.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một dòng danh sách công việc hiển thị đúng người vẫn chưa đủ làm bằng chứng đã nhận trách nhiệm?
2. Đổi lịch của A từ v1 sang v2 có bắt buộc đổi CD-I-A/v1 thành chỉ định v2 không? Cần giữ riêng những chuỗi phiên bản nào?
3. Hai ACK đều đúng phạm vi nhưng giữ chỗ đã hết hạn. Vì sao chưa thể công bố đổi lịch thành công?
4. Báo cáo 09:04 còn thấy v1, nguồn 09:06 đã có v2. Có cần sửa ảnh chụp 09:04 để hai báo cáo giống nhau không?
5. Vì sao hủy B giảm phí 500.000 nhưng chỉ hoàn NB 200.000 trong ca chính?
6. Một báo cáo đầu ra sửa hành chính và công nợ BH chưa thu ảnh hưởng thế nào tới kết luận “đã xong”?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Dòng hiển thị là bản chiếu có thể cũ. Chấp nhận trách nhiệm cần người/đơn vị có quyền xác nhận đúng mã việc, phạm vi và phiên bản, cùng bằng chứng lưu ở nguồn; nhìn thấy hoặc mở dòng không thay thế sự kiện đó.
2. Không. Ca giữ nguyên phạm vi chỉ định nên CD-I-A/v1 vẫn đúng; lịch, công việc và dòng danh sách thay phiên bản tương ứng. Báo cáo đầu ra có chuỗi riêng và chứng từ tiền cũng riêng, tránh suy ra một thay đổi ở lịch làm mọi nguồn khác cùng đổi.
3. ACK chứng minh chấp nhận nội dung, không tạo lại công suất hoặc gia hạn giữ. Cần kiểm tra và cam kết nguồn lực hợp lệ tại điểm chuyển; giữ ngoại lệ có chủ khi điều kiện thiếu, không lấy đúng phiên bản để vượt qua hết hạn.
4. Không. Mỗi ảnh chụp phải giữ mốc và nguồn nó từng thấy. Có thể lập bản đối soát mới giải thích v2, nhưng không ghi dữ kiện tương lai vào bản cũ; khi thao tác thực tế, vẫn phải kiểm bản hiện hành tại nguồn.
5. 500.000 gồm NB 200.000 đã nộp và BH 300.000 chưa trả. Ca có căn cứ giảm cả hai nghĩa vụ, nhưng chỉ NB có tiền thực đã nhận cần hoàn; giảm phải thu BH không tạo tiền chi cho BH.
6. Bản báo cáo v2 không tạo hoạt động hoặc phí mới nếu chỉ sửa hành chính cùng phạm vi. Điều phối có thể hoàn tất phần mình khi đủ bằng chứng, trong khi phát hành/thông báo và viện phí theo tiêu chí riêng; BH còn nợ thì tài khoản chưa tất toán. Cần nói rõ “xong” phạm vi nào và ai theo dõi việc còn mở.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi khóa có nguồn cấp, loại đối tượng, phạm vi tổ chức và phiên bản khi cần đối chiếu.
- [ ] Hồ sơ, lịch tiếp nhận, lượt, chỉ định, lịch dịch vụ, công việc và đầu ra có ranh giới riêng.
- [ ] Liên kết đúng chủ thể/lượt có căn cứ đã xác minh; nghi trùng không tự gộp hay chuyển tiền/kết quả.
- [ ] Giữ chỗ có phạm vi, hạn và múi giờ; cam kết kiểm lại quyền, phiên bản và công suất tại nguồn.
- [ ] Điểm chuyển 09:06 gắn đúng hai ACK; CD-I-A/v1 không bị đổi chỉ vì lịch chuyển sang v2.
- [ ] EX-I-A luôn có chủ trong khoảng chờ; thiếu ACK hoặc hết hạn không tự đóng ngoại lệ.
- [ ] Dòng danh sách cũ bị nhận diện và không cấp quyền hành động; thao tác kiểm lại ở nguồn.
- [ ] Vai trò điều phối chỉ xem dữ liệu cần thiết; quyền đọc báo cáo và quyền sửa nguồn được kiểm riêng.
- [ ] Ca chính giữ đúng hai chỉ định lịch sử, một lịch hiệu lực, một hoạt động và một báo cáo/hai phiên bản.
- [ ] Hủy B có quyết định, xác nhận chưa làm, điều chỉnh phí và chứng từ hoàn tách riêng; bản tin mâu thuẫn có đường rà soát.
- [ ] Trước hoàn 1.000.000 = 600.000 + 600.000 − 200.000; sau xác nhận hoàn 1.000.000 = 400.000 + 600.000; không nhầm BH phải thu với thực nhận.
- [ ] Gửi lặp, nguồn đính chính và ảnh chụp khác mốc giữ lịch sử/nhật ký; không thêm phí theo lịch, dòng hoặc phiên bản báo cáo.

## Kết luận

Liên kết đúng trong luồng hình ảnh không phải là cho ba màn hình hiện cùng một chuỗi mã. Đó là chuỗi căn cứ từ yêu cầu có thẩm quyền tới lịch có hiệu lực, công việc có chủ, danh sách đúng quyền và đầu ra đúng nguồn/phiên bản. Khi đổi lịch, hủy hoặc đính chính, hệ thống phải giữ được cả lịch sử lẫn phạm vi còn mở; không biến số lần gửi, bản hiển thị hoặc phiên bản kết quả thành thêm dịch vụ hay thêm tiền.

## Tài liệu tham khảo

Các trang sau đã được mở đối chiếu ở phiên bản **HL7 FHIR R4**. Chúng giúp phân biệt loại tài nguyên và quan hệ, không xác nhận chính sách giả lập, thời lượng, điều kiện tài chính hoặc quyền tại một cơ sở cụ thể.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): tham khảo sự tách biệt giữa yêu cầu dịch vụ với công việc theo dõi và đối tượng đầu ra. Ca A/B của bài là mô hình nghiệp vụ tự chứa, không phải hồ sơ triển khai FHIR hoàn chỉnh.
2. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): tham khảo việc bố trí thời gian/nguồn lực và phản hồi của bên tham gia; thấy chỗ trống không tự bảo đảm được xác nhận. Cơ chế giữ chỗ và điểm chuyển của ví dụ là chính sách giả lập cần đặc tả riêng.
3. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tham khảo theo dõi công việc, chủ thể chịu trách nhiệm, đầu vào/đầu ra và tiến trình. Một dòng danh sách trong giao diện không mặc nhiên tương đương một Task mới.
4. [HL7 FHIR R4 — ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html): tham khảo bản ghi thông tin đầu ra và các liên kết tới ngữ cảnh/yêu cầu. Bài chỉ xét metadata trừu tượng, không chứa ảnh, hướng dẫn thu nhận, vận hành thiết bị hoặc diễn giải chuyên môn.
