# Ghi nhận dịch vụ theo ngày và tránh tính trùng khi chuyển khoa

> **Trọng tâm bài học:** Một lượt nội trú đi qua nhiều khoa có thể tạo nhiều đoạn hiện diện và nhiều bản tin bàn giao, nhưng không vì vậy mà có nhiều đơn vị của cùng một dịch vụ tính theo ngày. **Nguyên tắc cốt lõi:** Giữ một dòng logic cho khóa ngày toàn cơ sở, tách sự kiện cung cấp, phân bổ khoa và phần từng bên chịu; bản gửi lại hoặc phiên bản sửa không tự sinh thêm đơn vị dịch vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định khóa nghiệp vụ của một dòng dịch vụ theo ngày, độc lập với khoa và lần gửi dữ liệu.
2. Dựng dòng thời gian chuyển khoa với thời điểm hiệu lực, thời điểm hệ thống nhận tin và phiên bản.
3. Phân biệt một đơn vị dịch vụ của cả ngày với các phần phân bổ cho khoa.
4. Đối chiếu số lượng và điểm mô phỏng trước, sau một lần chuyển khoa hoặc sửa thời điểm chuyển khoa.
5. Đề xuất trạng thái chờ xử lý khi dữ liệu thiếu, trùng, chồng lấn hoặc đến muộn; không tự suy đoán quyền lợi hay việc đã cung cấp dịch vụ.
6. Chỉ ra ai được ghi nhận, ai được duyệt điều chỉnh và bằng chứng nào phải lưu để giải thích thay đổi.

Bài học thuộc **Vận hành nội trú**, tập trung vào phân tích nghiệp vụ ghi nhận dịch vụ, chuyển khoa và đối chiếu dữ liệu. Mọi người bệnh, khoa, mã dịch vụ, mốc thời gian, điểm giá trị và tỷ lệ trong bài đều **giả lập**. Điểm mô phỏng không phải tiền, biểu giá, mức chi trả bảo hiểm hay căn cứ thu hoặc hoàn ngoài thực tế. Bài không xác định nhu cầu chuyên môn, không hướng dẫn chẩn đoán, điều trị, thực hiện dịch vụ, áp dụng pháp luật hay xử lý tài chính thực tế.

## 1. Những đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong bài | Liên hệ với ghi nhận theo ngày |
|---|---|---|
| Hồ sơ người bệnh | Định danh người giả lập, ví dụ `P-SIM-007` | Một người có thể có nhiều lượt nội trú; không dùng họ tên làm khóa chống trùng |
| Lịch hẹn | Kế hoạch trước khi có hoạt động tiếp nhận thực tế | Đặt lại hoặc gửi trùng lịch hẹn không sinh thêm ngày dịch vụ |
| Lượt nội trú | Phạm vi tiếp nhận, hiện diện và kết thúc lượt, ví dụ `IP-SIM-007` | Trong mô hình này, đây là phạm vi gom các ngày dịch vụ |
| Yêu cầu/chỉ định dịch vụ | Đề nghị cung cấp một dịch vụ với định danh riêng | Chưa phải bằng chứng rằng dịch vụ đã được cung cấp hoặc được tính |
| Xác nhận cung cấp | Sự kiện nghiệp vụ xác nhận đối với một ngày hoặc một lần cụ thể | Là đầu vào được kiểm tra cùng quy tắc danh mục |
| Bản ghi chuyển khoa | Thay đổi đơn vị quản lý và các đoạn hiện diện | Có thể đổi phân bổ nội bộ, không mặc nhiên tăng số lượng dịch vụ |
| Dòng dịch vụ theo ngày | Kết quả tổng hợp hợp lệ cho một mã dịch vụ trong một ngày | Có định danh bền vững và nhiều phiên bản nếu cần sửa |
| Dòng phân bổ khoa | Phần của một dòng ngày được gán cho từng khoa | Các phần phải cộng đúng về dòng ngày; không phải các khoản độc lập để cộng thêm |
| Kết quả | Tài liệu kết quả có định danh, trạng thái và phiên bản riêng | Sửa phiên bản kết quả không mặc nhiên tạo thêm lần cung cấp hoặc thêm dòng ngày |
| Bảng tổng hợp và bản ghi đối chiếu | Ảnh chụp được chốt tại một thời điểm | Phải truy ngược được về phiên bản dòng ngày và quy tắc đã dùng |

Ví dụ: `IP-SIM-007` có hai đoạn hiện diện tại khoa A và khoa B trong một ngày. Điều này chưa đủ để kết luận có hai lượt nội trú, hai ngày dịch vụ hoặc hai lần cung cấp. Từng kết luận cần một quy tắc và bằng chứng riêng.

