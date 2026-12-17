# Quản lý họ tên, ngày sinh và trường hợp thông tin chưa xác định

> **Trọng tâm bài học:** Phân tích cách ghi nhận họ tên, ngày sinh chưa đầy đủ và thay đổi nhân thân mà vẫn nhận diện đúng người bệnh trong từng công việc. **Nguyên tắc cốt lõi:** Giữ mã tham chiếu ổn định, biểu diễn đúng sự chưa biết và chỉ sửa hoặc gộp hồ sơ theo thẩm quyền có lưu vết; thông tin giống nhau không tự chứng minh là cùng người.

## Mục tiêu học tập

- Phân biệt thông tin chưa có, thông tin được khai nhưng chưa đối chiếu và thông tin đã đối chiếu theo quy trình của cơ sở.
- Mô tả dữ liệu ngày sinh đầy đủ, ngày sinh chỉ biết một phần và tuổi ước tính mà không làm mất tính không chắc chắn.
- Thiết kế luồng tạo hồ sơ tạm, bổ sung thông tin, sửa sai và xử lý nghi ngờ trùng hồ sơ.
- Xác định tác động đến lịch hẹn, lượt khám, chỉ định, kết quả, viện phí và đối chiếu quyền lợi bảo hiểm.
- Viết quy tắc nghiệp vụ và tiêu chí kiểm thử bằng dữ liệu giả lập.

## 1. Bối cảnh và phạm vi bài học

Họ tên và ngày sinh giúp nhân viên nhận biết người bệnh, tìm hồ sơ và kiểm tra trước khi thực hiện công việc. Tuy nhiên, cả hai đều có thể thiếu, được cung cấp theo trí nhớ, được ghi theo giấy tờ khác nhau hoặc bị nhập sai. Hai người có thể trùng cả họ tên lẫn ngày sinh; một người có thể có nhiều cách ghi tên. Vì vậy, không dùng cặp thông tin này như một mã định danh duy nhất và không ép nhập dữ liệu giả chỉ để vượt qua kiểm tra bắt buộc của phần mềm.

Bài học tập trung vào phân tích nghiệp vụ quản lý họ tên, ngày sinh và các mức độ chưa xác định trong cơ sở y tế, không lặp lại phương pháp BA nền tảng.

Các mã, tên, ngày tháng, khoản tiền và chính sách dưới đây đều là giả lập để học phân tích nghiệp vụ. Đây không phải quy định pháp luật, điều kiện thanh toán của một bên bảo hiểm cụ thể hay hướng dẫn chẩn đoán, điều trị. Khi triển khai thật, cơ sở phải thống nhất quy trình xác minh, thẩm quyền sửa, thời hạn xử lý và quy tắc của từng hệ thống liên thông.

## 2. Đặt thông tin nhân thân vào đúng đối tượng nghiệp vụ

### 2.1. Những đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài học | Quan hệ với họ tên, ngày sinh |
|---|---|---|
| Hồ sơ người bệnh | Bản ghi nhận diện một người trong phạm vi quản lý của cơ sở | Giữ mã người bệnh ổn định và lịch sử thay đổi nhân thân |
| Lịch hẹn | Dự kiến sử dụng một khung giờ hoặc nguồn lực | Tham chiếu mã người bệnh; thông tin nhận diện có thể được bổ sung trước khi tiếp nhận |
| Lượt khám | Một lần tiếp nhận và xử lý dịch vụ thực tế | Tham chiếu người bệnh và có dữ liệu cần thiết để đối chiếu tại thời điểm tiếp nhận |
| Chỉ định | Yêu cầu thực hiện dịch vụ trong một lượt khám | Có mã riêng, trạng thái riêng; không được định danh bằng họ tên |
| Kết quả | Đầu ra của việc thực hiện một chỉ định | Phải gắn đúng chỉ định và người bệnh; điều chỉnh cần có phiên bản và lưu vết |
| Khoản thu, hoàn hoặc phân bổ viện phí | Ghi nhận số tiền và phần trách nhiệm thanh toán | Có mã giao dịch và liên kết dịch vụ; đổi tên không làm thay đổi số tiền hay chủ thể chịu phí một cách tự động |

Ví dụ: hồ sơ `NB-6301` có lịch hẹn `LH-9101`, sau đó phát sinh lượt khám `LK-7101`, chỉ định `CD-8101` và kết quả `KQ-8201`. Khi sửa lỗi chính tả tên trên `NB-6301`, các mã này vẫn giữ nguyên. Không tạo lượt khám mới chỉ vì người bệnh đã cung cấp đủ ngày sinh; không tạo hồ sơ mới chỉ vì lịch hẹn cũ ghi thiếu dấu.

### 2.2. Mã ổn định và thông tin có thể thay đổi

Mô hình cần tách:

- **Mã người bệnh nội bộ:** tham chiếu ổn định của hồ sơ, ví dụ `NB-6301`.
- **Thông tin nhân thân hiện hành:** tên đang được dùng, ngày sinh và mức độ đầy đủ của chúng.
- **Nguồn và kết quả đối chiếu:** ai khai, ai ghi nhận, đối chiếu với nguồn nào, lúc nào và kết quả ra sao.
- **Lịch sử:** giá trị trước, giá trị sau, lý do, người thực hiện và các xử lý liên quan.
- **Thông tin tạm:** phục vụ nhận diện trong thời gian chưa xác định đầy đủ; không biến nhãn tạm thành tên chính thức.

Mã hồ sơ nội bộ vẫn có thể tồn tại trong hệ thống sau khi gộp trùng. Khi đó, mã cũ phải trỏ tới hồ sơ còn hiệu lực hoặc trạng thái đã gộp, thay vì được tái cấp cho người khác.

## 3. Quản lý họ tên: lưu đúng, tìm được, không kết luận quá mức

### 3.1. Tên hiển thị không đồng nghĩa tên đã được xác minh

Một tên được gõ đầy đủ chưa chắc đã được đối chiếu. Ngược lại, tên chỉ có một thành phần không mặc nhiên là dữ liệu sai. Thiết kế nên tách tối thiểu:

| Thuộc tính gợi ý | Nội dung | Điểm cần làm rõ |
|---|---|---|
| Tên đầy đủ đang sử dụng | Chuỗi tên có dấu theo nguồn ghi nhận | Hiển thị ở đâu, cho phép độ dài bao nhiêu, có hỗ trợ Unicode không |
| Loại tên | Tên được khai, tên đã đối chiếu hoặc nhãn tạm theo danh mục của cơ sở | Không dùng một trường tự do để thay cho mọi trạng thái |
| Tên khác hoặc cách ghi trước đây | Tên không dấu, tên theo giấy tờ khác, tên trước thay đổi nếu có nhu cầu hợp lệ | Không tự coi là người khác; phân quyền xem theo mục đích |
| Nguồn thông tin | Người bệnh, người đại diện, nguồn hồ sơ được phép sử dụng | Ai cung cấp không đồng nghĩa ai xác minh |
| Trạng thái đối chiếu | Chưa đối chiếu, đã đối chiếu, có mâu thuẫn | Không dùng giá trị “đã xác minh” chung cho cả hồ sơ nếu chỉ tên đã được đối chiếu |
| Ngày hiệu lực và lịch sử | Từ khi nào giá trị được sử dụng; lần sửa nào tạo ra nó | Phân biệt ngày thông tin có hiệu lực với thời điểm nhập vào hệ thống |

Có thể tách họ, tên đệm và tên nếu hệ thống liên thông thực sự cần. Không bắt mọi người phải có đủ ba thành phần theo cùng một khuôn tên. Tên đầy đủ gốc cần được bảo toàn để tránh việc ghép lại sai hoặc mất thành phần.