HL7 FHIR R4 phân biệt thông tin lịch hẹn với lượt tiếp xúc thực tế, đồng thời cho phép biểu diễn việc di chuyển giữa các địa điểm trong vòng đời Encounter. Cách gộp lượt có thể khác nhau giữa các tổ chức. Vì thế, lựa chọn “một lượt nội trú xuyên suốt chuyển khoa” ở đây là **giả định của bài**, không phải cấu trúc bắt buộc cho mọi hệ thống. [Tài liệu Encounter, mục Scope and Usage và Boundaries](https://hl7.org/fhir/R4/encounter.html)

## 2. Hợp đồng nghiệp vụ giả lập trước khi tính theo ngày

### 2.1. Quy tắc của bộ dữ liệu học tập

Danh mục giả lập có hai loại mã, cần xử lý riêng:

| Thuộc tính | `DAY-SIM-01` | `EVENT-SIM-02` |
|---|---|---|
| Đơn vị ghi nhận | Ngày theo lịch của cơ sở giả lập | Lần cung cấp có định danh riêng |
| Điều kiện đầu vào | Có xác nhận hợp lệ gắn với ngày và lượt nội trú | Có sự kiện cung cấp hợp lệ gắn với một lần cụ thể |
| Số lượng trong tình huống | Tối đa 1 đơn vị cho mỗi lượt, ngày, mã và phạm vi đã định | Theo từng lần hợp lệ; không dùng “cùng mã trong ngày” để xóa các lần khác nhau |
| Điểm giá trị | 1.200 điểm cho 1 đơn vị | 300 điểm cho 1 lần |
| Khi chuyển khoa | Không sinh đơn vị ngày thứ hai | Không suy ra có thêm lần cung cấp |
| Phân bổ khoa | Theo số phút hiện diện hợp lệ trong ngày | Theo nguồn cung cấp đã được xác nhận của lần đó |

Các quy tắc bổ sung chỉ áp dụng cho bài này:

- Múi giờ nghiệp vụ là `Asia/Ho_Chi_Minh`; các mốc minh họa có độ lệch `+07:00`.
- Ngày D có cửa sổ từ 00:00 ngày D đến trước 00:00 ngày D+1. Ngày theo lịch khác với một khoảng 24 giờ tính từ lúc tiếp nhận.
- Ngày có xác nhận hợp lệ của `DAY-SIM-01` nhận số lượng 1. Ngày tiếp nhận hoặc kết thúc một phần ngày cũng chỉ dùng quy tắc này nếu xác nhận phù hợp đã có; không tự suy ra từ việc còn tên trên danh sách.
- Một mã dịch vụ theo ngày trong bộ dữ liệu này không được chia thành các “ngày con” có thể thu độc lập theo khoa.
- Tỷ lệ phần từng bên chịu được cố định trong bộ đề. Chưa có dữ liệu tỷ lệ thì để chờ đối chiếu, không mặc định toàn bộ cho người bệnh.
- Phiên bản danh mục, quy tắc ngày, quy tắc phân bổ và dữ liệu phân chia trách nhiệm phải được lưu cùng kết quả tính.
- Đây không phải quy tắc ngày giường, quy tắc làm tròn hoặc quyền lợi bảo hiểm được khuyến nghị cho cơ sở thực tế.

**Điểm cần làm rõ khi khảo sát một hệ thống khác:** “Theo ngày” là ngày lịch, một mốc chốt hành chính hay chu kỳ thời lượng? Quy tắc khác nhau ở ngày đầu, ngày cuối hay khi vắng mặt không? Ai xác nhận đầu vào? Trường hợp nào phải chờ? Nếu chưa có câu trả lời được chủ sở hữu nghiệp vụ xác nhận thì chưa thể tự đặt công thức.

### 2.2. Không đồng nhất hiện diện với việc đã cung cấp

Đoạn hiện diện trả lời “đơn vị nào quản lý lượt trong khoảng nào”. Xác nhận cung cấp trả lời “sự kiện nào làm căn cứ ghi nhận mã dịch vụ”.

Một lượt còn mở tại khoa không tự chứng minh tất cả mã dịch vụ theo ngày đều phát sinh. Ngược lại, một bản tin cung cấp đã đến cũng chưa đủ để chốt nếu không xác định được lượt, ngày, nguồn hoặc trạng thái hiệu lực.

Thiết kế phải phân biệt ít nhất:

- **Chưa có bằng chứng:** chờ xác nhận.
- **Có bằng chứng hợp lệ:** có thể tổng hợp theo quy tắc của bộ dữ liệu.
- **Bản gửi lặp của cùng bằng chứng:** ghi nhận lần nhận, không tăng số lượng.
- **Bằng chứng bị thay thế hoặc hủy:** đánh giá tác động lên dòng ngày bằng một thay đổi có lưu vết.
- **Bằng chứng mâu thuẫn:** đưa vào hàng đợi ngoại lệ, không tự chọn bản có giá trị cao hơn.

## 3. Khóa nghiệp vụ và dữ liệu tối thiểu

### 3.1. Khóa dòng ngày phải vượt qua ranh giới khoa

Khóa nghiệp vụ minh họa cho `DAY-SIM-01`:

```text
daily_key =
  facility_id
  + inpatient_episode_id
  + service_date
  + daily_service_code
  + agreed_service_scope
```

Trong bộ đề, `agreed_service_scope = FACILITY_DAY`: phạm vi cả cơ sở giả lập trong một ngày của một lượt. Trường này là phạm vi đã được định nghĩa trước, không phải một nhãn tự do để từng khoa tạo riêng.

Không đưa các thuộc tính sau vào khóa để “hợp thức hóa” nhiều dòng cùng ngày:

- Khoa hiện tại hoặc khoa gửi bản tin.
- Mã bản tin, tên người nhập hoặc thời điểm nhận.
- Phiên bản danh mục, phiên bản dòng ngày hoặc lần chạy tổng hợp.
- Mã hồ sơ tạm mới sinh sau chuyển khoa.

Các thuộc tính đó vẫn cần được lưu để truy vết, nhưng không phải lý do tạo thêm đơn vị ngày. Nếu một quy tắc mới thật sự cho phép hai phạm vi dịch vụ độc lập, phải có phân loại được duyệt và bằng chứng phù hợp. Không mở rộng phạm vi chỉ để tránh cảnh báo trùng.

Đối với `EVENT-SIM-02`, khóa phải gắn với lần cung cấp được định danh. Hai lần độc lập cùng mã trong một ngày không được loại bỏ chỉ vì trùng ngày.

### 3.2. Bốn lớp định danh cần cùng tồn tại

| Lớp | Ví dụ | Dùng để làm gì |
|---|---|---|
| Bản tin vận chuyển | `MSG-SIM-A-41` | Nhận biết một lần gửi/nhận, ghi nhận gửi lại |
| Bằng chứng nguồn | `CONF-SIM-07/v1` | Biết sự kiện xác nhận nào và phiên bản nào đang có hiệu lực |
| Dòng nghiệp vụ | `DAYLINE-SIM-07` | Giữ cùng một dòng ngày qua các lần tính hoặc sửa |
| Phiên bản dòng | `DAYLINE-SIM-07/v2` | Giải thích chính xác kết quả tại một lần chốt |

Chặn gửi lặp bằng mã bản tin là chưa đủ: khoa A và khoa B có thể dùng hai mã bản tin khác nhau cho cùng ngày của cùng lượt. Khi đó khóa nghiệp vụ vẫn phải dẫn về một dòng ngày.

Ngược lại, chỉ lưu khóa dòng ngày cũng chưa đủ: nếu không lưu bằng chứng và phiên bản nguồn, hệ thống không giải thích được vì sao có dòng, ai sửa và sửa do bản tin nào.

### 3.3. Thuộc tính nên có trong mô hình phân tích

| Nhóm | Dữ liệu cần làm rõ |
|---|---|
| Phạm vi | Cơ sở, định danh hồ sơ hiện hành và tham chiếu cũ, lượt nội trú, phạm vi dịch vụ |
| Thời gian | Ngày dịch vụ, múi giờ, thời điểm hiệu lực, thời điểm ghi nhận, thời điểm chốt |
| Chuyển khoa | Mã chuyển, khoa đi/đến, trạng thái bàn giao, các phiên bản thời điểm, người xác nhận |
| Nguồn cung cấp | Mã xác nhận, nguồn gửi, phiên bản, trạng thái hiệu lực, liên kết yêu cầu nếu có |
| Dòng ngày | Mã dòng, khóa nghiệp vụ, số lượng, điểm đơn vị giả lập, phiên bản quy tắc |
| Phân bổ | Đoạn hiện diện được dùng, phút hợp lệ, tỷ trọng, điểm từng khoa, phương pháp làm tròn |
| Phần từng bên chịu | Mã bên giả lập, tỷ lệ được xác nhận, điểm trách nhiệm, trạng thái đối chiếu |
| Điều chỉnh | Phiên bản trước/sau, lý do, tác động, người đề nghị, người duyệt |
| Kiểm soát | Trạng thái xử lý, mã ngoại lệ, liên kết nhật ký và dấu vết nguồn |

Không cần sao chép toàn bộ nội dung hồ sơ hoặc kết quả chuyên môn vào dòng ngày. Lưu tham chiếu đủ dùng giúp giảm việc nhiều vai trò nhìn thấy thông tin không phục vụ công việc của họ.

## 4. Dòng thời gian chuyển khoa: hiệu lực khác với lúc nhập tin

Giả sử bản chuyển `TR-SIM-07` có hai thời gian:

- `effective_at`: thời điểm chuyển khoa có hiệu lực theo bản ghi được xác nhận.
- `recorded_at`: thời điểm hệ thống tiếp nhận hoặc lưu bản ghi.

Ví dụ, sự kiện hiệu lực lúc 08:00 được nhập lúc 08:15. Ngày dịch vụ và phân bổ dựa vào thời điểm hiệu lực đã được duyệt, không lấy 08:15 thay thế chỉ vì đó là thời điểm máy nhận dữ liệu. Thời điểm nhận vẫn phải giữ để giải thích độ trễ.

### 4.1. Quy ước đoạn thời gian trong bài

Mô hình dùng đoạn nửa kín `[bắt đầu, kết thúc)`:

```text
Khoa A: [2032-04-06T00:00:00+07:00, 2032-04-06T08:00:00+07:00)
Khoa B: [2032-04-06T08:00:00+07:00, 2032-04-07T00:00:00+07:00)
```

Mốc 08:00 là ranh giới bàn giao. Quy ước này tránh tính thời điểm ranh giới vào cả hai đoạn. Đây là quy ước của mô hình nội bộ bài học; không mặc định rằng mọi định dạng trao đổi ngoài hệ thống đều có cùng cách biểu diễn ranh giới.

Đối với ngày mẫu:

- A có 480 phút, B có 960 phút.
- Tổng phút hợp lệ bằng 1.440, không có khoảng hở và không chồng lấn.
- Hai đoạn hiện diện cùng dẫn về **một** dòng ngày.

Nếu lượt chỉ hiện diện một phần ngày, mẫu số phân bổ trong bộ đề là tổng phút hiện diện hợp lệ của ngày đó, không mặc định luôn là 1.440. Quy tắc số lượng ngày vẫn là quy tắc riêng đã nêu ở mục 2. Không suy ra số lượng bằng tổng phút chia 1.440.

### 4.2. Điều kiện phải dừng tự động phân bổ

| Tình huống | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Chồng lấn | A kết thúc 09:00, B bắt đầu 08:00 | Gắn ngoại lệ khoảng 08:00–09:00, chưa phân bổ cuối cùng |
| Khoảng hở chưa giải thích | A kết thúc 08:00, B bắt đầu 10:00 | Chờ làm rõ 120 phút; không tự gán cho khoa đang giữ hồ sơ |
| Thiếu một đầu bàn giao | Có thông báo đến B nhưng chưa có xác nhận nguồn A | Giữ trạng thái chuyển đang đối chiếu |
| Thời điểm đảo chiều | Thời điểm kết thúc trước thời điểm bắt đầu | Từ chối dùng bản ghi đó cho tính toán |
| Lượt hoặc cơ sở không khớp | Bản chuyển dẫn sang lượt khác không có quan hệ đã duyệt | Chờ xác minh phạm vi, không tạo dòng ngày mới để “cho chạy” |
| Mốc đúng 00:00 | Chuyển lúc bắt đầu ngày D | Ngày D không có phút nào của khoa đi nếu đoạn cũ đã kết thúc tại 00:00 |
| Thiếu phút hợp lệ | Tổng thời lượng dùng để phân bổ bằng 0 | Không chia, không tạo tỷ trọng tùy ý |

Trạng thái chưa phân bổ không được che bằng một báo cáo “đã đối chiếu xong”. Có thể giữ một dòng ngày chờ xử lý nhưng phải hiển thị rõ phần nào đã xác nhận, phần nào còn thiếu.

## 5. Luồng ghi nhận và chống tính trùng

```mermaid
flowchart TD
    A["Nhận xác nhận ngày và bản ghi chuyển khoa"] --> B["Kiểm tra lượt, ngày, nguồn và phiên bản"]
    B --> C{"Bằng chứng hợp lệ?"}
    C -- "Không hoặc chưa đủ" --> X["Hàng đợi ngoại lệ có người xử lý"]
    C -- "Có" --> D["Tìm dòng bằng khóa nghiệp vụ cả cơ sở"]
    D --> E{"Dòng ngày đã tồn tại?"}
    E -- "Chưa" --> F["Tạo một dòng ngày dự thảo"]
    E -- "Có" --> G["Liên kết bằng chứng hoặc đề nghị phiên bản mới"]
    F --> H["Kiểm tra đoạn hiện diện và quy tắc"]
    G --> H
    H --> I{"Dữ liệu nhất quán?"}
    I -- "Chưa" --> X
    I -- "Có" --> J["Phân bổ khoa và phần từng bên chịu"]
    J --> K["Đối chiếu tổng và duyệt theo quyền"]
    K --> L["Chốt ảnh chụp có phiên bản"]
    L --> M["Tin đến muộn đi qua luồng điều chỉnh"]
```

### 5.1. Các bước nhìn từ nghiệp vụ

1. **Tiếp nhận nguồn:** nhận bản tin và giữ tham chiếu đến bằng chứng, không coi mỗi bản tin là một đơn vị.
2. **Xác định phạm vi:** kiểm tra mã cơ sở, lượt nội trú, ngày và loại mã dịch vụ.
3. **Phân loại gửi lặp hoặc sửa đổi:** cùng bằng chứng, cùng phiên bản thì không tính lại; phiên bản cao hơn phải đi qua quy tắc thay thế.
4. **Tìm dòng ngày toàn phạm vi:** tra cứu bằng khóa cả cơ sở; không chỉ tìm trong danh sách của khoa đang thao tác.
5. **Kiểm tra mốc chuyển khoa:** dựng tập đoạn có hiệu lực tại lần chốt, phát hiện khoảng hở và chồng lấn.
6. **Tạo hoặc sửa dự thảo:** giữ một dòng logic, cập nhật liên kết nguồn và các phần phân bổ.
7. **Đối chiếu:** tổng số lượng, tổng điểm khoa và tổng phần từng bên chịu phải khớp các bất biến.
8. **Chốt:** lưu phiên bản đã dùng và người duyệt; thay đổi sau đó phải tạo lịch sử điều chỉnh.

Nếu hai khoa gửi gần đồng thời, yêu cầu nghiệp vụ là vẫn chỉ có một dòng logic đang hiệu lực cho một khóa. Đây phải là điều kiện nghiệm thu của thao tác ghi nhận, không chỉ là cảnh báo hiển thị sau khi hai dòng đã được đưa vào tổng.

### 5.2. Các bất biến để kiểm chứng

```text
Với DAY-SIM-01 trong phạm vi bộ đề:

Số dòng logic đang hiệu lực cho một daily_key <= 1
Số lượng ngày đã chấp nhận thuộc {0, 1}
Tổng điểm phân bổ khoa = điểm của dòng ngày
Tổng điểm trách nhiệm các bên = điểm của dòng ngày

Phiên bản mới không phải là một đơn vị dịch vụ mới.
Bản gửi lặp không làm thay đổi số lượng, điểm hoặc phần các bên chịu.
Bảng tổng đang hiệu lực không cộng cả phiên bản cũ và phiên bản thay thế.
```

Số lượng 0 ở đây biểu thị không có dòng được chấp nhận hoặc dòng đã bị loại khỏi tổng hiệu lực, không khuyến khích tạo một dòng “đã cung cấp” khi thiếu căn cứ.

### 5.3. Trạng thái dòng và trạng thái nguồn

Một bộ trạng thái nội bộ minh họa:

| Trạng thái dòng | Ý nghĩa | Có được dùng trong tổng đã chốt? |
|---|---|---|
| Chờ nguồn | Chưa đủ xác nhận hoặc liên kết | Không |
| Dự thảo hợp lệ | Có cơ sở tính nhưng chưa hoàn tất đối chiếu | Chưa |
| Chờ xử lý ngoại lệ | Có xung đột cần người có quyền giải quyết | Không thay thế bản chốt cũ |
| Đã xác nhận | Đã đối chiếu và được duyệt theo luồng giả lập | Có nếu được chọn vào lần chốt |
| Đã chốt | Đã thuộc một ảnh chụp bất biến | Có trong đúng ảnh chụp đó |
| Đã được thay thế | Phiên bản mới được duyệt thay cho phiên bản cũ | Không cộng vào tổng hiện hành, vẫn có trong lịch sử |
| Đã hủy hiệu lực | Không còn được tính theo quyết định có lưu vết | Không, nhưng giữ lịch sử và liên kết điều chỉnh |

Không dùng một trường trạng thái để bao hàm cả “đã cung cấp”, “được tính”, “đã chốt” và “đã thu mô phỏng”. Bốn việc này có vòng đời khác nhau. Dòng đã chốt cũng không chứng minh việc thu đã xảy ra.

## 6. Sản phẩm mẫu: một ngày, hai khoa, một dòng

### 6.1. Dữ liệu đầu vào

Toàn bộ dữ liệu dưới đây là giả lập, dùng cho phép đối chiếu độc lập:

| Thuộc tính | Giá trị |
|---|---|
| Cơ sở | `FAC-SIM-01` |
| Hồ sơ | `P-SIM-007` |
| Lượt nội trú | `IP-SIM-007`, hiện diện đủ ngày mẫu |
| Ngày dịch vụ | `2032-04-06`, `Asia/Ho_Chi_Minh` |
| Mã dịch vụ | `DAY-SIM-01`, 1.200 điểm/đơn vị |
| Phạm vi | `FACILITY_DAY` |
| Xác nhận nguồn | `CONF-SIM-07/v1`, hợp lệ cho ngày mẫu, số lượng đầu vào 1 |
| Quy tắc | Danh mục `CAT-SIM-v1`; quy tắc ngày `DAYRULE-SIM-v1`; phân bổ `ALLOC-SIM-v1` |
| Phần từng bên chịu | Người bệnh giả lập 30%, bên bảo hiểm giả lập 70%, đã xác nhận trong bộ đề |
| Chuyển khoa lúc chốt lần đầu | `TR-SIM-07/v1`, từ A sang B, hiệu lực 12:00 |
| Ngày chốt | Sau khi đã đủ bản ghi cần thiết của ngày mẫu |

**Điểm thiết kế:** Tỷ lệ 30%/70% chỉ là dữ kiện bài tập. Không suy từ tên người bệnh, tên khoa hoặc loại dịch vụ thành quyền lợi thực tế.

### 6.2. Bản chốt đầu tiên

Dùng `TR-SIM-07/v1`:

| Khoa | Đoạn hiện diện | Phút | Phân bổ điểm |
|---|---|---:|---:|
| A | 00:00 đến trước 12:00 | 720 | 600 |
| B | 12:00 đến trước 00:00 ngày sau | 720 | 600 |
| Tổng | Cả ngày | 1.440 | 1.200 |

Dòng `DAYLINE-SIM-07/v1` có số lượng 1, tổng 1.200 điểm:

- Người bệnh giả lập chịu: `1.200 × 30% = 360` điểm.
- Bên bảo hiểm giả lập chịu: `1.200 × 70% = 840` điểm.
- Nếu cần báo cáo chéo khoa và bên chịu: A là 180/420; B là 180/420.
- Đây là phân chia trách nhiệm theo bộ đề, chưa phải bản ghi đã thu, đã gửi yêu cầu chi trả hoặc đã được bên ngoài chấp nhận.

Khi B gửi thêm một bản tin xác nhận cùng ngày với mã vận chuyển khác, luồng phải liên kết nó về dòng logic đã có. Nếu nội dung là bản trùng của cùng căn cứ, tổng vẫn 1.200. Nếu nội dung mâu thuẫn, mở ngoại lệ và giữ bản chốt cũ, không tự cộng thành 2.400.

### 6.3. Điều chỉnh thời điểm chuyển khoa sau chốt

Một bản sửa được duyệt cho biết mốc đúng là 08:00, không phải 12:00:

```text
TR-SIM-07/v2
  replaces: TR-SIM-07/v1
  effective_at: 2032-04-06T08:00:00+07:00
  recorded_at: 2032-04-07T09:00:00+07:00
  reason: Sửa mốc bàn giao hành chính theo bằng chứng giả lập đã duyệt
```

Dòng ngày mới vẫn là `DAYLINE-SIM-07`, nhưng có phiên bản `v2`:

| Thành phần | Bản v1 | Bản v2 | Chênh lệch |
|---|---:|---:|---:|
| Số lượng ngày | 1 | 1 | 0 |
| Điểm khoa A | 600 | 400 | -200 |
| Điểm khoa B | 600 | 800 | +200 |
| Tổng điểm dòng ngày | 1.200 | 1.200 | 0 |
| Người bệnh giả lập chịu | 360 | 360 | 0 |
| Bên bảo hiểm giả lập chịu | 840 | 840 | 0 |

Báo cáo chéo mới, nếu có, là A: 120/280 và B: 240/560. Tổng theo mỗi chiều vẫn khớp.

**Ý nghĩa:** Chỉ có phân bổ nội bộ thay đổi. Không có dịch vụ thứ hai, không tăng phần người bệnh chịu và không tạo giao dịch thu mô phỏng chỉ vì đổi khoa. Việc thay đổi thời điểm có thể gây tác động khác trong một quy tắc khác, nhưng bài này không có quy tắc đó.

### 6.4. Chuỗi bằng chứng để giải thích bản v2

Cần truy được từ một con số 800 điểm của khoa B về:

1. `DAYLINE-SIM-07/v2` và khóa dòng ngày.
2. `CONF-SIM-07/v1` làm căn cứ tồn tại đơn vị ngày.
3. `TR-SIM-07/v2` cùng hai đoạn hiện diện 480/960 phút.
4. `ALLOC-SIM-v1` và công thức phân bổ.
5. `CAT-SIM-v1` và điểm đơn vị 1.200.
6. Dữ liệu phần từng bên chịu đã được chọn tại lần chốt.
7. Đề nghị thay đổi, người duyệt, thời điểm duyệt và ảnh chụp trước đó.

Bản `v1` không bị ghi đè hay xóa. Khi xem “đã biết tại lần chốt đầu”, hệ thống hiển thị 600/600. Khi xem “phiên bản hiện hành đã duyệt”, hệ thống hiển thị 400/800. Giao diện phải ghi rõ đang xem loại nào.

### 6.5. Sản phẩm đầu ra để nghiệm thu

Sau khi bản sửa được duyệt, bộ đầu ra hoàn chỉnh của ca gồm một dòng ngày hiện hành, hai phần phân bổ, hai phần trách nhiệm và chuỗi nguồn dưới đây. Đây là đặc tả dữ liệu nghiệp vụ nội bộ, không phải tài nguyên FHIR hay lệnh thu tiền.

| Thành phần đầu ra | Giá trị cần lưu/quan sát |
|---|---|
| Khóa nghiệp vụ | `FAC-SIM-01 / IP-SIM-007 / 2032-04-06 / DAY-SIM-01 / FACILITY_DAY` |
| Dòng logic/phiên bản hiện hành | `DAYLINE-SIM-07/v2`, số lượng 1, 1.200 điểm; được chọn vào ảnh chụp sau duyệt |
| Nguồn xác nhận | `CONF-SIM-07/v1`, còn hiệu lực; các bản tin lặp liên kết cùng nguồn này |
| Nguồn phân bổ | `TR-SIM-07/v2`; A 480 phút, B 960 phút; `ALLOC-SIM-v1` |
| Chi tiết phân bổ | A 400, B 800; tổng 1.200; các dòng chi tiết không cộng thêm vào dòng gốc |
| Phần từng bên chịu | Người bệnh giả lập 360; bảo hiểm giả lập 840; tổng 1.200; chưa suy ra đã thu |
| Quy tắc được đóng phiên bản | `CAT-SIM-v1`, `DAYRULE-SIM-v1`, `ALLOC-SIM-v1` và dữ liệu tỷ lệ đã xác nhận |
| Liên kết thay thế | `TR-SIM-07/v2 → v1`; `DAYLINE-SIM-07/v2 → v1`; đề nghị, người duyệt và lý do |
| Lịch sử vẫn đọc được | Ảnh chụp đầu: A/B 600/600; ảnh chụp hiện hành: 400/800; cả hai cùng tổng 1.200 |

Tiêu chí Given–When–Then cho chính bộ đầu ra:

| Mã | Given — dữ kiện | When — sự kiện | Then — kết quả quan sát |
|---|---|---|---|
| SP-01 | Nguồn ngày hợp lệ, chuyển khoa v1 và tỷ lệ đã xác nhận | Duyệt lần đầu | Chỉ có một dòng ngày v1; A/B 600/600; phần trách nhiệm 360/840 |
| SP-02 | Dòng ngày đã có; bản tin khác mã nhưng cùng nguồn/ngày/nội dung | Nhận bản gửi lại | Thêm dấu nhận và liên kết nguồn, không tăng số lượng hay tổng điểm |
| SP-03 | v1 đã chốt; bản sửa chuyển khoa 08:00 có đủ căn cứ và người duyệt độc lập | Duyệt thay thế | Dùng v2 với A/B 400/800; giữ lịch sử v1; trách nhiệm vẫn 360/840 |
| SP-04 | Đề nghị sửa sau chốt tạo đoạn chồng lấn hoặc thiếu quyền duyệt | Kiểm tra đề nghị | Chờ xử lý ngoại lệ hoặc từ chối có lý do; không thay ảnh chụp đang hiệu lực |

### 6.6. Vì sao chọn thiết kế này?

1. **Khóa toàn cơ sở thay vì khóa theo khoa:** khoa thay đổi giữa ngày nhưng đơn vị ngày không đổi. Nhờ đó cả bản tin đến trễ và hai bản gửi gần đồng thời đều có cùng đích đối chiếu, thay vì mỗi khoa tạo một khoản độc lập.
2. **Tách hai chiều phân bổ:** khoa nhận phần giải thích nội bộ, còn bên chịu nhận phần trách nhiệm giả lập. Sửa mốc 12:00 thành 08:00 chỉ tác động 600/600 thành 400/800, không có căn cứ đổi 360/840.
3. **Chốt theo phiên bản thay vì ghi đè:** bản tin đến sau có thể sửa hiểu biết về quá khứ, nhưng không được sửa âm thầm con số đã báo cáo. Giữ nguồn, mốc hiệu lực và mốc ghi nhận giúp tái lập từng ảnh chụp và nhận ra bản sửa chưa duyệt.
4. **Ngoại lệ giữ nguyên bản đã duyệt:** phép cộng đúng không chứng minh các đoạn hiện diện đúng. Nhánh SP-04 phải có chủ xử lý và bằng chứng trước khi thay thế, tránh lấy một phép chia tùy ý để che mâu thuẫn.

## 7. Phân bổ và làm tròn không được biến thành tính thêm

Trong bộ đề:

```text
Điểm phân bổ chưa làm tròn của khoa
  = Điểm dòng ngày
  × Phút hiện diện hợp lệ của khoa
  / Tổng phút hiện diện hợp lệ trong ngày
```

Phân bổ không làm thay đổi số lượng ngày. Cũng không lấy tổng điểm phân bổ rồi cộng thêm dòng gốc vào bảng tổng hợp.

### Ví dụ làm tròn độc lập

Một ngày giả lập khác có 1.200 điểm, ba khoa có 481, 479 và 480 phút. Điểm chưa làm tròn lần lượt là:

- A: `1.200 × 481 / 1.440 = 400 + 5/6 ≈ 400,833333`
- B: `1.200 × 479 / 1.440 = 399 + 1/6 ≈ 399,166667`
- C: `1.200 × 480 / 1.440 = 400`

Quy tắc làm tròn của ví dụ: lấy phần nguyên mỗi phần, rồi phân bổ điểm còn thiếu theo phần dư lớn nhất; nếu bằng phần dư thì dùng thứ tự mã khoa cố định đã công bố.

Kết quả là A 401, B 399, C 400; tổng 1.200. Đây chỉ là quy tắc điểm nguyên của bài, không phải quy tắc tiền tệ hay thanh toán.

Nếu vừa cần báo cáo theo khoa vừa cần báo cáo theo bên chịu, không làm tròn mọi ô giao nhau một cách độc lập rồi chấp nhận tổng lệch. Phải xác định chiều đối chiếu, thứ tự phân bổ phần dư và kiểm tra đồng thời các tổng. Nếu bài toán chưa quy định được cách giữ tổng theo cả hai chiều, giữ bảng chéo ở trạng thái chờ xác nhận quy tắc; không đẩy phần chênh lệch tùy ý sang người bệnh.

## 8. Các nhánh ngoại lệ phải kiểm chứng

### 8.1. Hủy một dòng đã có dấu thu mô phỏng

Nhánh này độc lập với `DAY-SIM-01`, không cộng vào tổng của tình huống chính:

- Dòng `EVLINE-SIM-02` của `EVENT-SIM-02` có 300 điểm, phần người bệnh giả lập chịu 100%.
- Bản ghi `RCPT-SIM-02` biểu thị **đã thu mô phỏng** 300 điểm.
- Rà soát phát hiện dòng này được nhập sai, không có xác nhận cung cấp hợp lệ. Người có quyền phê duyệt hủy hiệu lực dòng.
- Cần giữ dòng gốc, lý do hủy, người đề nghị, người duyệt, trạng thái yêu cầu hoàn mô phỏng và liên kết tới `RCPT-SIM-02`.

Đối chiếu sau duyệt hủy:

| Chỉ tiêu riêng của nhánh | Điểm |
|---|---:|
| Điểm dịch vụ hiệu lực | 0 |
| Đã thu mô phỏng trong lịch sử | 300 |
| Nghĩa vụ hoàn mô phỏng đang chờ | 300 |
| Đã hoàn mô phỏng | 0 |

Chỉ khi có bản ghi xác nhận hoàn mô phỏng riêng mới chuyển phần “đang chờ” sang “đã hoàn”. Đổi trạng thái dòng dịch vụ không chứng minh việc hoàn đã xong. Ví dụ chỉ mô tả quan hệ dữ liệu; không thực hiện hay hướng dẫn thu/hoàn thực tế.

### 8.2. Điều chỉnh kết quả không nhân đôi dịch vụ

Giả sử `REPORT-SIM-07/v2` thay thế `REPORT-SIM-07/v1` do sửa thông tin hành chính trong tài liệu kết quả giả lập:

- Giữ cùng định danh tài liệu logic, quan hệ thay thế và tham chiếu lần cung cấp gốc.
- Lưu phiên bản nào được phát hành cho vai trò nào, khi nào; giới hạn truy cập theo nhiệm vụ.
- Không tạo `DAYLINE-SIM-07` mới chỉ vì có kết quả v2.
- Nếu thay đổi kết quả thực sự dẫn tới đề nghị sửa bản ghi dịch vụ, xử lý như một đề nghị riêng có người duyệt, không suy diễn từ số phiên bản kết quả.

Bài không chứa nội dung kết quả chuyên môn và không đánh giá ý nghĩa y khoa của việc sửa.

### 8.3. Hồ sơ trùng và lịch hẹn trùng

- **Hồ sơ trùng:** hai mã hồ sơ dẫn tới cùng người chưa đồng nghĩa hai lượt có thể gộp tự động. Trước hết cần xác minh, phê duyệt và lưu quan hệ định danh. Nếu sau khi đối chiếu xuất hiện hai dòng cho cùng phạm vi ngày, tạo vụ việc xử lý trùng có quyết định giữ/thay thế và tác động đối chiếu; không xóa một dòng âm thầm.
- **Lịch hẹn trùng:** hai lịch hẹn cùng người hoặc cùng khung giờ là vấn đề của kế hoạch và tiếp nhận. Chúng không tự tạo hai đơn vị ngày. Đối chiếu định danh lịch hẹn với lượt thực tế, không lấy số lịch hẹn làm số lượng dịch vụ.
- **Hai lượt độc lập thật sự:** không gộp chỉ vì trùng người và ngày. Cần xác định quan hệ giữa các lượt và phạm vi áp dụng quy tắc trước khi kết luận trùng.

### 8.4. Bản tin đến muộn, sai thứ tự hoặc sửa song song

- Nhận lại phiên bản cũ sau khi v2 có hiệu lực: lưu lần nhận, không lùi về v1.
- Hai bản sửa cùng dựa trên v1 nhưng có nội dung khác nhau: báo xung đột phiên bản, không chọn bản đến sau theo đồng hồ mạng.
- Bản chuyển đến sau chốt: tạo đề nghị tính lại; báo cáo cũ giữ nguyên, báo cáo mới chỉ đổi sau duyệt.
- Thay đổi danh mục trong ngày: không tự tính lại lịch sử bằng danh mục mới nhất. Phải chọn phiên bản áp dụng theo quy tắc hiệu lực đã được xác nhận.
- Kết thúc lượt rồi nhận thêm bằng chứng: kiểm tra tính hợp lệ của nguồn và ngày; không tự mở lại lượt hoặc tạo thêm lượt chỉ để nhận bản tin.

## 9. Quyền truy cập và trách nhiệm bàn giao

Ma trận dưới đây là đề xuất cho môi trường học tập. Quyền thực tế cần được chủ sở hữu nghiệp vụ phê duyệt theo phạm vi và nhiệm vụ.

| Vai trò giả lập | Được làm | Không tự làm |
|---|---|---|
| Người ghi nhận tại khoa | Nhập xác nhận trong phạm vi khoa, xem dòng liên quan, đề nghị sửa | Tạo đơn vị ngày thứ hai để bù phần phân bổ; sửa bản chốt toàn cơ sở |
| Điều phối chuyển khoa | Kiểm tra hai đầu bàn giao, đề nghị và xác nhận mốc theo phân quyền | Thay đổi phần từng bên chịu chỉ vì chuyển khoa |
| Người đối chiếu viện phí mô phỏng | Xem mã dịch vụ, điểm, nguồn, phần trách nhiệm và chênh lệch cần thiết | Sửa nội dung kết quả; coi đủ quyền xem bảng điểm là đủ quyền đọc toàn bộ hồ sơ |
| Người duyệt điều chỉnh | Xem trước/sau, lý do, căn cứ; duyệt hoặc từ chối trong phạm vi được giao | Tự đề nghị rồi tự duyệt cùng một thay đổi nhạy cảm trong bộ đề |
| Bộ phận đối chiếu bảo hiểm giả lập | Xem phần trách nhiệm và dữ liệu tối thiểu phục vụ đối chiếu | Mặc định mọi dịch vụ đều thuộc phạm vi chi trả; sửa quy tắc nguồn |
| Người kiểm tra nhật ký | Xem chuỗi truy vết và quyền truy cập theo nhiệm vụ | Chỉnh sửa dữ liệu nghiệp vụ hoặc xóa dấu vết |

Sau chuyển khoa, không mặc định khoa đi giữ quyền sửa toàn bộ hồ sơ vô thời hạn. Quyền xem lịch sử, đề nghị bổ sung và quyền phê duyệt cần tách riêng; khoa đến cũng không được sửa nội dung xác nhận nguồn của khoa đi mà không qua luồng đã định.

Dấu vết tối thiểu cho thay đổi gồm: tác nhân và vai trò, thời điểm, đối tượng/phiên bản, thao tác, lý do, giá trị trước/sau, kết quả duyệt, nguồn bằng chứng và phạm vi ảnh hưởng. Nhật ký truy cập cần ghi nhận cả việc xem hoặc xuất dữ liệu theo chính sách của môi trường. Không ghi toàn bộ nội dung nhạy cảm vào thông báo lỗi hoặc bản tin cảnh báo.

## 10. Bộ tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra với dữ liệu giả lập | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Cùng xác nhận ngày được gửi lại ba lần | Một dòng logic, số lượng 1; có dấu vết các lần nhận |
| AC-02 | Hai khoa gửi hai mã bản tin khác nhau cho cùng khóa ngày | Một dòng logic; không cộng đôi; nội dung mâu thuẫn thì mở ngoại lệ |
| AC-03 | Chuyển A sang B giữa ngày, đủ căn cứ | Tổng ngày không đổi; tổng phân bổ khoa bằng tổng ngày |
| AC-04 | Chuyển đúng 00:00, đoạn A kết thúc tại đó | Không tính phút ngày mới cho A; không sinh hai đơn vị |
| AC-05 | Hai đoạn hiện diện chồng lấn | Chưa phân bổ cuối cùng; chỉ rõ khoảng cần đối chiếu |
| AC-06 | Sửa mốc chuyển 12:00 thành 08:00 sau chốt trong ca chính | Tạo v2; A 400, B 800; tổng 1.200; trách nhiệm 360/840 không đổi |
| AC-07 | Khoa gửi yêu cầu sửa nhưng không đủ quyền duyệt | Không thay bản hiệu lực; lưu đề nghị hoặc từ chối có lý do |
| AC-08 | Ngày chưa có xác nhận cung cấp hợp lệ | Không tự tạo dòng được chấp nhận từ danh sách hiện diện |
| AC-09 | Một phiên bản kết quả mới cùng lần cung cấp | Không phát sinh thêm dòng ngày |
| AC-10 | Hủy dòng sự kiện có dấu thu mô phỏng 300 điểm | Giữ lịch sử; nghĩa vụ hoàn mô phỏng 300 ở trạng thái chờ, không tự đánh dấu đã hoàn |
| AC-11 | Ba khoa có 481/479/480 phút trong ví dụ làm tròn | Phân bổ 401/399/400, tổng 1.200 |
| AC-12 | Đến lại v1 sau khi v2 đã được duyệt | Không lùi phiên bản hiện hành, không nhân đôi tổng |
| AC-13 | Một yêu cầu ghi nhận ngày được xử lý gần đồng thời từ hai khoa | Kết quả vẫn có tối đa một dòng logic hiệu lực cho khóa |
| AC-14 | Thiếu dữ kiện phần từng bên chịu | Giữ trạng thái chờ đối chiếu; không đẩy toàn bộ cho người bệnh |

Các tình huống trên kiểm tra hợp đồng nghiệp vụ bằng dữ liệu tổng hợp. Không dùng dữ liệu thật hoặc thao tác trên hệ thống thu phí thực tế để thực hành.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa trong yêu cầu |
|---|---|---|
| Lấy khoa làm thành phần chống trùng của dịch vụ toàn ngày | Chuyển khoa tạo thêm dòng hợp lệ giả | Chốt phạm vi cả cơ sở; tách khoa thành các phần phân bổ |
| Đếm số bản tin thay số đơn vị | Gửi lại làm tăng số lượng | Giữ định danh nguồn và khóa nghiệp vụ độc lập |
| Cộng dòng ngày và các dòng phân bổ | Tổng tăng gấp đôi dù từng dòng đúng | Chỉ rõ lớp nào vào tổng, lớp nào là chi tiết giải thích |
| Lấy khoa hiện tại cho mọi ngày quá khứ | Chuyển khoa hôm nay làm đổi báo cáo hôm qua | Dùng đoạn hiện diện và phiên bản được chọn tại lần chốt |
| Dùng lúc nhận tin thay mốc hiệu lực | Phân bổ sai khi nhập chậm | Lưu và hiển thị cả hai thời gian |
| Ghi đè bản chốt | Không giải thích được số đã báo cáo | Ảnh chụp bất biến, phiên bản thay thế và lý do rõ ràng |
| Dùng trạng thái “đã thu” cho mọi mục đích | Hủy dòng nhưng tưởng đã hoàn; nguồn chưa hợp lệ vẫn được tính | Tách trạng thái cung cấp, ghi nhận, chốt và đối chiếu thu mô phỏng |
| Tự lấp khoảng hở hoặc giải quyết chồng lấn | Con số khớp bề ngoài nhưng thiếu căn cứ | Hàng đợi ngoại lệ có chủ xử lý, bằng chứng và trạng thái |
| Lấy tỷ lệ ở thời điểm xem báo cáo để sửa lịch sử | Phần các bên chịu thay đổi không rõ lý do | Lưu dữ liệu và quy tắc đã chọn; thay đổi phải được duyệt riêng |
| Gộp hồ sơ rồi xóa dòng “giống nhau” | Mất quan hệ với bằng chứng và bản thu mô phỏng | Quy trình xác minh, phê duyệt và điều chỉnh có liên kết |

## Bài thực hành

Các bài độc lập, không cộng dồn vào tình huống ở mục 6. Tất cả dùng cơ sở giả lập `FAC-EX-01` nếu đề không chỉ định cơ sở khác; múi giờ `Asia/Ho_Chi_Minh` và phạm vi `FACILITY_DAY`.

### Bài 1. Hai khoa cùng gửi

Ngày `2032-05-03`, lượt `IP-EX-01` có xác nhận hợp lệ cho `DAY-SIM-01`. A quản lý 00:00–06:00, B quản lý 06:00–00:00 ngày sau. Cả A và B gửi một bản tin cho cùng ngày và cùng xác nhận nguồn. Tổng ngày là 1.200 điểm. Phần người bệnh giả lập chịu 25%, bên bảo hiểm giả lập chịu 75%.

Yêu cầu:

1. Viết khóa nghiệp vụ theo phạm vi của bài.
2. Tính số lượng ngày, phân bổ từng khoa và phần từng bên chịu.
3. Chỉ ra bằng chứng cần giữ khi bản tin B đến sau.
4. Cho biết có thể chỉ dựa vào hai mã bản tin khác nhau để chấp nhận hai dòng không.

### Bài 2. Không chọn bừa một mốc

Ngày `2032-05-04`, lượt `IP-EX-02` có A kết thúc lúc 09:00, B bắt đầu lúc 08:00. Cùng ngày đã có xác nhận nguồn hợp lệ cho dịch vụ theo ngày, nhưng chưa có bản chuyển đã được duyệt giải quyết mâu thuẫn. Không có bản chốt trước.

Yêu cầu:

1. Xác định khoảng ngoại lệ.
2. Mô tả trạng thái của dòng và phân bổ.
3. Nêu vai trò cần làm rõ và dữ liệu cần bổ sung.
4. Vì sao không chia đều điểm cho hai khoa để kết thúc đối chiếu?

### Bài 3. Sửa sau chốt nhưng không tăng tổng

Ngày `2032-05-05`, lượt `IP-EX-03` đã chốt một dòng 1.200 điểm, số lượng 1, theo mốc chuyển A sang B lúc 18:00. Sau đó bản sửa được duyệt đổi mốc chuyển thành 06:00. Lượt hiện diện đủ ngày. Phần người bệnh giả lập chịu 20%, bên bảo hiểm giả lập chịu 80%; tỷ lệ và điểm đơn vị không đổi.

Yêu cầu:

1. Tính phân bổ cũ, mới và chênh lệch từng khoa.
2. Tính tổng và phần từng bên chịu trước/sau.
3. Mô tả tối thiểu hai liên kết phiên bản phải lưu.
4. Nếu một tài liệu kết quả cùng lượt cũng có v2, có tự sinh thêm dòng ngày không?

### Bài 4. Thiết kế đối chiếu nhiều loại dòng và một nhánh hủy

Ngày `2032-05-06`, cơ sở `FAC-EX-04`, lượt `IP-EX-04` hiện diện đủ ngày, có A quản lý 00:00–08:00 và B quản lý 08:00–00:00 ngày sau. Không có khoảng hở hoặc chồng lấn. Bộ dữ kiện riêng của bài:

| Dòng/nguồn | Quy tắc và trạng thái đầu vào |
|---|---|
| `DL-EX-04`, nguồn `CONF-EX-04/v1` | Mã `DAY-SIM-01`, một đơn vị/ngày, 1.200 điểm; xác nhận hợp lệ; người bệnh giả lập 40%, bảo hiểm giả lập 60%; phân bổ theo phút |
| `EL-EX-041`, lần cung cấp `EV-EX-041` | Mã `EVENT-SIM-02`, một lần riêng tại A lúc 07:00; 300 điểm; người bệnh giả lập chịu 100%; có nguồn hợp lệ |
| `EL-EX-042`, lần cung cấp `EV-EX-042` | Cùng mã theo lần, một lần riêng tại B lúc 10:00; 300 điểm; người bệnh giả lập chịu 100%; ban đầu được chấp nhận |
| Bản sửa đã duyệt của `EL-EX-042` | Xác nhận lần 042 được xác minh là nhập sai và hủy hiệu lực; có dấu thu mô phỏng 300 điểm gắn dòng này, chưa có xác nhận hoàn mô phỏng |
| Tài liệu và quyền | Kết quả hành chính của lần 041 có v2 thay v1, không đổi lần cung cấp; người ghi nhận B chỉ được đề nghị sửa, không có quyền duyệt hoặc sửa nguồn của A |

Yêu cầu đầu ra:

1. Lập bảng dòng hiện hành sau duyệt hủy: số lượng hiệu lực, điểm và tham chiếu lịch sử; giải thích vì sao hai lần cùng mã không bị gộp như mã theo ngày.
2. Tính tổng điểm hiệu lực, phân bổ A/B và phần người bệnh/bảo hiểm giả lập chịu sau hủy. Tách riêng số đã thu mô phỏng, phần chờ hoàn và phần đã hoàn của dòng 042.
3. Viết bốn tiêu chí Given–When–Then cho gửi lặp nguồn ngày, hủy lần 042, kết quả v2 của lần 041 và yêu cầu tự duyệt của người B.
4. Liệt kê liên kết nguồn/phiên bản và dấu vết quyền cần giữ để người kiểm tra giải thích được tổng. Không mô tả thao tác trên hệ thống thật.

### Tự đối chiếu

<details>
<summary>Gợi ý đáp án bài 1</summary>

Khóa gồm cơ sở giả lập đã xác định, `IP-EX-01`, ngày `2032-05-03`, `DAY-SIM-01`, phạm vi `FACILITY_DAY`. Chỉ có một dòng logic, số lượng 1.

A có 360 phút nên nhận 300 điểm; B có 1.080 phút nên nhận 900 điểm. Tổng bằng 1.200. Người bệnh giả lập chịu 300, bên bảo hiểm giả lập chịu 900. Hai cặp số giống nhau do dữ kiện tỷ lệ tình cờ trùng nhau; phân bổ khoa và phân chia trách nhiệm vẫn là hai chiều khác nhau.

Giữ mã bản tin, định danh/phiên bản xác nhận nguồn, thời điểm nhận và quan hệ với dòng ngày đã có. Hai mã bản tin không chứng minh hai lần cung cấp hoặc hai đơn vị ngày.

</details>

<details>
<summary>Gợi ý đáp án bài 2</summary>

Khoảng 08:00–09:00 chồng lấn 60 phút. Giữ dòng ở trạng thái chờ xử lý ngoại lệ, chưa chốt phân bổ và chưa đưa vào tổng được xác nhận. Không phủ nhận sự tồn tại của xác nhận nguồn, nhưng cũng không coi dữ liệu đã hoàn tất đối chiếu.

Điều phối chuyển khoa cùng các bên được phân quyền cần xác nhận mốc hiệu lực, phiên bản bàn giao, nguồn chứng minh và quyết định được duyệt. Chia đều không giải quyết mâu thuẫn thời gian, không có căn cứ trong quy tắc và có thể che khuất lỗi nguồn.

</details>

<details>
<summary>Gợi ý đáp án bài 3</summary>

Bản cũ: A 18 giờ, 900 điểm; B 6 giờ, 300 điểm. Bản mới: A 6 giờ, 300 điểm; B 18 giờ, 900 điểm. Chênh lệch A -600, B +600; tổng chênh lệch bằng 0.

Cả hai bản đều có số lượng 1, tổng 1.200; người bệnh giả lập chịu 240, bên bảo hiểm giả lập chịu 960. Giữ quan hệ bản chuyển v2 thay v1 và dòng ngày v2 thay v1, kèm ảnh chụp chốt, quy tắc, người duyệt và nguồn. Tài liệu kết quả v2 không tự tạo thêm dòng dịch vụ.

</details>

<details>
<summary>Gợi ý đáp án bài 4</summary>

**Bảng hiện hành sau hủy:**

| Dòng | Số lượng hiệu lực | Điểm hiệu lực | Giữ lịch sử |
|---|---:|---:|---|
| `DL-EX-04` | 1 ngày | 1.200 | Nguồn `CONF-EX-04/v1`, bản chốt và các lần nhận |
| `EL-EX-041` | 1 lần | 300 | Nguồn của `EV-EX-041`; quan hệ kết quả v2 thay v1 |
| `EL-EX-042` | 0 lần | 0 | Bản gốc 300 điểm, quyết định hủy, bản thay thế và dấu thu mô phỏng |

Không cộng số lượng ngày và số lượng lần thành “tổng đơn vị” vì đơn vị đo khác nhau. Có thể cộng điểm trong bộ đề: trước hủy 1.800, sau hủy **1.500 điểm**. Hai lần theo sự kiện được phân biệt bằng mã lần cung cấp; cùng mã/ngày không đủ để loại một lần hợp lệ. Chỉ lần 042 bị loại khỏi tổng do quyết định hủy, không phải do trùng mã.

Phân bổ ngày: A 480/1.440 × 1.200 = 400; B 960/1.440 × 1.200 = 800. Cộng lần 041 tại A thành **A 700, B 800**, tổng 1.500. Người bệnh giả lập chịu 480 + 300 = **780**, bảo hiểm giả lập chịu **720**, tổng cũng 1.500. Phần trách nhiệm hiệu lực không tự chứng minh đã thu.

Riêng dòng 042: đã thu mô phỏng trong lịch sử **300**, chờ hoàn mô phỏng **300**, đã hoàn **0**. Không trừ 300 này thêm một lần nữa khỏi 1.500, vì dòng hiệu lực đã về 0 và hoàn là vòng đời riêng.

| Given | When | Then |
|---|---|---|
| Dòng ngày hợp lệ đã tồn tại | Cùng xác nhận được gửi lại bằng mã bản tin mới | Giữ một dòng/ngày 1.200 điểm, thêm dấu nhận, không tạo đơn vị mới |
| Lần 042 có bản gốc và dấu thu mô phỏng 300 | Quyết định hủy đủ quyền có hiệu lực | Dòng 042 về 0 trong tổng hiện hành; giữ lịch sử, ghi chờ hoàn 300, chưa ghi đã hoàn |
| Lần 041 không đổi, kết quả hành chính có v2 | Phát hành bản thay thế đúng quyền | Giữ dòng 041 300 điểm, không tạo lần hay dòng ngày mới |
| Người B không có quyền duyệt/sửa nguồn A | Yêu cầu tự duyệt hoặc thay nguồn A | Không đổi dữ liệu hiệu lực; lưu đề nghị hoặc từ chối và lý do, chuyển người có quyền |

Chuỗi kiểm tra cần nối khóa ngày → dòng ngày → nguồn xác nhận; dòng ngày → các đoạn A/B và phiên bản quy tắc; dòng 041/042 → định danh lần cung cấp; bản hủy → bản gốc, nguồn bị hủy, người đề nghị/người duyệt và lý do; dòng 042 → dấu thu và yêu cầu hoàn đang chờ. Giữ quan hệ kết quả v2/v1 riêng và nhật ký xem/sửa/duyệt với tác nhân, vai trò, phạm vi, thời điểm, kết quả. Nhờ tách các quan hệ, người đối chiếu giải thích được tổng mà không cần xem nội dung chuyên môn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mỗi khoa chỉ có một dòng” vẫn chưa đủ để chống tính trùng?
2. Khi nào cần xem thời điểm hiệu lực thay vì thời điểm nhận bản tin?
3. Tổng 1.200 điểm có thể khớp nhưng dữ liệu vẫn chưa đủ chốt trong trường hợp nào?
4. Vì sao cần lưu phiên bản danh mục cùng với phiên bản chuyển khoa?
5. Phần một bên phải chịu khác gì với số đã thu mô phỏng từ bên đó?

<details>
<summary>Điểm cần có khi trả lời</summary>

1. Phạm vi chống trùng là cả lượt/ngày/mã/phạm vi đã thống nhất; mỗi khoa một dòng có thể tạo nhiều đơn vị cho cùng một ngày.
2. Khi dựng hiện diện và tính phân bổ theo quy tắc hiệu lực, nhất là tin đến muộn; thời điểm nhận vẫn phục vụ truy vết.
3. Khi có chồng lấn, khoảng hở, thiếu xác nhận nguồn, xung đột phiên bản hoặc chưa rõ phần từng bên chịu. Khớp phép cộng không thay thế tính hợp lệ.
4. Để tái lập được cả căn cứ điểm giá trị lẫn cách phân bổ; dùng bản mới nhất cho mọi lịch sử sẽ làm mất ý nghĩa lần chốt cũ.
5. Phần phải chịu là kết quả phân chia trách nhiệm theo bộ dữ liệu; dấu đã thu mô phỏng là một sự kiện riêng. Cả hai không tự chứng minh việc bên ngoài đã chi trả hay hoàn tất.

</details>

## Checklist nghiệm thu

- [ ] Đã định nghĩa “ngày”, múi giờ, phạm vi lượt và quy tắc ngày đầu/cuối.
- [ ] Đã phân biệt mã theo ngày với mã theo lần, có căn cứ cung cấp riêng.
- [ ] Khóa dòng ngày không thay đổi khi chuyển khoa hoặc gửi lại dữ liệu.
- [ ] Đã tách bản tin, bằng chứng nguồn, dòng logic và phiên bản.
- [ ] Dòng thời gian dùng mốc hiệu lực có nguồn; ranh giới được quy định rõ.
- [ ] Đã phát hiện và giao người xử lý khoảng hở, chồng lấn, thiếu bàn giao.
- [ ] Tổng phân bổ khoa và tổng phần các bên chịu cùng khớp dòng ngày.
- [ ] Làm tròn có quy tắc giữ tổng; không chuyển chênh lệch tùy ý cho người bệnh.
- [ ] Bản chốt cũ còn truy được; chỉ phiên bản hiện hành được chọn vào tổng hiện hành.
- [ ] Có luồng sửa sau chốt, hủy hiệu lực và đối chiếu hoàn mô phỏng riêng.
- [ ] Hồ sơ trùng, lịch hẹn trùng và phiên bản kết quả không tự nhân đôi dịch vụ.
- [ ] Quyền ghi nhận, quyền xem, quyền đề nghị sửa và quyền duyệt đã được tách.
- [ ] Bài kiểm thử dùng hoàn toàn dữ liệu tổng hợp, không phát sinh thao tác thu/hoàn thật.

## Ghi nhớ

**Kết luận:** Chống tính trùng khi chuyển khoa bắt đầu từ việc xác định đúng “một đơn vị dịch vụ thuộc phạm vi nào”. Dòng ngày giữ định danh ổn định; khoa là chiều phân bổ; bản tin là phương tiện đưa bằng chứng đến; phiên bản là cách giải thích thay đổi. Chỉ chốt khi cả căn cứ, thời gian, tổng phân bổ và phần từng bên chịu đều được đối chiếu rõ ràng.


## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của HL7 FHIR R4, dùng để tham khảo cách phân tách dữ liệu. Công thức điểm, khóa nghiệp vụ, trạng thái nội bộ và chính sách phân bổ trong bài là mô hình học tập, không phải quy tắc FHIR bắt buộc.

1. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): tham khảo ranh giới giữa lịch hẹn, lượt thực tế, di chuyển địa điểm và sự khác biệt về cách tổ chức lượt.
2. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): mô tả dữ liệu cung cấp làm đầu vào cho xử lý ghi nhận và phân bổ; bản thân ChargeItem không phải giao dịch chuyển tiền. Điều này hỗ trợ việc tách bằng chứng cung cấp khỏi dấu thu mô phỏng trong bài.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo quan hệ giữa phiên bản dữ liệu với hoạt động tạo/sửa, nguồn và tác nhân. Phù hợp để diễn giải vì sao một phiên bản dòng ngày được hình thành.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký sự kiện và truy cập, bổ sung cho dấu vết nguồn. Không dùng lịch sử phiên bản đơn thuần để thay thế toàn bộ nhu cầu kiểm tra truy cập.