Để tham khảo cấu trúc liên thông, kiểu `HumanName` của FHIR R4 tách tên dạng văn bản, thành phần tên và mục đích sử dụng; cách chia tên cần xét bối cảnh văn hóa. Đây không phải danh mục trạng thái đối chiếu của cơ sở. [HL7 FHIR R4 — HumanName](https://hl7.org/fhir/R4/datatypes.html#HumanName).

### 3.2. Chuẩn hóa để tìm kiếm, không ghi đè dữ liệu gốc

Các bước như bỏ khoảng trắng thừa ở đầu/cuối hoặc tạo khóa tìm kiếm không dấu có thể giúp tìm hồ sơ. Nhưng khóa tìm kiếm chỉ là dữ liệu hỗ trợ, không phải bằng chứng hai hồ sơ thuộc cùng một người.

Ví dụ giả lập:

| Giá trị được ghi nhận | Khóa tìm kiếm minh họa | Cách xử lý |
|---|---|---|
| `Nguyễn Hải An` | `nguyen hai an` | Giữ tên có dấu để hiển thị |
| `NGUYỄN HẢI AN` | `nguyen hai an` | Có thể tìm cùng tập ứng viên; không tự gộp |
| `Nguyen Hai An` | `nguyen hai an` | Hỏi nguồn và đối chiếu nếu cần sửa tên hiện hành |
| `Lê Minh-Kha` | Khóa do quy tắc tìm kiếm quy định | Không tự bỏ dấu nối khỏi tên gốc |

BA cần chốt riêng quy tắc lưu và quy tắc tìm:

1. Ký tự nào được chấp nhận trong tên chính thức, tên được khai và nhãn tạm?
2. Có lưu nguyên văn giá trị được cung cấp trước khi chuẩn hóa hay không, trong phạm vi dữ liệu cần thiết?
3. Chuẩn hóa có làm thay đổi tên in trên phiếu không?
4. Khi có nhiều ứng viên giống nhau, nhân viên phải kiểm tra thêm thuộc tính nào?
5. Nếu không có đủ thông tin để phân biệt, ai nhận việc xử lý và công việc nào được tiếp tục?

Không đặt quy tắc “tên chỉ gồm chữ cái tiếng Việt và khoảng trắng” cho mọi đối tượng. Cũng không cho phép chèn mã hồ sơ, số phòng hay mô tả cá nhân vào tên chính thức để tạo sự khác biệt.

### 3.3. Đổi tên khác với sửa lỗi nhập tên

- **Sửa lỗi nhập:** nguồn đúng đã là `Nguyễn Hải An`, nhưng nhân viên nhập `Nguyễn Hãi An`.
- **Bổ sung tên thật:** hồ sơ ban đầu dùng nhãn tạm vì chưa biết tên; nay đã có thông tin để đối chiếu.
- **Thay đổi tên đang sử dụng:** có thông tin mới cần được ghi nhận theo quy trình của cơ sở.
- **Chưa giải quyết mâu thuẫn:** người bệnh khai một tên, dữ liệu đối chiếu mang tên khác và chưa đủ cơ sở chọn giá trị hiện hành.

Bốn tình huống có thể có thẩm quyền và bằng chứng khác nhau. Không dùng chung thao tác “đổi tên” không yêu cầu lý do. Trong mọi trường hợp, việc thay đổi nhân thân không được xóa dấu vết những công việc trước đó đã tham chiếu hồ sơ.

## 4. Ngày sinh: tách giá trị, độ đầy đủ và độ tin cậy

### 4.1. Ba chiều độc lập

Một trường ngày sinh cần trả lời ba câu hỏi:

1. **Biết tới mức nào?** Đủ ngày/tháng/năm, chỉ tháng/năm, chỉ năm hoặc chưa biết.
2. **Có phải ước tính không?** Ngày hoặc năm được khai cụ thể không đồng nghĩa với dữ liệu ước tính từ tuổi.
3. **Đã đối chiếu chưa?** Một ngày sinh đầy đủ vẫn có thể chưa đối chiếu; thông tin chỉ có năm vẫn có thể đã được đối chiếu với nguồn chỉ ghi năm.

Không gom ba chiều này vào một trạng thái “hợp lệ”. Hợp lệ về cú pháp chỉ có nghĩa là cấu trúc dữ liệu đúng, không chứng minh sự thật của thông tin.

### 4.2. Mô hình dữ liệu tối thiểu minh họa

```text
ThongTinNgaySinh
  doDayDu: DAY | MONTH | YEAR | UNKNOWN
  nam: số nguyên hoặc rỗng
  thang: số nguyên hoặc rỗng
  ngay: số nguyên hoặc rỗng
  laUocTinh: có/không
  trangThaiDoiChieu: CHUA_DOI_CHIEU | DA_DOI_CHIEU | MAU_THUAN
  nguonThongTin: nguồn được phép ghi nhận
  thoiDiemGhiNhan: thời điểm hệ thống tiếp nhận thông tin
  thoiDiemDoiChieu: thời điểm đối chiếu, nếu có
```

Quy tắc liên trường trong mô hình này:

| Độ đầy đủ | Giá trị được có | Giá trị không được tự thêm |
|---|---|---|
| `DAY` | Ngày, tháng, năm tạo thành ngày lịch tồn tại | Không chấp nhận ngày như 31/04 |
| `MONTH` | Tháng và năm | Không tự thêm ngày 01 |
| `YEAR` | Năm | Không tự thêm 01/01 |
| `UNKNOWN` | Không có ngày, tháng, năm | Không điền một ngày mặc định như 01/01/1900 |

Ví dụ `laUocTinh=có` với `doDayDu=YEAR` có nghĩa chỉ biết một năm ước tính, không phải ngày sinh đã biết chính xác. Nếu cơ sở không có nhu cầu nghiệp vụ sử dụng năm suy ra từ tuổi, có thể giữ ngày sinh là `UNKNOWN` và lưu tuổi khai riêng, tránh tạo ra một năm mang vẻ chắc chắn.

Nếu dùng một trường ngày chuẩn để tích hợp với hệ thống khác, vẫn phải có cách bảo toàn độ đầy đủ và cờ ước tính. Không xuất ngày giả rồi làm rơi cờ không chắc chắn. Trường hợp hệ thống nhận không hỗ trợ ngày sinh một phần phải được đưa vào danh sách ngoại lệ tích hợp, không được ngầm chuyển thành ngày chính xác.

Ví dụ chuẩn tham khảo: kiểu `date` trong FHIR R4 hỗ trợ năm, năm–tháng hoặc ngày đầy đủ và không mang múi giờ. Các cờ ước tính, đối chiếu trong mô hình trên vẫn là yêu cầu nghiệp vụ cần ánh xạ riêng. [HL7 FHIR R4 — date](https://hl7.org/fhir/R4/datatypes.html#date).

### 4.3. Tuổi không thay thế ngày sinh

Tuổi luôn gắn với một thời điểm. Thông tin “khoảng 40 tuổi” được ghi nhận ngày 10/05/2026 không phải “sinh ngày 10/05/1986” và cũng không chắc chắn là “sinh năm 1986”.

Nếu cần lưu tuổi được khai hoặc ước tính, nên lưu:

- Giá trị hoặc khoảng tuổi.
- Đơn vị tuổi theo nhu cầu nghiệp vụ, ví dụ năm hoặc tháng.
- Ngày tham chiếu.
- Là tuổi do ai cung cấp và có phải ước tính không.

Tuổi phục vụ một giao dịch phải được tính hoặc đối chiếu tại ngày của giao dịch đó. Không lấy tuổi hiện tại để thay cho tuổi tại lượt khám đã xảy ra trước đây.

Ví dụ: ngày sinh đầy đủ `12/05/2000`; tại ngày tham chiếu `10/05/2026`, tuổi tròn theo năm là 25 vì chưa đến sinh nhật. Đây là phép tính nghiệp vụ, không phải hướng dẫn áp dụng một điều kiện bảo hiểm. Điều kiện nào dùng tuổi, dùng mốc thời gian nào và cần nguồn đối chiếu nào phải được định nghĩa riêng.

### 4.4. Kiểm tra ngày sinh và cảnh báo

Phân biệt ba loại kiểm tra:

- **Lỗi cấu trúc:** ngày không tồn tại, thiếu năm trong khi khai độ đầy đủ `DAY`, hoặc có ngày/tháng khi khai `YEAR`. Chặn lưu cấu trúc sai và chỉ rõ cách sửa.
- **Mâu thuẫn thời gian:** ngày sinh đầy đủ nằm sau ngày tham chiếu của việc đăng ký. Yêu cầu kiểm tra lại; không tự lùi năm hoặc đảo ngày/tháng.
- **Dữ liệu cần xem xét:** tuổi suy ra khác đáng kể với tuổi đã khai, hoặc hai nguồn cho hai ngày sinh khác nhau. Đưa vào luồng giải quyết mâu thuẫn thay vì tự chọn nguồn mới nhất.

Với năm sinh hoặc tháng/năm, việc đối chiếu thời gian phải dựa trên khoảng thời gian có thể xảy ra, không ép coi ngày đầu năm hoặc đầu tháng là ngày thật. Không chặn một người chỉ vì tuổi nằm ngoài khoảng thường gặp mà chưa kiểm tra lỗi nhập và quy trình ngoại lệ.

Giao diện nên hiển thị rõ định dạng, ví dụ `12/05/2000 (ngày/tháng/năm)`. Dữ liệu ngày sinh là ngày lịch, không phải thời điểm trong ngày; chuyển đổi múi giờ không được làm lệch ngày sinh.

## 5. Quy trình tiếp nhận khi thông tin chưa xác định

### 5.1. Không biết tên không đồng nghĩa không có hồ sơ

Một cơ sở có thể phải tiếp nhận người chưa cung cấp được tên hoặc ngày sinh. Phần mềm cần hỗ trợ luồng hồ sơ tạm theo chính sách đã duyệt, thay vì buộc nhân viên bịa dữ liệu.

Hồ sơ tạm tối thiểu có:

- Mã người bệnh ổn định và mã tiếp nhận cần thiết.
- Nhãn tạm phân biệt được giữa các hồ sơ đang sử dụng.
- Trạng thái tên chưa xác định và ngày sinh chưa xác định, hoặc độ đầy đủ thực tế của thông tin đã biết.
- Người tạo, thời điểm tạo và lý do chưa xác định theo danh mục phù hợp.
- Đầu mối hoặc hàng đợi xử lý việc bổ sung, nếu quy trình yêu cầu.
- Cách đối chiếu bằng mã nhận diện nội bộ tại các điểm giao nhận công việc.

Không dùng duy nhất chuỗi `Vô danh` cho nhiều người rồi coi đó là đủ nhận diện. Không suy đoán danh tính từ ngoại hình hoặc từ thông tin của người đi cùng. Nhãn tạm chỉ giúp phân biệt trong vận hành, không khẳng định danh tính.

### 5.2. Luồng nghiệp vụ mẫu

```mermaid
flowchart TD
    A["Tra cứu ứng viên theo thông tin đang có"] --> B{"Đủ căn cứ chọn hồ sơ?"}
    B -->|Có| C["Sử dụng mã hồ sơ đã đối chiếu"]
    B -->|Không| D["Tạo hồ sơ tạm có mã riêng theo quyền"]
    D --> E["Gắn lịch hẹn hoặc lượt khám nếu phát sinh"]
    E --> F["Đưa yêu cầu bổ sung vào hàng đợi"]
    F --> G["Tiếp nhận thông tin mới và đối chiếu"]
    G --> H{"Kết quả đối chiếu?"}
    H -->|Cùng người và không nghi trùng| I["Cập nhật nhân thân có lưu vết"]
    H -->|Nghi đã có hồ sơ khác| J["Mở yêu cầu xem xét trùng, chưa tự gộp"]
    H -->|Mâu thuẫn| K["Giữ trạng thái cần xác minh và người phụ trách"]
    I --> L["Rà soát tác động và thông báo đúng phạm vi"]
    J --> L
    K --> L
    C --> L
```

Luồng này không quy định điều kiện ưu tiên chuyên môn. Trong phạm vi BA, cần làm rõ thiếu thông tin nào chặn chức năng nào và có đường xử lý ngoại lệ được phê duyệt ra sao. Không đặt một chặn toàn hệ thống khiến mọi công việc đều dừng chỉ vì còn thiếu ngày sinh; cũng không cho phép bỏ qua mọi kiểm tra nhận diện vì hồ sơ mang nhãn tạm.

### 5.3. Các tình huống cần tách riêng

| Tình huống | Hướng xử lý nghiệp vụ |
|---|---|
| Người bệnh biết tên, chỉ nhớ năm sinh | Lưu tên được khai và ngày sinh độ đầy đủ `YEAR`; không tự ghi 01/01 |
| Biết ngày sinh đầy đủ nhưng tên đang có mâu thuẫn | Giữ ngày sinh theo trạng thái đối chiếu riêng; mở xử lý mâu thuẫn tên |
| Người bệnh chưa cung cấp được thông tin | Tạo hồ sơ tạm theo quy trình, nhận diện bằng mã được cấp |
| Người đại diện cung cấp thông tin | Ghi nhận nguồn và vai trò người cung cấp; không tự đánh dấu toàn bộ dữ liệu đã đối chiếu |
| Trẻ chưa có tên chính thức | Có hồ sơ riêng và nhãn tạm theo cơ sở; liên kết người đại diện không thay cho danh tính của trẻ |
| Hai trẻ cùng thời điểm tiếp nhận có nhãn tạm tương tự | Mỗi trẻ có mã riêng và cách phân biệt rõ; không dùng riêng tên người đại diện để phân biệt |
| Hệ thống liên thông yêu cầu ngày sinh đầy đủ | Đưa vào ngoại lệ hoặc bổ sung theo quy trình; không tạo ngày sinh giả để gửi thành công |
| Hai hồ sơ có cùng họ tên và ngày sinh | Hiển thị ứng viên để kiểm tra thêm; không tự hợp nhất |

Số liên lạc hoặc thông tin của người đại diện có thể được nhiều người bệnh cùng dùng. Chúng không phải bằng chứng độc lập đủ để kết luận các hồ sơ là một người. Chỉ thu thập dữ liệu cần thiết cho việc xác minh và vận hành đã được cơ sở xác định.

## 6. Bổ sung, sửa sai và gộp hồ sơ là ba nghiệp vụ khác nhau

### 6.1. Bổ sung dữ liệu không làm thay đổi lịch sử một cách âm thầm

Ví dụ hồ sơ `NB-T-6401` ban đầu có nhãn `Người bệnh tạm 6401`, ngày sinh `UNKNOWN`. Sau khi đối chiếu, ghi nhận tên giả lập `Trần Minh Lam`, ngày sinh `09/08/1992`.

Kết quả mong đợi:

- Mã hồ sơ `NB-T-6401` không đổi chỉ vì đã có tên đầy đủ.
- Thông tin hiện hành chuyển sang giá trị mới theo quyền hạn.
- Hệ thống lưu quan hệ giữa nhãn tạm và giá trị được bổ sung trong lịch sử, với quyền xem phù hợp.
- Các đối tượng đang mở tiếp tục tham chiếu đúng mã hồ sơ.
- Phiếu, nhãn hoặc thông điệp đã phát hành được rà soát theo quy trình riêng; không âm thầm làm như chúng đã mang tên mới từ đầu.

Một bản in lại có thể hiển thị dữ liệu hiện hành, nhưng phải phân biệt với tài liệu đã phát hành ở thời điểm trước. Cơ sở cần chốt cách ghi “bản in lại”, phiên bản và thông tin nhân thân tại thời điểm phát hành.

### 6.2. Sửa dữ liệu do nhập sai

Một yêu cầu sửa tối thiểu nên có:

| Nội dung | Ví dụ giả lập |
|---|---|
| Hồ sơ bị tác động | `NB-6301` |
| Trường và giá trị cũ | Tên: `Nguyễn Hãi An` |
| Giá trị đề nghị | `Nguyễn Hải An` |
| Loại sửa | Sửa lỗi nhập |
| Lý do và nguồn đối chiếu | Đối chiếu lại nguồn được cơ sở cho phép |
| Người đề nghị, người phê duyệt nếu có | Mã nhân viên; không dùng tài khoản chung |
| Thời điểm có hiệu lực và thời điểm ghi nhận | Lưu hai mốc nếu quy trình cần phân biệt |
| Đối tượng liên quan cần xem xét | Lịch hẹn đang mở, lượt khám, phiếu đã phát hành, hồ sơ thanh toán đã gửi |

Trường hợp sửa ngày sinh từ một năm ước tính sang ngày sinh chính xác phải thay cả giá trị lẫn độ đầy đủ, cờ ước tính và trạng thái đối chiếu tương ứng. Chỉ sửa ô ngày sinh mà để nguyên cờ “ước tính” hoặc “chưa xác định” sẽ tạo mâu thuẫn.

Không tự giải quyết mâu thuẫn theo nguyên tắc “nguồn đến sau thắng”. Người xử lý cần biết điều gì đã thay đổi, có đủ căn cứ không và tác động tới công việc đang diễn ra.

### 6.3. Gộp hồ sơ trùng

Nếu `NB-T-6401` và `NB-6302` được xác nhận là cùng một người, đó là nghiệp vụ gộp hồ sơ, không chỉ sửa tên của một bên cho giống bên kia.

Quy trình mẫu cần có:

1. Tạo yêu cầu xem xét trùng và ghi lại căn cứ, không gộp ngay từ kết quả tìm kiếm.
2. Kiểm tra quyền xử lý, thông tin mâu thuẫn, lịch hẹn đang mở, lượt khám và tài liệu liên quan.
3. Xác định hồ sơ còn hiệu lực và cách tra cứu mã cũ.
4. Lập kế hoạch chuyển tham chiếu và xử lý các ngoại lệ. Không bỏ qua đối tượng đã khóa hoặc thông điệp đang chờ liên thông.
5. Thực hiện theo thẩm quyền, ghi lại ai quyết định, mã nào hợp nhất và quan hệ sau hợp nhất.
6. Đối soát số lượng đối tượng và số tiền trước/sau. Không để mất lịch hẹn, lượt khám, chỉ định, kết quả hay giao dịch.
7. Có quy trình báo sai gộp và khắc phục được kiểm soát; không hứa một nút hoàn tác đơn giản khi dữ liệu đã được sử dụng tiếp.

Gộp hồ sơ không tự gộp hai lịch hẹn thành một, không tự hủy dịch vụ và không tự cộng khoản thu thành một giao dịch mới. Mỗi đối tượng vẫn có mã và trạng thái riêng. Nếu một người có hai lịch hẹn chồng lấn sau khi gộp, hệ thống cần cảnh báo để người có quyền xử lý lịch hẹn theo quy trình.

Ngược lại, nếu phát hiện hai người đã bị dùng chung một hồ sơ, phải mở vụ việc phân tách và truy tìm từng đối tượng liên quan. Chỉ đổi lại tên không đủ khắc phục nguy cơ gắn sai chỉ định hoặc kết quả.

Trong FHIR R4, `Patient.link` có thể biểu diễn hồ sơ trùng bằng quan hệ `replaced-by` đến hồ sơ thay thế. Quan hệ này không thay cho quyết định xác minh, kế hoạch chuyển tham chiếu hay đối soát nghiệp vụ nêu trên. [HL7 FHIR R4 — Linking Patients](https://hl7.org/fhir/R4/patient.html#links).

## 7. Tác động xuống các khâu vận hành

### 7.1. Lịch hẹn và tiếp nhận

Khi người bệnh cập nhật tên hoặc ngày sinh, màn hình tra cứu lịch hẹn cần tìm được qua mã hồ sơ hiện hành và các liên kết mã đã gộp. Tên cũ có thể hỗ trợ tìm theo quyền được cấp, nhưng không nên phát tán ra mọi danh sách công khai.

Kiểm tra trùng lịch nên dùng mã người bệnh và liên kết hợp nhất, không chỉ so chuỗi họ tên. Một quy tắc giả lập có thể là: cảnh báo khi cùng một người có hai lịch đang hiệu lực giao nhau về thời gian. Quy tắc cho phép ngoại lệ nào, ai được xác nhận và có chặn hay chỉ cảnh báo phải được cấu hình rõ.

Nhận diện tại tiếp nhận không được chỉ hỏi “có phải anh/chị tên An không?” rồi chọn ứng viên đầu tiên. Giao diện cần hỗ trợ nhân viên đối chiếu những yếu tố mà quy trình của cơ sở quy định, tránh lộ thông tin người khác trong kết quả tìm kiếm.

### 7.2. Chỉ định và kết quả

Đổi tên trên hồ sơ không phải bằng chứng rằng một kết quả đang gắn sai người. Cần phân biệt:

- **Sửa thông tin nhân thân:** cùng người, thông tin hiển thị trước đó thiếu hoặc sai.
- **Điều chỉnh thông tin hành chính trên kết quả:** cùng kết quả, cần phát hành phiên bản hoặc bản điều chỉnh theo quy trình.
- **Nghi gắn sai người bệnh/chỉ định:** cần mở vụ việc xác minh liên kết, không được kéo thả kết quả sang hồ sơ khác như sửa một nhãn.

Nếu kết quả `KQ-8201` đã phát hành với tên nhập sai, bản đã phát hành phải còn được truy vết. Bản điều chỉnh, nếu được duyệt, liên kết phiên bản trước, lý do, người có quyền và thời điểm. Việc sửa nhân thân không cho phép tiếp nhận tự sửa nội dung chuyên môn của kết quả.

Cần xác định cách xử lý bản đã gửi cho hệ thống khác: thông điệp điều chỉnh có mã liên kết và phản hồi tiếp nhận; trường hợp gửi lỗi vào hàng đợi xử lý. Không báo “đã sửa tất cả nơi” nếu mới cập nhật dữ liệu tại một cơ sở.

### 7.3. Cấp phát thuốc và giao nhận dịch vụ

Trong phạm vi vận hành, vấn đề là đảm bảo bước giao nhận tham chiếu đúng người và đúng đối tượng nghiệp vụ. Nhân viên có thể cần thấy thông tin nhân thân hiện hành kèm cảnh báo vừa thay đổi để đối chiếu theo quy trình.

Không tự đổi người nhận của một giao dịch đã hoàn tất chỉ vì hai hồ sơ có tên giống nhau. Nếu nghi giao dịch gắn sai người, mở luồng xác minh và điều chỉnh có thẩm quyền. Bài học không quy định thuốc, liều dùng hay quyết định chuyên môn.

### 7.4. Viện phí và bảo hiểm

Tên và ngày sinh có thể là dữ liệu đối chiếu quyền lợi. Tuy nhiên, không suy ra người bệnh được chi trả chỉ vì đã nhập đủ hai trường. Cần lưu trạng thái đối chiếu quyền lợi, căn cứ, thời điểm và phạm vi áp dụng cho dịch vụ theo quy trình được thống nhất.

Ví dụ giả lập cho một dịch vụ `DV-9001`, tổng phí 800.000 đồng:

| Thành phần thanh toán | Phần dự kiến khi chưa đối chiếu xong | Phần đã được chấp nhận sau đối chiếu |
|---|---:|---:|
| Bên bảo hiểm | 600.000 đồng, đang chờ xác nhận | 600.000 đồng |
| Người bệnh | 200.000 đồng dự kiến | 200.000 đồng |
| Bên khác | 0 đồng | 0 đồng |
| Tổng | 800.000 đồng | 800.000 đồng |

Bảng này là một giả định độc lập để kiểm thử, không phải tỷ lệ chi trả áp dụng chung. Hệ thống phải phân biệt “dự kiến”, “đã xác nhận”, “đã thu” và “đã thanh toán”. Trong khi thông tin chưa đối chiếu, việc có được thu tạm hoặc phải chờ là chính sách của cơ sở, không do phần mềm tự suy ra.

Nếu ngày sinh được sửa sau khi đã gửi hồ sơ đối chiếu, có thể cần kiểm tra lại giao dịch liên quan. Kết quả của việc kiểm tra lại phải là một trạng thái hoặc giao dịch điều chỉnh có dấu vết, không phải âm thầm sửa số tiền lịch sử.

Hủy dịch vụ đã thu tiền cũng là nghiệp vụ riêng. Ví dụ người bệnh đã trả 200.000 đồng cho phần của mình trên `DV-9001` rồi dịch vụ bị hủy trước thực hiện: cần xử lý hủy chỉ định/dịch vụ, khoản hoàn người bệnh và phần yêu cầu chi trả của bảo hiểm riêng biệt. Đổi hoặc bổ sung ngày sinh không đồng nghĩa đã hủy dịch vụ, đã hoàn tiền hay đã thu hồi yêu cầu thanh toán.

## 8. Phân quyền, hiển thị và nhật ký

### 8.1. Ma trận quyền gợi ý để thảo luận

Đây là phương án giả lập, không phải phân quyền bắt buộc cho mọi cơ sở.

| Vai trò | Được xem/làm theo phạm vi | Không được mặc nhiên làm |
|---|---|---|
| Nhân viên đặt lịch | Xem thông tin cần đặt lịch, ghi tên/ngày sinh được khai khi tạo yêu cầu | Gộp hồ sơ hoặc tự sửa thông tin đã khóa |
| Nhân viên tiếp nhận | Tra cứu, tạo hồ sơ tạm, bổ sung thông tin theo quy trình | Sửa kết quả chuyên môn hoặc tự kết luận quyền lợi bảo hiểm |
| Người phụ trách dữ liệu người bệnh | Xử lý yêu cầu chỉnh sửa, xem xét trùng và điều phối gộp theo thẩm quyền | Xóa nhật ký hoặc tự điều chỉnh tiền đã thu |
| Bộ phận thực hiện dịch vụ | Xem thông tin cần nhận diện và cảnh báo liên quan trong phần việc được giao | Sửa thông tin nhân thân gốc ngoài quyền |
| Thu ngân/bộ phận bảo hiểm | Xem dữ liệu cần đối chiếu và xử lý khoản thu, hoàn theo thẩm quyền | Sửa ngày sinh để làm cho giao dịch được chi trả |
| Kiểm soát được giao nhiệm vụ | Xem lịch sử cần thiết để rà soát vụ việc | Dùng dữ liệu ngoài phạm vi được giao |

Tài khoản kỹ thuật không nên được mặc định là vai trò nghiệp vụ có quyền xác minh danh tính. Mọi thay đổi qua tích hợp cần biết nguồn và tài khoản hoặc dịch vụ thực hiện.

### 8.2. Hiển thị có mục đích

- Màn hình xử lý hồ sơ có thể cần đầy đủ hơn màn hình xếp hàng.
- Danh sách hẹn công khai không cần hiển thị toàn bộ ngày sinh hoặc lịch sử tên.
- Khi hiển thị `Chưa xác định`, phải phân biệt với ô chưa được nhập do nhân viên bỏ sót.
- Thông báo cho người bệnh hoặc người đại diện về thay đổi thông tin cần tuân theo quy trình và phạm vi liên hệ được phép; không tự gửi cho mọi số điện thoại từng lưu.
- Nhật ký không cần sao chép nguyên bộ hồ sơ nguồn. Nếu cần liên kết bằng chứng, giới hạn quyền xem và thời hạn lưu theo chính sách được phê duyệt.

### 8.3. Nhật ký thay đổi tối thiểu

Một sự kiện chỉnh sửa cần đủ để trả lời: ai làm, làm khi nào, trên hồ sơ nào, trường nào đổi từ gì sang gì, dựa vào nguồn nào, vì sao và có phê duyệt hay không. Các giá trị nhân thân trong nhật ký cũng là dữ liệu nhạy cảm cần phân quyền.

Ví dụ minh họa, không phải định dạng bắt buộc:

```text
SuKien: HC-1201
HoSo: NB-T-6401
Loai: BO_SUNG_NHAN_THAN
Truoc:
  loaiTen = NHAN_TAM
  ten = Người bệnh tạm 6401
  doDayDuNgaySinh = UNKNOWN
Sau:
  loaiTen = TEN_DA_DOI_CHIEU
  ten = Trần Minh Lam
  doDayDuNgaySinh = DAY
  ngaySinh = 1992-08-09
  laUocTinh = không
NguoiThucHien: NV-TN-05
ThoiDiem: 2026-05-10T10:20:00+07:00
LyDo: Bổ sung thông tin đã đối chiếu theo quy trình giả lập
DoiTuongCanRaSoat: LK-7401, CD-8401, KQ-8501
```

Trong ví dụ, việc đưa một đối tượng vào danh sách cần rà soát không có nghĩa đã sửa xong đối tượng đó. Cần trạng thái xử lý riêng, người phụ trách và kết quả đối soát.

Để tránh hai nhân viên ghi đè lẫn nhau, thao tác sửa cần kiểm tra phiên bản hồ sơ hoặc cơ chế tương đương. Nếu dữ liệu đã đổi từ lúc mở màn hình, yêu cầu tải lại và giải quyết xung đột; không âm thầm ghi đè bằng bản cũ.

Khi thiết kế trao đổi lịch sử, có thể tham khảo `Provenance` để mô tả hoạt động tạo/sửa một phiên bản, tác nhân và nguồn liên quan. Nhật ký truy cập và kiểm toán sự kiện còn có mục đích khác; không coi một bản ghi nguồn gốc là đã bao phủ mọi yêu cầu kiểm soát. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html).

## Sản phẩm mẫu: từ hồ sơ tạm đến hồ sơ đã đối chiếu

### Kịch bản và đầu vào

Ngày 10/05/2026, cơ sở giả lập có hai hồ sơ: `NB-T-6401` mang nhãn `Người bệnh tạm 6401`, ngày sinh `UNKNOWN`; `NB-6302` ghi tên giả lập `Trần Minh Lam`, ngày sinh `09/08/1992`, đã đối chiếu. Hồ sơ tạm có đúng một lượt khám `LK-7401`, một chỉ định `CD-8401` và một kết quả `KQ-8501` phiên bản 1 đã phát hành. Không có lịch hẹn hoặc giao dịch tiền trong ca này.

Lúc 10:20, nhân viên tiếp nhận có quyền nhận tên `Trần Minh Lam`, ngày sinh `09/08/1992` cho hồ sơ tạm và đối chiếu theo quy trình giả lập. Lúc 11:00, người phụ trách dữ liệu được ủy quyền xác nhận hai hồ sơ là cùng người và chọn `NB-6302` còn hiệu lực. Lúc 11:30, người có quyền quản lý phát hành kết quả chấp thuận bản điều chỉnh hành chính; không thay nội dung chuyên môn. Các bước này là ba quyết định riêng, không phải một nút “đổi tên và gộp”.

### Bộ quy tắc và đầu ra hoàn chỉnh

| Mã | Điều kiện | Quyết định nghiệp vụ | Đầu ra kiểm chứng được |
|---|---|---|---|
| QT-01 | Thông tin mới đã đối chiếu, chưa có quyết định gộp | Bổ sung nhân thân theo quyền; mở yêu cầu nghi trùng | `NB-T-6401` vẫn giữ mã; tên và ngày sinh mới có nguồn, lịch sử trước/sau; không chuyển kết quả |
| QT-02 | Có quyết định cùng người và hồ sơ còn hiệu lực | Thực hiện gộp có kiểm soát | Mã `NB-T-6401` ở trạng thái đã gộp, tra cứu được tới `NB-6302`; không cấp lại mã cũ |
| QT-03 | Đối soát gộp hoàn tất | Bảo toàn chuỗi tham chiếu | `LK-7401` thuộc người đã hợp nhất; `CD-8401` vẫn thuộc `LK-7401`; `KQ-8501` vẫn thuộc `CD-8401`; mỗi đối tượng chỉ được tính một lần |
| QT-04 | Kết quả phiên bản 1 đã phát hành, có phê duyệt điều chỉnh hành chính | Phát hành phiên bản 2 có liên kết phiên bản trước | Phiên bản 1 vẫn xem được theo quyền; phiên bản 2 ghi lý do, người duyệt, thời điểm; nội dung chuyên môn không bị quyền sửa nhân thân thay đổi |
| QT-05 | Có hệ thống nhận bản phát hành trước đó | Theo dõi thông điệp điều chỉnh riêng | Mỗi nơi nhận có trạng thái chờ/đã tiếp nhận/lỗi; chỉ đóng việc khi đối soát đủ nơi cần xử lý |

**Biên bản cuối ca mẫu:** hồ sơ còn hiệu lực `NB-6302`; mã cũ `NB-T-6401` có liên kết truy nguyên. Số lượt khám trước/sau là 1/1, chỉ định 1/1, kết quả nghiệp vụ 1/1 với hai phiên bản được bảo toàn, lịch hẹn 0/0, giao dịch tiền 0/0. Nhật ký có các sự kiện bổ sung nhân thân, quyết định gộp, thực hiện gộp và điều chỉnh hành chính; mỗi sự kiện ghi mã người thực hiện theo vai trò, thời điểm, lý do và đối tượng liên quan. Chỉ khi các đối soát đạt và nơi nhận cần thiết xác nhận thì vụ việc mới đóng.

**Tiêu chí nghiệm thu Given–When–Then:**

1. **Cho trước** hai hồ sơ chỉ giống tên/ngày sinh, **khi** chưa có quyết định cùng người, **thì** chỉ tạo yêu cầu nghi trùng, không đổi chủ thể của `CD-8401` hoặc `KQ-8501`.
2. **Cho trước** quyết định gộp được duyệt, **khi** thực hiện gộp, **thì** tìm mã cũ vẫn tới hồ sơ còn hiệu lực và các số lượng đối soát giữ nguyên; thất bại ở một bước phải được ghi là ngoại lệ chưa hoàn tất.
3. **Cho trước** kết quả phiên bản 1 đã phát hành, **khi** người có quyền duyệt bản điều chỉnh hành chính, **thì** phiên bản 2 liên kết phiên bản 1, còn truy được bản cũ và không mất liên kết chỉ định.
4. **Cho trước** nhân viên chỉ có quyền đặt lịch, **khi** gọi thao tác gộp hoặc sửa bản kết quả, **thì** hệ thống từ chối thao tác kể cả qua tích hợp và ghi nhận sự kiện bị từ chối theo chính sách kiểm toán.

### Vì sao chọn thiết kế này và xử lý ngoại lệ

- **Tách bổ sung khỏi gộp:** có thông tin đúng hơn chưa chứng minh hai hồ sơ là cùng người, nên tránh chuyển nhầm một chuỗi công việc đang có.
- **Giữ mã và đối soát từng loại đối tượng:** hai phiên bản kết quả không phải hai dịch vụ mới; đếm theo mã nghiệp vụ tránh nhân đôi kết quả hoặc phí.
- **Tách điều chỉnh hành chính khỏi nội dung chuyên môn:** người xử lý nhân thân không có thêm quyền sửa nội dung kết quả chỉ vì đã xác minh tên.
- **Tách hoàn tất nội bộ khỏi hoàn tất liên thông:** sửa trong cơ sở chưa chứng minh nơi nhận đã cập nhật; phản hồi tiếp nhận là bằng chứng đóng việc.

Nếu nguồn mới mâu thuẫn, dừng quyết định gộp và giao người phụ trách xác minh, không chọn nguồn mới nhất một cách tự động. Nếu thông điệp phiên bản 2 gửi lỗi, bản điều chỉnh nội bộ vẫn có lịch sử nhưng vụ việc liên thông ở trạng thái chưa hoàn tất; gửi lại có mã tham chiếu để tránh tạo bản điều chỉnh trùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Điền `01/01/1988` khi chỉ biết năm 1988 | Ngày giả bị dùng để đối chiếu hoặc tính tuổi như ngày thật | Sai: ngày đầy đủ mặc định → Đúng: `YEAR`, năm 1988, ngày/tháng rỗng; xuất dữ liệu giữ độ đầy đủ |
| Chọn hồ sơ có ngày sinh đầy đủ hơn khi có nhiều người trùng tên | Độ đầy đủ không phải bằng chứng đúng người; dễ gắn sai lượt khám | Trả danh sách ứng viên theo quyền, yêu cầu yếu tố đối chiếu được quy định; chưa đủ thì theo luồng hồ sơ tạm |
| Đánh dấu cả hồ sơ “đã đối chiếu” sau khi mới kiểm tra tên | Che mất tình trạng chưa xác định của ngày sinh | Tách trạng thái từng thuộc tính; ví dụ tên đã đối chiếu, ngày sinh `UNKNOWN` vẫn chưa có giá trị |
| Bỏ dấu, dấu nối hoặc ép đủ ba phần ngay trên tên gốc | Làm mất dữ liệu nguồn và sai tên trên tài liệu | Lưu tên gốc phù hợp nguồn; tạo khóa tìm kiếm riêng và không dùng khóa đó để tự gộp |
| Đổi tên hồ sơ cũ rồi xóa hồ sơ trùng | Mất mã truy nguyên, lịch sử và có thể làm rơi chỉ định/kết quả | Dùng quyết định gộp, liên kết mã cũ–mới, đối soát trước/sau; không xóa để thay cho gộp |
| Sửa hồ sơ làm ghi đè kết quả đã phát hành | Mất bằng chứng nội dung từng được cung cấp và vượt quyền nhân thân | Giữ bản phát hành cũ; mở điều chỉnh có thẩm quyền, phiên bản và liên kết trước/sau |
| Sửa ngày sinh rồi coi bảo hiểm đã xác nhận hoặc dịch vụ đã hoàn tiền | Trộn trạng thái nhân thân với trạng thái tài chính; báo hoàn sai | Rà soát yêu cầu quyền lợi, hủy dịch vụ và giao dịch hoàn riêng; chỉ báo đã hoàn khi tiền thực trả được xác nhận |

## Bài thực hành

Các bài 1–4 (tình huống A–D) độc lập, tăng từ biểu diễn dữ liệu đến thiết kế xử lý liên thông. Không cộng tiền, lịch hẹn hoặc hồ sơ giữa các tình huống.

### Bài 1 — Tình huống A: ngày sinh chỉ biết năm và hai người trùng tên

Ngày tham chiếu là 10/05/2026. Kho dữ liệu giả lập có:

| Hồ sơ | Họ tên | Ngày sinh | Trạng thái | Lịch hẹn |
|---|---|---|---|---|
| `NB-A01` | Phạm Minh Khôi | Chỉ năm 1988; không ghi ngày/tháng | Năm được khai, chưa đối chiếu | `LH-A01`, 10:00–10:30 ngày 11/05/2026, đang hiệu lực |
| `NB-A02` | Phạm Minh Khôi | 17/03/1988, đầy đủ | Đã đối chiếu theo quy trình giả lập | Không có |

Một người gọi điện nói đã đặt lịch với tên `Pham Minh Khoi`, chỉ nhớ sinh năm 1988 và muốn thêm lịch 10:15–10:45 ngày 11/05/2026. Không có dữ kiện khác trong cuộc gọi để kết luận người đó thuộc hồ sơ nào.

**Yêu cầu phân tích:**

1. Màn hình tra cứu nên trả lại gì? Có được tự chọn `NB-A02` vì ngày sinh đầy đủ hơn không?
2. Hãy biểu diễn ngày sinh của `NB-A01` mà không điền ngày mặc định.
3. Khi nào có thể kết luận trùng lịch? Khi nào chỉ có thể thông báo đang cần kiểm tra hồ sơ?
4. Nếu sau đối chiếu xác nhận người gọi là `NB-A01`, hai lịch có giao nhau không? Bổ sung trường hợp người gọi là `NB-A02`.

### Bài 2 — Tình huống B: bổ sung hồ sơ tạm, nghi trùng và kết quả đã phát hành

Hồ sơ `NB-BT01` được tạo với nhãn `Người bệnh tạm BT01`, tên chưa xác định, ngày sinh `UNKNOWN`. Hồ sơ có lượt khám `LK-B01`, chỉ định `CD-B01` và kết quả `KQ-B01` đã phát hành phiên bản 1.

Sau đó, người bệnh cung cấp tên giả lập `Võ Thanh Mai`, ngày sinh `22/11/1994`; nhân viên được phép đã đối chiếu theo quy trình giả lập. Tra cứu thấy hồ sơ `NB-B02` cũng có tên và ngày sinh này, nhưng chưa có quyết định xác nhận hai hồ sơ là cùng người.

**Yêu cầu phân tích:**

1. Phân biệt yêu cầu bổ sung thông tin với yêu cầu gộp trùng. Hoạt động nào có thể thực hiện ngay theo quyền, hoạt động nào cần bước quyết định riêng?
2. Chỉ định và kết quả đang có phải giữ những liên kết nào?
3. Nếu sau đó người có thẩm quyền xác nhận cùng người và chọn `NB-B02` làm hồ sơ còn hiệu lực, cần đối soát những gì?
4. Nếu phải điều chỉnh thông tin hành chính trên `KQ-B01`, cần giữ lại gì để xem được phiên bản 1? Có được thay nội dung chuyên môn bằng quyền sửa nhân thân không?

### Bài 3 — Tình huống C: sửa ngày sinh trong lúc đối chiếu và hủy dịch vụ đã thu tiền

Hồ sơ `NB-C01` đang ghi ngày sinh `04/06/2001`; sau đối chiếu phát hiện nhân viên nhập nhầm và giá trị đúng theo nguồn là `06/04/2001`. Đây là sửa lỗi ngày/tháng, không phải hai người khác nhau.

Dịch vụ `DV-C01` chưa thực hiện, phí 800.000 đồng. Thỏa thuận giả lập cho ca này ghi phần người bệnh 200.000 đồng, bên bảo hiểm 600.000 đồng, bên khác 0 đồng. Người bệnh đã trả 200.000 đồng; yêu cầu đối chiếu phần bảo hiểm đang chờ và chưa được thanh toán. Sau đó, người có quyền chấp thuận hủy dịch vụ. Giả định riêng của bài tập: hủy trước thực hiện không có phí hủy và hoàn đủ phần người bệnh đã trả.

**Yêu cầu phân tích:**

1. Sửa ngày sinh cần sự kiện lưu vết nào và có đối tượng nào cần rà soát?
2. Phân biệt trạng thái của dịch vụ, tiền người bệnh đã thu và yêu cầu chi trả bảo hiểm.
3. Sau hủy và hoàn thành xử lý, số hoàn cho người bệnh là bao nhiêu? Có phát sinh khoản hoàn 600.000 đồng cho bảo hiểm không?
4. Nếu mới ghi nhận yêu cầu hoàn mà tiền chưa được trả, giao diện có được hiển thị “đã hoàn” không?

### Bài 4 — Tình huống D: thiết kế lưu ngày sinh một phần, xung đột cập nhật và liên thông

`NB-D01` có tên được khai là `An` (một thành phần), ngày sinh chỉ biết tháng 02/1999, không ước tính, chưa đối chiếu; phiên bản hồ sơ là 7. Quy trình giả lập cho phép tiếp nhận lưu tên một thành phần và ngày sinh một phần, còn nhân viên đặt lịch không được sửa nhân thân đã lưu. Hệ thống nhận X chỉ chấp nhận ngày sinh đầy đủ; không có dữ kiện bổ sung để tạo ngày thật.

Hai nhân viên tiếp nhận cùng mở phiên bản 7: người thứ nhất bổ sung nguồn khai lúc 09:00 và lưu thành phiên bản 8; người thứ hai lúc 09:02 gửi bản sửa còn mang phiên bản 7. Không có lịch hẹn, lượt khám hay giao dịch tiền trong tình huống này.

**Đầu ra cần nộp:** một bản ghi ngày sinh hợp lệ; bảng quyết định bốn hàng cho lưu một phần, gửi X, sửa ngoài quyền và ghi phiên bản cũ; hai tiêu chí Given–When–Then kiểm tra xung đột và không tạo ngày giả. Chỉ rõ trạng thái chờ, người phụ trách xử lý liên thông và bằng chứng để đóng ngoại lệ, không yêu cầu sửa chính sách X.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1 (A):** trả cả hai hồ sơ như ứng viên với thông tin hiển thị đúng quyền. Tên không dấu và cùng năm chỉ hỗ trợ tìm kiếm, không đủ chọn hồ sơ; ngày sinh đầy đủ hơn của `NB-A02` không có nghĩa là đúng người gọi. Với `NB-A01`, lưu độ đầy đủ `YEAR`, năm `1988`, ngày/tháng rỗng, trạng thái chưa đối chiếu; không tạo `01/01/1988`.

Khi chưa xác định người gọi thuộc hồ sơ nào, không kết luận rằng `NB-A01` và `NB-A02` là cùng người. Nếu xác nhận là `NB-A01`, lịch mới giao với `LH-A01` trong khoảng 10:15–10:30, nên kích hoạt quy tắc kiểm tra trùng lịch cho cùng người. Nếu xác nhận là `NB-A02`, riêng dữ liệu đã cho không chứng minh trùng lịch theo người bệnh. Việc còn chỗ theo bác sĩ, phòng hoặc thiết bị là kiểm tra năng lực riêng, chưa có dữ kiện để kết luận.

**Bài 2 (B):** có thể bổ sung thông tin trên hồ sơ tạm theo thẩm quyền, nhưng phải tạo yêu cầu xem xét trùng riêng khi thấy `NB-B02`. Không tự chuyển `CD-B01` hoặc `KQ-B01` chỉ từ một kết quả tìm kiếm giống tên và ngày sinh. Giữ chuỗi người bệnh–`LK-B01`–`CD-B01`–`KQ-B01`; việc đổi tên không tạo lượt khám hay chỉ định mới.

Sau quyết định gộp, phải đối soát mã cũ/mới, lượt khám, chỉ định, kết quả và trạng thái phát hành; kiểm tra mọi lịch hẹn và giao dịch liên quan nếu có. Phiên bản 1 của `KQ-B01` còn truy vết được. Điều chỉnh hành chính cần liên kết phiên bản trước và lý do; quyền sửa nhân thân không cấp quyền sửa nội dung chuyên môn.

**Bài 3 (C):** nhật ký ghi giá trị cũ `2001-06-04`, giá trị mới `2001-04-06`, lý do sửa ngày/tháng, người thực hiện, thời điểm, nguồn đối chiếu và danh sách đối tượng cần rà soát. Bản ghi yêu cầu bảo hiểm đang chờ cần được xử lý theo quy trình điều chỉnh/hủy; không xóa dấu vết yêu cầu đã gửi. Ba trạng thái độc lập là dịch vụ chưa thực hiện/được hủy, tiền người bệnh đã thu/đang hoàn/đã hoàn, và yêu cầu bảo hiểm đang chờ/được hủy hoặc điều chỉnh; sửa ngày sinh không tự chuyển cả ba.

Khi hủy không có phí và hoàn đủ theo giả định: phí còn phải thanh toán của dịch vụ là 0 đồng; hoàn người bệnh 200.000 đồng; phần yêu cầu bảo hiểm 600.000 đồng phải được hủy hoặc điều chỉnh về 0 theo quy trình. Không hoàn 600.000 đồng cho bảo hiểm vì chưa nhận khoản đó. Trước khi hoàn tiền thực tế được xác nhận, trạng thái là đang xử lý hoàn, không phải đã hoàn. Tổng tiền người bệnh đã trả trừ khoản đã hoàn bằng 0 sau khi hoàn tất.

**Bài 4 (D):** lưu `doDayDu=MONTH`, `nam=1999`, `thang=2`, `ngay=rỗng`, `laUocTinh=không`, `trangThaiDoiChieu=CHUA_DOI_CHIEU`; không suy ra ngày 01. Tên `An` được giữ vì chính sách cho phép một thành phần.

| Điều kiện | Kết quả quyết định |
|---|---|
| Tiếp nhận lưu tháng/năm đúng cấu trúc | Chấp nhận trong hệ thống nội bộ và hiển thị “Tháng 02/1999, chưa đối chiếu” |
| Gửi X yêu cầu ngày đầy đủ | Chưa gửi như một ngày chính xác; tạo ngoại lệ chờ bổ sung/giải quyết khả năng liên thông, giao đầu mối dữ liệu phối hợp tích hợp |
| Nhân viên đặt lịch sửa nhân thân đã lưu | Từ chối sửa trực tiếp; cho đường gửi yêu cầu tới tiếp nhận theo quy trình |
| Bản sửa gửi kèm phiên bản 7 khi hiện hành là 8 | Không ghi đè; báo xung đột, tải lại và đối chiếu trước khi lưu mới |

- **Cho trước** hồ sơ hiện hành phiên bản 8, **khi** bản sửa phiên bản 7 gửi đến, **thì** dữ liệu phiên bản 8 còn nguyên và người thứ hai phải rà soát thay đổi mới. Vì ghi đè bằng bản cũ có thể xóa nguồn vừa bổ sung.
- **Cho trước** chỉ biết tháng 02/1999, **khi** chuẩn bị thông điệp cho X, **thì** không sinh ngày `1999-02-01`; ngoại lệ có người phụ trách và trạng thái chưa hoàn tất. Chỉ đóng khi có dữ liệu bổ sung được phép dùng hoặc phương án trao đổi được phê duyệt bảo toàn nghĩa và có bằng chứng X tiếp nhận đúng; việc đặt trạng thái “đã gửi” nội bộ không đủ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao họ tên cùng ngày sinh đầy đủ vẫn không nên là khóa duy nhất của hồ sơ người bệnh?
2. Ngày sinh `MONTH`, cờ ước tính và trạng thái đối chiếu đang trả lời ba câu hỏi khác nhau nào?
3. “Chưa biết ngày sinh” khác gì “ngày sinh bị che do quyền truy cập”? Vì sao không nên hiển thị cả hai là lỗi thiếu dữ liệu?
4. Khi sửa lỗi chính tả tên, có cần cấp lại mã hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định hoặc kết quả không?
5. Tại sao gộp hồ sơ không đồng nghĩa được ghi đè bản kết quả đã phát hành?
6. Có ngày sinh đã đối chiếu có đủ để chuyển phần phí bảo hiểm dự kiến sang “đã thanh toán” không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Không, hai người có thể trùng cả hai thuộc tính, còn một người có thể thay đổi hoặc sửa nhân thân. Cần mã tham chiếu ổn định và quy trình xác minh trước khi gộp để tránh gắn sai công việc.
2. `MONTH` cho biết chỉ biết tháng/năm; cờ ước tính cho biết giá trị có được suy ước hay không; trạng thái đối chiếu cho biết đã kiểm tra với nguồn theo quy trình chưa. Ngày đầy đủ vẫn có thể chưa đối chiếu, nên không gộp ba chiều này.
3. Chưa biết là giá trị chưa được xác định; bị che là người xem không được tiếp cận giá trị. Đánh đồng sẽ khiến nhân viên thu thập lại không cần thiết hoặc hiểu sai hồ sơ; cách phản hồi còn phải tránh tiết lộ trái quyền. Có thể tra các khái niệm `unknown`, `not-asked`, `masked` trong [HL7 DataAbsentReason](https://hl7.org/fhir/R4/codesystem-data-absent-reason.html).
4. Không. Mỗi đối tượng giữ mã riêng và liên kết riêng; sửa tên không tạo lại một lượt khám hoặc kết quả. Tài liệu đã phát hành có thể cần luồng điều chỉnh riêng, không chỉ thay mọi bản hiển thị.
5. Gộp quyết định quan hệ giữa hồ sơ nhận diện, còn kết quả ghi lại đầu ra đã phát hành của một chỉ định. Phải giữ phiên bản cũ và điều chỉnh có thẩm quyền để biết ai đã thấy bản nào, lúc nào.
6. Không. Đối chiếu nhân thân chỉ là một đầu vào; còn căn cứ quyền lợi, phần trách nhiệm được chấp nhận và giao dịch thực nhận. Phân biệt dự kiến, xác nhận và thanh toán giúp không ghi nhận khoản tiền chưa có.

</details>

## 9. Bộ kiểm thử mẫu và quyết định triển khai

### 9.1. Tiêu chí nghiệm thu minh họa

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| NT-01 | Tạo hồ sơ chỉ biết năm 1988 | Ngày/tháng rỗng; hiển thị “Năm sinh 1988”, không hiển thị một ngày đầy đủ |
| NT-02 | Tạo hồ sơ chưa biết ngày sinh | Có trạng thái `UNKNOWN`; không ghi một ngày mặc định vào dữ liệu hay thông điệp xuất |
| NT-03 | Chọn độ đầy đủ `DAY`, nhập 31/04/2001 | Không lưu ngày sai; thông báo lỗi cấu trúc cụ thể |
| NT-04 | Nhập tên chỉ có một thành phần phù hợp nguồn ghi nhận | Không chặn chỉ vì thiếu họ/tên đệm theo mẫu ba phần |
| NT-05 | Tìm tên không dấu trùng nhiều hồ sơ | Trả ứng viên; không tự chọn hoặc tự gộp |
| NT-06 | Hai hồ sơ có cùng tên và ngày sinh đầy đủ | Không tự khẳng định cùng người; cho phép quy trình xem xét trùng |
| NT-07 | Đổi nhãn tạm sang tên đã đối chiếu | Mã người bệnh không đổi; có lịch sử giá trị trước/sau và trạng thái tương ứng |
| NT-08 | Chuyển ngày sinh từ chỉ năm ước tính sang ngày đầy đủ đã đối chiếu | Giá trị, độ đầy đủ, cờ ước tính và trạng thái đối chiếu nhất quán |
| NT-09 | Nhân viên chỉ có quyền đặt lịch đề nghị sửa ngày sinh đã khóa | Không sửa trực tiếp; có đường tạo yêu cầu hoặc hướng dẫn xử lý đúng quyền |
| NT-10 | Hai người sửa cùng phiên bản hồ sơ | Lần ghi sau phát hiện phiên bản đã thay đổi; không âm thầm ghi đè |
| NT-11 | Gộp hồ sơ có hai lịch hẹn chồng lấn | Giữ hai mã lịch và kích hoạt kiểm tra theo người đã hợp nhất; không tự hủy một lịch |
| NT-12 | Sửa tên khi đã có kết quả phát hành | Bản phát hành cũ truy vết được; mọi điều chỉnh có thẩm quyền và liên kết phiên bản |
| NT-13 | Hệ thống nhận không hỗ trợ ngày sinh một phần | Tạo ngoại lệ có thể theo dõi; không xuất ngày giả như ngày chính xác |
| NT-14 | Hủy dịch vụ đã thu phần người bệnh, phần bảo hiểm chưa nhận | Theo dõi hủy dịch vụ, hoàn tiền và hủy/điều chỉnh yêu cầu bảo hiểm riêng; không hoàn khoản chưa nhận |
| NT-15 | Xem màn hình xếp hàng công khai | Không lộ toàn bộ ngày sinh hoặc lịch sử thay đổi nhân thân |
| NT-16 | Gộp xong rồi tìm mã hồ sơ cũ | Tra cứu được quan hệ đến hồ sơ còn hiệu lực, không trả mã đã cấp lại cho người khác |

### 9.2. Những quyết định phải chốt trước khi triển khai

BA cần lấy được câu trả lời nghiệp vụ cụ thể cho các điểm sau, không chỉ một yêu cầu chung “hỗ trợ thông tin chưa rõ”:

- Những trạng thái nào áp dụng độc lập cho tên và ngày sinh? Ai được xác nhận mỗi trạng thái?
- Nguồn nào được dùng để đối chiếu trong từng trường hợp? Thiếu nguồn thì công việc nào tiếp tục, công việc nào chờ?
- Hồ sơ tạm được tạo ở đâu, ai theo dõi bổ sung và khi nào chuyển cấp nếu chưa giải quyết?
- Tên, ngày sinh hiện hành và dữ liệu tại thời điểm phát hành được hiển thị thế nào trên từng loại tài liệu?
- Ai được sửa, ai phê duyệt, trường hợp nào cần hai vai trò khác nhau và ai xử lý yêu cầu khẩn theo quy trình?
- Sau khi sửa nhân thân hoặc gộp hồ sơ, bộ phận nào chịu trách nhiệm từng tác động tới lịch hẹn, kết quả, viện phí và hệ thống liên thông?
- Nếu đối chiếu bảo hiểm chưa xong, số tiền nào chỉ là dự kiến và ai có quyền chấp nhận hoặc điều chỉnh trách nhiệm từng bên?
- Khi liên thông thất bại, ai xử lý hàng đợi, trạng thái nào cho biết chưa đồng bộ xong và điều kiện nào mới được coi là hoàn tất?

## Checklist nghiệm thu

- [ ] Tên gốc có dấu và tên một thành phần theo chính sách được lưu đúng; khóa tìm kiếm không ghi đè tên hiển thị.
- [ ] Bộ thử `DAY`, `MONTH`, `YEAR`, `UNKNOWN` giữ đúng thành phần đã biết; không có ngày mặc định trong dữ liệu hoặc thông điệp xuất.
- [ ] Độ đầy đủ, ước tính, nguồn và trạng thái đối chiếu được kiểm tra độc lập, kể cả dữ liệu chưa biết hoặc mâu thuẫn.
- [ ] Hồ sơ tạm có mã riêng, người phụ trách bổ sung và đường xử lý không bắt bịa tên/ngày sinh.
- [ ] Hai người trùng tên/ngày sinh chỉ tạo ứng viên; gộp phải có quyết định được duyệt và tra cứu được mã cũ sau gộp.
- [ ] Đối soát trước/sau gộp không làm mất hoặc nhân đôi lịch hẹn, lượt khám, chỉ định, kết quả, khoản thu và khoản hoàn.
- [ ] Hai lịch đang hiệu lực giao nhau được kiểm tra lại theo cùng người sau gộp, không tự hủy một lịch.
- [ ] Kết quả đã phát hành còn bản cũ truy vết được; bản điều chỉnh có phiên bản, lý do và đúng quyền, không trao quyền sửa chuyên môn cho tiếp nhận.
- [ ] Thử tài khoản ngoài quyền và bản sửa mang phiên bản cũ đều không thay đổi dữ liệu trái phép; nhật ký và thông tin nhân thân chỉ xem theo phạm vi.
- [ ] Khi hủy dịch vụ đã thu tiền, trạng thái dịch vụ, hoàn người bệnh và yêu cầu chi trả từng bên được đối soát riêng; không hoàn khoản bảo hiểm chưa nhận.
- [ ] Mỗi thông điệp điều chỉnh thất bại hoặc ngày sinh một phần không được nơi nhận hỗ trợ có hàng đợi, người phụ trách và bằng chứng hoàn tất.
- [ ] Màn hình công khai không lộ ngày sinh đầy đủ hoặc lịch sử tên; màn hình được cấp quyền phân biệt chưa biết với không được xem.

## 10. Ghi nhớ

Họ tên và ngày sinh là thuộc tính nhận diện có nguồn, mức độ đầy đủ và lịch sử, không phải khóa định danh tuyệt đối. Khi chưa biết, hãy ghi đúng sự chưa biết. Khi sửa, hãy lưu đúng sự thay đổi. Khi nghi trùng, hãy xác minh trước khi hợp nhất. Mọi lịch hẹn, lượt khám, chỉ định, kết quả và giao dịch viện phí vẫn cần được giữ đúng mã, đúng quan hệ và đúng thẩm quyền xử lý.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức phiên bản FHIR R4 4.0.1 để tham khảo mô hình dữ liệu và liên thông, không thay thế quy trình được duyệt tại cơ sở hoặc quy định viện phí/bảo hiểm tại Việt Nam.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): tra trường `name`, `birthDate`, phân biệt định danh và liên kết hồ sơ trùng bằng `Patient.link`.
2. [HL7 FHIR R4 — Data Types](https://hl7.org/fhir/R4/datatypes.html): tra `HumanName` và kiểu `date` hỗ trợ ngày một phần, không tự thêm ngày/tháng hoặc múi giờ.
3. [HL7 FHIR R4 — DataAbsentReason](https://hl7.org/fhir/R4/codesystem-data-absent-reason.html): tra nghĩa lý do thiếu dữ liệu như chưa biết, chưa hỏi, bị che; cần ánh xạ theo thỏa thuận liên thông.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cách mô tả hoạt động tạo/sửa phiên bản, tác nhân, nguồn và quan hệ với kiểm toán sự kiện.
