# Xây dựng runbook, quy trình xử lý sự cố và kế hoạch duy trì ứng dụng

> **Trọng tâm bài học:** Biến bằng chứng về ứng dụng Python thành nhánh runbook, quyết định sự cố và kế hoạch bảo trì có người chịu trách nhiệm. **Nguyên tắc cốt lõi:** Tách giả thuyết, đề xuất, phê duyệt và phục hồi; chỉ kết luận trong phạm vi bằng chứng, không xem tài liệu hay phiếu duyệt là quyền tự thực thi.

## Mục tiêu học tập

Ứng dụng Python được phát hành thành công vẫn cần người chịu trách nhiệm vận hành: ai nhận cảnh báo, dựa vào bằng chứng nào để chọn hướng khôi phục, ai được duyệt thay đổi và bàn giao ra sao khi chưa xử lý xong. Bài học này xây dựng bộ tài liệu đó cho ứng dụng có API, công cụ dòng lệnh, cơ sở dữ liệu và tác vụ nền.

Sau bài học, người học có thể:

- Viết runbook có điều kiện áp dụng, nhánh quyết định, bằng chứng đầu ra và điểm dừng rõ ràng.
- Phân biệt phục hồi dịch vụ, tìm nguyên nhân và xử lý nguyên nhân lâu dài.
- Lập kế hoạch bảo trì theo rủi ro, khả năng khôi phục và người sở hữu.
- Bàn giao một sự cố còn mở mà không biến giả thuyết thành kết luận hoặc đề xuất thành việc đã làm.

**Phạm vi an toàn:** toàn bộ tên ứng dụng, phiên bản nội bộ, lỗi, số liệu, người phụ trách và hồ sơ bên dưới đều được tạo riêng cho bài học. Đây là diễn tập trên giấy với dữ liệu tổng hợp ngoại tuyến do nhóm học sở hữu. Không có máy chủ đích, địa chỉ dịch vụ hay tài khoản thật. Chỉ đọc và đối chiếu các bản ghi đã cho; không tái tạo lỗi trên hệ thống, gửi yêu cầu mạng, chạy lệnh vận hành, cài gói, đổi cấu hình, phát lại tác vụ hay thực hiện thay đổi. Không liên hệ bên thứ ba và không thu thập bí mật hoặc dữ liệu cá nhân. Các phiếu phê duyệt trong ví dụ cũng chỉ là dữ liệu diễn tập, không cấp quyền cho hành động thật.

## 1. Bốn tài liệu giải quyết bốn nhu cầu khác nhau

| Tài liệu | Câu hỏi chính | Đầu ra cần có |
|---|---|---|
| Runbook | Khi gặp triệu chứng đã biết, người trực làm theo nhánh nào? | Điều kiện vào, bằng chứng cần đọc, quyết định, điều kiện dừng |
| Quy trình xử lý sự cố | Nhiều người phối hợp thế nào khi ảnh hưởng đang diễn ra? | Vai trò, mức độ, mốc cập nhật, quyền phê duyệt, tiêu chí phục hồi |
| Kế hoạch bảo trì | Làm gì trước khi suy giảm hoặc lỗi quay lại? | Hạng mục có chủ sở hữu, hạn, kiểm chứng và đường lui |
| Kế hoạch duy trì/khôi phục | Nếu thành phần hoặc người phụ trách vắng mặt, dịch vụ tiếp tục ra sao? | Phụ thuộc tối thiểu, người dự phòng, mục tiêu phục hồi, bằng chứng diễn tập |

Runbook không phải nhật ký sự cố. Runbook chứa cách ra quyết định có thể tái sử dụng; nhật ký ghi lại những gì thực sự quan sát và quyết định trong một lần cụ thể. Tương tự, một danh sách “nâng cấp thư viện mỗi tháng” chưa phải kế hoạch bảo trì nếu không có tiêu chí tương thích, người duyệt và cách xác nhận sau bảo trì.

Một bước mơ hồ như “kiểm tra ứng dụng, nếu lỗi thì khởi động lại” có ba thiếu sót: không nêu thế nào là lỗi, không giới hạn tác động, không yêu cầu kiểm chứng. Trong bài này, bước tốt sẽ là: “Đối chiếu hồ sơ phiên bản với hợp đồng cấu hình. Nếu thiếu khóa bắt buộc đúng với mã lỗi đã ghi, lập đề xuất thay đổi theo nhánh cấu hình; nếu hồ sơ không khớp phiên bản thì dừng và chuyển chủ sở hữu ứng dụng.” Không suy ra quyền thay đổi từ việc đọc được tài liệu.

## 2. Lập bản đồ ứng dụng trước khi viết runbook

Ứng dụng giả lập **BaoCao Demo** gồm các thành phần sau:

```text
Công cụ dòng lệnh       API báo cáo qua WSGI hoặc ASGI
          \              /
           Hợp đồng nghiệp vụ và định dạng báo cáo
                    |
             Cơ sở dữ liệu
                    |
        Hàng đợi và worker xuất báo cáo nền
```

Sơ đồ chỉ mô tả quan hệ logic. Không phải mọi triển khai đều dùng đồng thời WSGI và ASGI; hồ sơ của từng bản phát hành phải chỉ rõ lựa chọn thực tế. Một API trả phản hồi được chưa chứng minh CLI dùng cùng môi trường, worker xử lý được dữ liệu cũ hoặc kết quả báo cáo đúng hợp đồng.

### 2.1. Hồ sơ phát hành tối thiểu

Đối với mỗi bản phát hành, cần biết một **bộ tương thích**, thay vì chỉ biết số phiên bản mã nguồn:

| Thành phần | Thông tin lưu trong hồ sơ đã được duyệt | Lý do vận hành |
|---|---|---|
| Ứng dụng | Mã bản dựng, mã nguồn tương ứng, định danh hiện vật | Biết đang so sánh đúng mã nào |
| Python | Nhánh/phiên bản cụ thể và nền tảng đích của bản dựng | Phân biệt lỗi môi trường với lỗi ứng dụng |
| Phụ thuộc | Danh mục phiên bản trực tiếp và bắc cầu, định danh bộ phụ thuộc | Không bỏ sót thư viện gián tiếp thay đổi |
| Cấu hình | Phiên bản hợp đồng, tên khóa không nhạy cảm, kiểu và quy tắc bắt buộc | Phát hiện lệch hợp đồng, không chép giá trị bí mật |
| Web server | Loại giao diện WSGI/ASGI, bản dựng server, chính sách vòng đời | Tách trạng thái tiến trình khỏi khả năng phục vụ |
| Dữ liệu | Phiên bản schema và ma trận tương thích lùi | Biết bản cũ còn đọc được dữ liệu hiện tại không |
| Tác vụ nền | Phiên bản thông điệp, bản dựng worker và chính sách thử lại đã duyệt | Tránh coi khôi phục API là khôi phục toàn hệ thống |
| Kiểm chứng | Báo cáo kiểm thử nghiệp vụ, hợp đồng API, CLI và worker | Có căn cứ để chấp nhận hoặc từ chối một phương án |

Ở Python 3.12, `venv` gắn với một Python nền và có tập gói riêng; tài liệu chính thức không xem môi trường ảo là thứ có thể di chuyển hoặc sao chép tùy ý. Vì vậy hồ sơ khôi phục cần mô tả môi trường có thể tái tạo, không chỉ ghi “đã giữ thư mục môi trường cũ”. Bài học không yêu cầu tạo hay di chuyển môi trường. [Tài liệu Python 3.12 về venv](https://docs.python.org/3.12/library/venv.html).

Tài liệu pip phân biệt ghim phiên bản, kiểm tra hash và lưu bộ wheel phục vụ cài đặt lặp lại. Bộ wheel có mã biên dịch có thể phụ thuộc hệ điều hành và kiến trúc. Khi thiết kế hồ sơ, cần lưu cả nền tảng đích và định danh hiện vật; một danh sách tên gói không chứng minh khả năng khôi phục trên nền tảng khác. Hash hỗ trợ đối chiếu hiện vật, không thay thế kiểm thử nghiệp vụ. [pip: Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/).

### 2.2. Định nghĩa “khỏe” theo kết quả công việc

Tách ít nhất bốn mức quan sát:

1. **Tiến trình tồn tại:** chỉ cho biết tiến trình chưa kết thúc.
2. **Khởi tạo hoàn tất:** tài nguyên bắt buộc đã sẵn sàng theo hợp đồng triển khai.
3. **Chấp nhận công việc:** API/CLI/worker có thể tiếp nhận đầu việc hợp lệ.
4. **Hoàn thành đúng:** kết quả đúng kiểu, đúng nghiệp vụ, trong thời gian chấp nhận được và không bỏ sót trạng thái liên quan.

Với ASGI Lifespan phiên bản 2.0, có thông điệp báo khởi tạo hoàn tất và báo khởi tạo thất bại. Đặc tả còn phân biệt trường hợp ứng dụng không hỗ trợ lifespan. Vì vậy không mặc định mọi lỗi lúc khởi tạo đều có cùng hành vi hoặc mọi ứng dụng ASGI đều cung cấp cùng tín hiệu; runbook phải khớp server, framework và cấu hình đã xác nhận. [Đặc tả ASGI Lifespan](https://asgi.readthedocs.io/en/stable/specs/lifespan.html).

Trong diễn tập này, trạng thái tiến trình không được dùng làm bằng chứng duy nhất để đóng sự cố. Người học chỉ đối chiếu các báo cáo sẵn có, không tạo thêm phép thử hoặc yêu cầu đến dịch vụ.

## 3. Thiết kế một runbook có thể bàn giao

### 3.1. Cấu trúc chuẩn của một runbook vận hành

Một runbook tốt phải đọc được khi người trực đang chịu áp lực. Đặt điều kiện vào và điểm dừng ở đầu, không giấu trong phần ghi chú cuối tài liệu.

```text
Mã runbook: RB-REPORT-REGRESSION
Mục đích: Phân loại hồi quy cấu hình hoặc phụ thuộc của chức năng báo cáo.
Chủ sở hữu: Vai trò phụ trách ứng dụng; có vai trò dự phòng.
Phiên bản tài liệu: 1; phải nêu ngày rà soát và phạm vi phiên bản áp dụng.
Áp dụng: Triệu chứng khớp hồ sơ; có đủ bộ phát hành và bằng chứng được phép đọc.
Không áp dụng: Nghi ngờ sự cố dữ liệu, phạm vi chưa rõ, hồ sơ sai phiên bản.
Đầu vào: Mã sự cố, cửa sổ quan sát, bản dựng, báo cáo ảnh hưởng, mã bằng chứng.
Quyền: Diễn tập chỉ đối chiếu tài liệu; mọi thay đổi thật nằm ngoài phạm vi.
Các nhánh: Cấu hình / phụ thuộc / chưa phân loại.
Điều kiện đề xuất: Có phương án, rủi ro, tương thích và tiêu chí kiểm chứng.
Điểm dừng: Thiếu quyền, thiếu bằng chứng, vượt phạm vi hoặc xuất hiện rủi ro mới.
Đầu ra: Phân loại có mức tin cậy, đề xuất hoặc lý do dừng, bản bàn giao.
Điều kiện đóng: Bằng chứng phục hồi đủ, người chịu trách nhiệm chấp nhận.
```

Phần “phạm vi phiên bản” phải đủ cụ thể để người khác từ chối áp dụng sai. Một runbook dành cho hợp đồng cấu hình `cfg-12` không tự động áp dụng cho `cfg-13`. Khi đổi cấu trúc thông điệp, schema hoặc cách khởi tạo ứng dụng, cần xét lại cả runbook liên quan.

### 3.2. Mỗi bước cần đầu vào, quyết định và đầu ra

| Bước | Bằng chứng được đọc trong diễn tập | Quyết định | Kết quả ghi lại |
|---|---|---|---|
| Xác nhận phạm vi | Mã hệ thống giả lập, mã sự cố, thời gian và phiên bản | Có đúng ứng dụng và runbook không? | Áp dụng hoặc dừng vì sai phạm vi |
| Định lượng ảnh hưởng | Tổng đầu việc, đầu việc sai, nhóm chức năng | Ảnh hưởng transport hay tính đúng nghiệp vụ? | Chỉ số có mẫu số và cửa sổ |
| So sánh thay đổi | Bộ phát hành trước/sau, danh mục cấu hình và gói | Khác biệt nào liên quan triệu chứng? | Giả thuyết kèm bằng chứng và điểm chưa biết |
| Chọn nhánh | Báo cáo kiểm thử ngoại tuyến đã cung cấp | Cấu hình, phụ thuộc hay chưa phân loại? | Nhánh và lý do; không đoán ép |
| Lập phương án | Ma trận tương thích, hiện vật đã duyệt, giới hạn dữ liệu | Đủ điều kiện trình duyệt chưa? | Phiếu đề xuất hoặc danh sách thiếu |
| Xét phê duyệt | Phạm vi, người duyệt, thời hạn và điều kiện | Có quyền cho đúng phương án không? | Chờ duyệt hoặc trạng thái được duyệt trong hồ sơ |
| Xét phục hồi | Số liệu sau khôi phục có sẵn trong hồ sơ | Đủ cửa sổ và đúng kết quả chưa? | Còn theo dõi hoặc phục hồi có căn cứ |
| Bàn giao | Nhật ký, việc còn mở, chủ sở hữu tiếp theo | Ai nhận và quyết định gì tiếp? | Bản bàn giao có xác nhận tiếp nhận |

Không dùng từ “đã kiểm tra” nếu thực tế chỉ đọc một báo cáo cũ. Nên ghi “đã đối chiếu báo cáo E-A04, lập tại mốc T, phạm vi phiên bản X”. Nếu báo cáo quá cũ hoặc thiếu thành phần liên quan, đầu ra đúng là thiếu bằng chứng, không phải tiếp tục theo thói quen.

### 3.3. Nhánh quyết định cho hồi quy

Sơ đồ sau mô tả việc đối chiếu hồ sơ ngoại tuyến, không phải chuỗi lệnh vận hành. Các nhánh đều có thể kết thúc ở bàn giao thay vì phục hồi.

```mermaid
flowchart TD
    A["Nhận hồ sơ sự cố tổng hợp"] --> B{"Đúng phạm vi và đủ bằng chứng?"}
    B -->|Không| S["Dừng và ghi phần còn thiếu"]
    B -->|Có| C["Đối chiếu bộ phát hành và hợp đồng"]
    C --> D{"Bằng chứng hỗ trợ nhánh nào?"}
    D -->|Cấu hình| E["Ghi giả thuyết lệch hợp đồng cấu hình"]
    D -->|Phụ thuộc| F["Ghi giả thuyết đổi hành vi phụ thuộc"]
    D -->|Chưa rõ| S
    E --> G["Lập phiếu phương án và tiêu chí chấp nhận"]
    F --> G
    G --> H{"Hồ sơ có duyệt đúng phạm vi còn hiệu lực?"}
    H -->|Không| S
    H -->|Có| I{"Có bản ghi hoàn tất và đủ bằng chứng phục hồi?"}
    I -->|Không| J["Ghi trạng thái còn chờ và mốc rà tiếp"]
    I -->|Có| K["Ghi phục hồi theo tiêu chí và việc dài hạn còn mở"]
    S --> L["Lập bàn giao và chờ xác nhận tiếp nhận"]
    J --> L
    K --> L
```


- **Nhánh cấu hình:** mã lỗi khớp hợp đồng cấu hình, bộ phụ thuộc không đổi, báo cáo ngoại tuyến cô lập được khác biệt cấu hình. Đề xuất phải chỉ rõ cả phiên bản ứng dụng lẫn bộ cấu hình tương thích.
- **Nhánh phụ thuộc:** danh mục phụ thuộc thay đổi, hợp đồng cấu hình giữ nguyên, báo cáo hợp đồng chỉ ra hành vi khác giữa hai bộ phụ thuộc. Cần biết cả gói bắc cầu và hiện vật, không chỉ gói người phát triển vừa sửa.
- **Nhánh chưa phân loại:** nhiều yếu tố cùng đổi, bằng chứng mâu thuẫn hoặc không đủ so sánh. Ghi điều chưa biết và chuyển người sở hữu; không gọi đây là lỗi cấu hình chỉ vì từng gặp triệu chứng tương tự.

“Xảy ra sau phát hành” là dấu hiệu thời gian, chưa chứng minh nguyên nhân. Báo cáo ngoại tuyến đã cô lập một yếu tố giúp tăng độ tin cậy nhưng không thay thế việc xét phạm vi ảnh hưởng và dữ liệu thực tế trong hồ sơ.

## 4. Quy trình xử lý sự cố và quyền quyết định

### 4.1. Vai trò không đồng nghĩa với người thực hiện mọi việc

| Vai trò trong nhóm giả lập | Trách nhiệm | Không tự suy ra quyền |
|---|---|---|
| Điều phối sự cố | Giữ bức tranh chung, phân vai, thời điểm cập nhật và trạng thái | Không mặc nhiên được thay đổi dữ liệu |
| Chủ sở hữu ứng dụng | Đánh giá cấu hình, phụ thuộc và tương thích của phương án | Không tự duyệt mọi thay đổi của mình |
| Người phân tích | Đối chiếu hồ sơ và nêu giả thuyết có căn cứ | Không biến giả thuyết thành thao tác |
| Người ghi nhận | Duy trì dòng thời gian, quyết định và mã bằng chứng | Không chép bí mật hoặc toàn bộ dữ liệu người dùng |
| Người phê duyệt thay đổi | Xác nhận phương án, phạm vi, thời hạn và điều kiện dừng | Phê duyệt một phương án không bao phủ phương án khác |
| Chủ sở hữu dữ liệu | Đánh giá tương thích, tính toàn vẹn và mục tiêu phục hồi dữ liệu | Không thay cho người chấp nhận ảnh hưởng nghiệp vụ |

Nhóm nhỏ có thể kiêm nhiệm, nhưng vẫn phải ghi ai đang giữ vai nào và áp dụng yêu cầu duyệt độc lập theo chính sách của nhóm. Trong diễn tập, mọi vai trò chỉ được biểu diễn bằng nhãn, không phải người thật cần liên hệ.

### 4.2. Từ phát hiện đến kết thúc

1. **Ghi nhận và phân loại:** xác nhận dữ liệu thuộc đúng ứng dụng; ghi ảnh hưởng đã biết, điều chưa biết, thời điểm phát hiện và phiên bản liên quan.
2. **Chỉ định người giữ nhịp:** có người điều phối và người ghi nhận; nêu mốc cập nhật tiếp theo ngay cả khi chưa biết nguyên nhân.
3. **Ưu tiên giới hạn ảnh hưởng:** so sánh các phương án đã được chuẩn bị, không mở rộng phạm vi thay đổi trong lúc chưa hiểu tình hình.
4. **Trình phương án cụ thể:** nêu bộ tương thích đích, dữ liệu có thể bị ảnh hưởng, căn cứ chấp nhận, đường lui và điều kiện dừng.
5. **Xét quyền và bằng chứng:** nếu thiếu duyệt hoặc không chứng minh được tương thích, dừng ở trạng thái chờ. Trong bài này không có bước thực thi lên ứng dụng.
6. **Đối chiếu phục hồi:** nếu hồ sơ cung cấp kết quả sau khôi phục, xét tính đúng nghiệp vụ và các thành phần liên quan trong cửa sổ định trước.
7. **Kết thúc hoặc bàn giao:** ghi người chấp nhận trạng thái phục hồi; nếu chưa đủ, nêu chính xác việc còn chờ và người nhận tiếp.
8. **Rút kinh nghiệm:** xử lý thiếu sót phát hiện, hợp đồng, tài liệu và kiểm thử sau khi ưu tiên trước mắt đã ổn định.

Mức độ sự cố nên dựa trên ảnh hưởng, không dựa riêng số dòng lỗi. Bộ quy tắc minh họa của BaoCao Demo là: mức A khi nghi sai dữ liệu hoặc sai báo cáo diện rộng; mức B khi một luồng chính không dùng được nhưng không có bằng chứng sai dữ liệu; mức C khi ảnh hưởng nhỏ, có cách làm việc thay thế đã được chấp nhận. Đây là quy ước của bài học, không phải chuẩn phân cấp chung. Khi thông tin chưa đủ, ghi mức tạm thời và điều kiện nâng mức.

### 4.3. Hàng rào phê duyệt và điểm dừng

Trước một đề xuất khôi phục, phải trả lời được:

- Bộ ứng dụng, cấu hình, phụ thuộc và nền tảng đích nào được đề xuất? Có còn tương thích với schema, hợp đồng API và thông điệp đang tồn tại không?
- Phạm vi chỉ gồm API hay gồm cả CLI, worker và bộ lập lịch? Có phát sinh công việc trùng hoặc sai phiên bản không?
- Ai duyệt đúng phạm vi này, duyệt đến thời điểm nào và dựa trên báo cáo nào?
- Tiêu chí quan sát đủ là gì? Khi không đạt thì dừng ở đâu và chuyển ai quyết định?
- Bước nào ngoài quyền, cần quy trình khác hoặc cần người sở hữu dữ liệu tham gia?

**Dừng bắt buộc** nếu thiếu bộ hiện vật tương ứng; hồ sơ không khớp phiên bản; chưa xác nhận tương thích dữ liệu; phạm vi duyệt khác phương án; hết thời hạn duyệt; số liệu phục hồi thiếu cửa sổ; hoặc xuất hiện dấu hiệu sai dữ liệu chưa được phân loại. Không tự đặt cách khắc phục ngoài runbook để vượt điểm dừng. “Quay lại bản trước” cũng là thay đổi cần duyệt, không phải quyền mặc định.

## 5. Hồ sơ diễn tập A: hồi quy hợp đồng cấu hình, chưa được duyệt

### 5.1. Đề bài và bằng chứng được cấp

Đây là ca độc lập `INC-A`, tất cả thời gian dùng UTC trong ngày giả lập `2030-04-10`. Chức năng báo cáo đồng bộ chỉ đọc dữ liệu; bài tập không cho phép sửa dữ liệu. Ứng dụng sử dụng Python nhánh 3.12 trong cả hai bộ phát hành. Các số phiên bản BaoCao Demo và khóa cấu hình là do bài học đặt ra, không mô tả framework hay thư viện thật.

| Mã | Bản ghi ngoại tuyến do nhóm học tạo |
|---|---|
| E-A01 | Bộ tốt đã biết `A0`: ứng dụng `2.2.3`, cấu hình `cfg-12`, phụ thuộc `deps-04`, schema `db-8`, hợp đồng API `api-1`, thông điệp nền `job-1` |
| E-A02 | Bộ mới `A1`: ứng dụng `2.3.0`, cấu hình vẫn `cfg-12`, phụ thuộc vẫn `deps-04`; schema, API và thông điệp giữ nguyên |
| E-A03 | Hợp đồng ứng dụng `2.2.3` đọc khóa `DATE_STYLE`; ứng dụng `2.3.0` yêu cầu khóa `REPORT_DATE_STYLE`. Danh mục tên khóa của `cfg-12` chỉ có khóa cũ. Không cung cấp giá trị cấu hình |
| E-A04 | Cửa sổ `[10:00, 10:05)`: 1.000 yêu cầu hợp lệ, 1.000 đúng. Cửa sổ `[10:05, 10:10)`: 1.000 yêu cầu hợp lệ, 800 đúng, 200 yêu cầu báo cáo lỗi. Các nhóm đếm không trùng nhau |
| E-A05 | Bản tóm tắt lỗi của 200 yêu cầu: `ConfigContractError: REPORT_DATE_STYLE absent`. Tiến trình vẫn tồn tại; mã ứng dụng chỉ đọc khóa này khi tạo báo cáo. Đây là lỗi tổng hợp riêng cho bài |
| E-A06 | Báo cáo kiểm thử hợp đồng ngoại tuyến trên 20 đầu vào tổng hợp cho mỗi tổ hợp: `2.2.3 + cfg-12 + deps-04` đạt 20/20; `2.3.0 + cfg-12 + deps-04` đạt 0/20, cùng lỗi thiếu khóa; `2.3.0 + cfg-13 + deps-04` đạt 20/20, với `cfg-13` có khóa mới theo hợp đồng |
| E-A07 | Hồ sơ `A0` còn đủ hiện vật; ma trận đã duyệt xác nhận tương thích với `db-8`, `api-1`, `job-1`. Chưa có báo cáo kiểm chứng đầy đủ cho `A1 + cfg-13` ngoài 20 ca ở E-A06 |
| E-A08 | Lúc 10:12, đề xuất dùng lại toàn bộ bộ `A0` mang mã `CHG-A` đang **chờ phê duyệt**. Không có bản ghi thực thi hay số liệu sau khôi phục |

### 5.2. Phân tích mẫu

**Ảnh hưởng đã biết:** trong cửa sổ thứ hai, tỷ lệ yêu cầu đúng là `800 / 1.000 = 80%`; tỷ lệ lỗi là `200 / 1.000 = 20%`. Không được nói “toàn bộ ứng dụng ngừng hoạt động” vì còn 800 yêu cầu đúng. Không suy ra số người dùng, doanh thu hay số yêu cầu lỗi ngoài hai cửa sổ đã cho.

**Giả thuyết có căn cứ mạnh:** bộ ứng dụng mới không khớp hợp đồng cấu hình. E-A02 cho thấy bộ phụ thuộc không đổi; E-A03 chỉ ra lệch tên khóa; E-A05 khớp triệu chứng; E-A06 cô lập được khác biệt cấu hình trên các đầu vào đã xét. Ghi “hồi quy hợp đồng cấu hình trên phạm vi đã cung cấp”, không kết luận mọi lỗi có thể xảy ra đều do cùng nguyên nhân.

**Đề xuất:** trình lại bộ `A0` như một bộ tương thích đã biết theo E-A07. Phương án bổ sung `cfg-13` có tín hiệu tốt ở E-A06 nhưng chưa đủ kiểm chứng toàn bộ bộ phát hành theo dữ liệu bài cho. Không đề xuất ghép tùy ý một cấu hình mới vào bản cũ hoặc đổi phụ thuộc không liên quan.

**Điểm dừng hiện tại:** `CHG-A` chưa được duyệt. Trạng thái hợp lệ là **đã phân loại, chờ phê duyệt phương án**, không phải “đã khôi phục”. Chưa có căn cứ tính thời gian phục hồi hoặc đóng sự cố.

### 5.3. Phiếu đề xuất rút gọn

```text
Sự cố: INC-A
Đề xuất: CHG-A, chỉ trong hồ sơ diễn tập
Phương án: Bộ A0 gồm ứng dụng 2.2.3, cfg-12, deps-04.
Căn cứ: E-A01, E-A03, E-A06, E-A07.
Tương thích đã ghi nhận: db-8, api-1, job-1 theo E-A07.
Không nằm trong phương án: thay schema, sửa dữ liệu, phát lại tác vụ.
Rủi ro còn phải xét: các việc đang xử lý và phạm vi thành phần của lần khôi phục.
Tiền điều kiện còn thiếu: phê duyệt đúng phạm vi và tiêu chí kiểm chứng được chấp nhận.
Kết quả mong đợi: lỗi thiếu khóa không còn; báo cáo đúng hợp đồng;
API, CLI và worker trong phạm vi được đánh giá riêng theo hồ sơ tương ứng.
Điểm dừng: thiếu duyệt, thiếu bằng chứng hoặc có rủi ro dữ liệu mới.
Trạng thái: CHỜ DUYỆT; chưa thực thi; chưa có bằng chứng phục hồi.
```

Phiếu không tự tạo quyền vì có đủ trường. Người nhận vẫn phải xác nhận thẩm quyền và bằng chứng. Trong giới hạn bài học, người học chỉ đánh giá phiếu này.

## 6. Sản phẩm mẫu: hồ sơ diễn tập B về hồi quy phụ thuộc

### 6.1. Dữ liệu độc lập

`INC-B` là ca khác, dùng UTC trong ngày giả lập `2030-04-11`; không nối hoặc cộng số liệu với `INC-A`. Gói **`demo-report-format` là gói hư cấu**, các phiên bản và thay đổi hành vi dưới đây không nói về bất kỳ gói công khai nào. Không tìm, tải hoặc cài gói theo tên đó.

| Mã | Bản ghi ngoại tuyến do nhóm học tạo |
|---|---|
| E-B01 | Bộ tốt `B0`: ứng dụng `2.2.3`, `cfg-12`, `deps-B0`; gói định dạng hư cấu `1.4.0`. Bộ mới `B1` chỉ đổi sang `deps-B1`, trong đó gói này là `1.5.0`. Hồ sơ xác nhận các gói còn lại, Python, nền tảng, schema `db-8` và các hợp đồng không đổi |
| E-B02 | `[14:00, 14:05)`: 1.000 phản hồi HTTP thành công về transport; 200 là báo cáo, cả 200 có trường `total` dạng chuỗi trong khi `api-1` yêu cầu số. 800 phản hồi còn lại đúng; mỗi yêu cầu chỉ được đếm một lần |
| E-B03 | Báo cáo hợp đồng ngoại tuyến: cùng 30 đầu vào tổng hợp, `B0` đạt 30/30; `B1` đạt 0/30 về kiểu của `total`. Không có ghi dữ liệu trong luồng báo cáo này. Worker dùng hiện vật riêng và không nằm trong thay đổi B1 |
| E-B04 | Phiếu diễn tập `CHG-B` được điều phối và người có quyền duyệt thay đổi chấp nhận lúc 14:08: dùng lại toàn bộ B0 cho API; ma trận tương thích xác nhận `db-8`, `api-1`, `job-1`; không thay worker, schema hoặc dữ liệu. Phiếu hiệu lực đến 14:40, yêu cầu hai cửa sổ 10 phút liên tiếp đạt tiêu chí ở mục 6.2 |
| E-B05 | Nhật ký giả lập ghi phương án CHG-B hoàn tất lúc 14:10 bởi vai trò vận hành trong kịch bản. Đây là bản ghi sẵn của bài, không phải yêu cầu người học thực hiện |
| E-B06 | `[14:10, 14:20)`: 1.000 phản hồi, 1.000 đúng; trong đó 200 báo cáo đều đúng kiểu và đối chiếu nghiệp vụ đạt. Tuổi tác vụ cũ nhất 40 giây. `[14:20, 14:30)`: 1.000 phản hồi, 1.000 đúng; 200 báo cáo đều đạt như trên; tuổi tác vụ cũ nhất 35 giây |
| E-B07 | Báo cáo đối chiếu của kịch bản không phát hiện sai khác dữ liệu trong tập kiểm tra đã định; CLI đạt hợp đồng trong báo cáo riêng. Lúc 14:30, điều phối ghi nhận dịch vụ phục hồi trên phạm vi tiêu chí CHG-B. Việc bổ sung kiểm thử kiểu dữ liệu trước phát hành còn mở |

### 6.2. Tiêu chí chấp nhận đã định trước

Theo phiếu diễn tập CHG-B, mỗi cửa sổ 10 phút phải có ít nhất 1.000 yêu cầu và ít nhất 200 báo cáo; tỷ lệ đúng ít nhất 99,5%; không có sai kiểu `total` trong tập báo cáo; tuổi tác vụ cũ nhất không vượt 60 giây; có báo cáo đối chiếu dữ liệu và CLI đạt trong phạm vi yêu cầu. Đây là ngưỡng riêng của bài, không áp dụng mặc định cho ứng dụng khác.

Tỷ lệ đúng được định nghĩa trên từng yêu cầu:

```text
Yêu cầu đúng = phản hồi transport thành công VÀ kết quả đạt hợp đồng nghiệp vụ.
Tỷ lệ đúng = số yêu cầu đúng / tổng yêu cầu hợp lệ trong cùng cửa sổ.
```

Ở E-B02, tỷ lệ thành công transport là 100% nhưng tỷ lệ đúng chỉ là `800 / 1.000 = 80%`. Nếu chỉ theo dõi HTTP thành công thì sẽ bỏ lọt sự cố này. Không đếm 200 lỗi hợp đồng thêm lần nữa thành 1.200 yêu cầu.

E-B06 đáp ứng hai cửa sổ không chồng lấn đã định, cả số lượng và ngưỡng; E-B07 bổ sung bằng chứng liên quan. Kết luận hợp lệ là **dịch vụ phục hồi theo tiêu chí của kịch bản lúc 14:30**. Không diễn giải hai cửa sổ này thành cam kết độ tin cậy của cả tháng hoặc chứng minh không tồn tại bất kỳ lỗi nào.

Từ mốc đầu tiên ghi nhận ảnh hưởng 14:00 đến mốc chấp nhận phục hồi 14:30 là 30 phút trong hồ sơ. Từ bản ghi hoàn tất phương án 14:10 đến chấp nhận là 20 phút quan sát. Ghi rõ cách tính để tránh gọi cả hai con số là “thời gian sửa”. Không tính trung bình thời gian phục hồi từ một ca đang mở và một ca đã đóng.

### 6.3. Phục hồi và sửa nguyên nhân là hai trạng thái

`INC-B` có thể được đánh dấu đã phục hồi trong khi hạng mục ngăn tái diễn vẫn mở. Nguyên nhân kỹ thuật được hỗ trợ bởi hồ sơ là khác biệt bộ phụ thuộc dẫn tới sai hợp đồng đầu ra. Nguyên nhân quy trình cần khảo sát thêm là vì sao cổng kiểm thử trước phát hành không chặn được thay đổi kiểu. Không quy lỗi cá nhân chỉ từ việc tên một người xuất hiện trong nhật ký phát hành.

Hành động lâu dài phù hợp là bổ sung kiểm thử hợp đồng cho bộ phụ thuộc đích, kiểm tra cả đầu vào tổng hợp của CLI/API nếu dùng chung logic và yêu cầu kết quả đó trong hồ sơ phát hành. Không coi ghim vĩnh viễn một phiên bản cũ là hoàn tất bảo trì; nhóm vẫn cần lịch đánh giá phiên bản và khả năng tương thích tiếp theo.

### 6.4. Sản phẩm đầu ra hoàn chỉnh: biên bản quyết định INC-B

Đầu vào của biên bản là toàn bộ E-B01 đến E-B07, với tiêu chí mục 6.2; không dùng dữ kiện INC-A. Sản phẩm dưới đây là hồ sơ học tập đã đi từ phân loại đến chấp nhận phục hồi và giữ lại việc bảo trì, không phải phiếu yêu cầu thao tác.

| Trường của biên bản | Nội dung đã đối chiếu |
|---|---|
| Phạm vi | INC-B, ngày giả lập 2030-04-11, UTC; API báo cáo BaoCao Demo; worker có hiện vật riêng, không bị thay đổi theo E-B03/E-B04 |
| Ảnh hưởng | E-B02: 1.000/1.000 phản hồi thành công transport nhưng chỉ 800/1.000 đúng; 200 báo cáo sai kiểu `total`. Tỷ lệ đúng 80%, không đếm trùng yêu cầu |
| Phân loại và căn cứ | Hồi quy phụ thuộc trên phạm vi hồ sơ: E-B01 giữ nguyên các yếu tố khác; E-B03 ghi B0 đạt 30/30 và B1 không đạt kiểu ở 30/30 đầu vào tổng hợp |
| Phương án được duyệt trong kịch bản | CHG-B dùng toàn bộ B0 cho API, không thay worker/schema/dữ liệu; E-B04 ghi duyệt lúc 14:08, hiệu lực đến 14:40, tương thích db-8/api-1/job-1 |
| Phân biệt duyệt với hoàn tất | E-B05 là bản ghi giả lập hoàn tất lúc 14:10. Người học chỉ đọc bản ghi này; không có hành động triển khai trong bài |
| Kiểm chứng | E-B06 có hai cửa sổ 10 phút liên tiếp, mỗi cửa sổ 1.000/1.000 đúng và 200/200 báo cáo đạt; tuổi tác vụ 40 rồi 35 giây đều không quá 60 giây. E-B07 bổ sung báo cáo dữ liệu và CLI đạt |
| Quyết định cuối trong hồ sơ | Chấp nhận phục hồi theo CHG-B lúc 14:30 theo E-B07, trong hiệu lực duyệt; 30 phút từ mốc ảnh hưởng được ghi, gồm 20 phút quan sát sau hoàn tất. Không suy rộng ra RPO hoặc độ tin cậy cả tháng |
| Việc còn mở và bàn giao | MAINT-B-CONTRACT vẫn là đề xuất; vai trò kiểm thử hợp đồng là chủ sở hữu đề xuất, hạn 5 ngày làm việc từ mốc chấp nhận phục hồi. Chờ xác nhận tiếp nhận hạng mục và duyệt kế hoạch; chưa có bằng chứng thay đổi kiểm thử đã hoàn thành |

**Ba lựa chọn thiết kế cần giữ khi tái sử dụng mẫu:**

1. **Gắn mỗi quyết định với mã bằng chứng:** người dự phòng có thể phân biệt dữ kiện, suy luận và phần chưa biết, thay vì chỉ nhận nhãn “đã xử lý”.
2. **Ghi cả bộ tương thích và phạm vi không đổi:** tránh hiểu CHG-B cho phép thay worker hoặc dữ liệu; một phiếu dành cho API không bao phủ toàn bộ hệ thống.
3. **Tách phục hồi khỏi bảo trì:** hai cửa sổ và sự chấp nhận đủ đóng ảnh hưởng theo tiêu chí, nhưng không chứng minh cổng kiểm thử đã chặn tái diễn. Hạng mục dài hạn vì thế vẫn phải có chủ sở hữu và bằng chứng riêng.

**Nhánh ngoại lệ của mẫu:** nếu hồ sơ chỉ có cửa sổ đầu của E-B06, kết luận phải là “chưa đủ bằng chứng phục hồi”, dù cửa sổ đó đạt 100%. Ghi rõ thiếu cửa sổ thứ hai và E-B07 nếu chưa được cung cấp, giữ trách nhiệm theo dõi trong bản bàn giao; không tự tạo yêu cầu kiểm chứng mới, suy đoán số liệu hay tự gia hạn phiếu duyệt.

## 7. Lập kế hoạch bảo trì theo bằng chứng và rủi ro

### 7.1. Mỗi hạng mục là một thay đổi có thể đánh giá

Kế hoạch cần trả lời: bảo vệ mục tiêu nào, thay đổi điều gì, ai làm chủ, điều kiện được duyệt, bằng chứng đạt và lúc nào phải hoãn. Không xếp tất cả công việc “làm khi rảnh”. Những mục có thể gây sai báo cáo hoặc làm mất đường khôi phục cần được xét trước việc dọn tài liệu ít rủi ro.

| Hạng mục đề xuất | Nhịp/hạn minh họa | Chủ sở hữu theo vai trò | Bằng chứng hoàn thành | Điều kiện hoãn hoặc dừng |
|---|---|---|---|---|
| Rà hợp đồng cấu hình | Mỗi phát hành đổi cấu hình | Chủ ứng dụng | Ma trận ứng dụng/cấu hình, trường bắt buộc và báo cáo tương thích | Chưa có bộ tương thích hoặc chưa xác định phạm vi |
| Rà bộ phụ thuộc | Mỗi đề xuất đổi bộ gói; tổng rà hàng tháng | Người duy trì bản dựng | Danh mục thay đổi trực tiếp/bắc cầu và kết quả hợp đồng | Không nhận diện được hiện vật hoặc thiếu nền tảng đích |
| Rà schema và thông điệp | Trước thay đổi liên quan dữ liệu | Chủ dữ liệu và chủ worker | Ma trận đọc/ghi phiên bản cũ-mới đã duyệt | Tương thích lùi chưa rõ |
| Rà runbook | Sau sự cố hoặc thay đổi kiến trúc; tổng rà hàng quý | Chủ ứng dụng và người dự phòng | Biên bản đọc thử ngoại tuyến bằng hồ sơ mới | Runbook dẫn đến bước không còn hợp lệ |
| Rà khả năng khôi phục | Theo mục tiêu duy trì đã thống nhất | Chủ dữ liệu và vận hành | Báo cáo diễn tập trong môi trường cách ly được phê duyệt | Thiếu quyền, thiếu dữ liệu tổng hợp hoặc thiếu tiêu chí |
| Rà cảnh báo nghiệp vụ | Sau INC-B; rồi theo kỳ của nhóm | Chủ chất lượng | Chỉ số phát hiện sai hợp đồng, có mẫu số/cửa sổ | Cảnh báo chỉ có transport hoặc chưa biết người nhận |
| Rà người dự phòng | Trước thay ca hoặc kỳ nghỉ dài | Điều phối nhóm | Người dự phòng giải thích được quyết định và điểm dừng | Không có người nhận trách nhiệm |

Các dòng về diễn tập khôi phục là **yêu cầu lập kế hoạch**, không phải hướng dẫn thực thi. Bài học chỉ đánh giá báo cáo có sẵn. Một kỳ bảo trì thật cần phạm vi và phê duyệt riêng.

### 7.2. Phiếu bảo trì đủ điều kiện trình duyệt

Ví dụ hạng mục sau INC-B:

```text
Mã việc: MAINT-B-CONTRACT
Mục tiêu: Chặn hồi quy kiểu total trước phát hành bộ phụ thuộc tiếp theo.
Chủ sở hữu: Vai trò phụ trách kiểm thử hợp đồng.
Hạn đề xuất: 5 ngày làm việc sau khi INC-B được chấp nhận phục hồi.
Đầu vào: E-B01, E-B03 và hợp đồng api-1.
Phạm vi dự kiến: Bộ kiểm thử và yêu cầu bằng chứng phát hành; không đổi dữ liệu.
Tiêu chí đạt: Bộ B0 đạt; bộ B1 bị phát hiện sai kiểu trong báo cáo tổng hợp;
phạm vi CLI/API dùng chung logic được nêu rõ; báo cáo gắn với đúng bộ phụ thuộc.
Đường lui của thay đổi kiểm thử: Phải được mô tả và duyệt trước khi áp dụng thật.
Điểm dừng: Kết quả không tái hiện được trên hồ sơ tổng hợp hoặc phạm vi chưa rõ.
Trạng thái: Đề xuất; chưa có thay đổi nào được thực hiện trong bài học.
```

Hạn tương đối chỉ dùng được khi có mốc bắt đầu rõ ràng. Khi đưa vào lịch thật, chủ sở hữu cần ghi ngày cụ thể và người chấp nhận kết quả. “Đã có vé công việc” chưa đồng nghĩa “đã chặn được hồi quy”.

### 7.3. Chuẩn bị cửa sổ bảo trì

Hồ sơ xin duyệt cần nêu phạm vi người dùng bị ảnh hưởng, thời lượng dự kiến, người trực và dự phòng, tiêu chí bắt đầu, tiêu chí kết thúc, thời điểm phải dừng để còn đủ thời gian quay lại trạng thái đã chấp nhận. Đường lui phải xét dữ liệu và công việc đang xử lý, không chỉ xét phiên bản mã.

Nếu còn 10 phút của cửa sổ nhưng cần 15 phút để kiểm chứng phương án dự phòng, đó là thiếu điều kiện tiếp tục. Kế hoạch tốt đặt mốc quyết định trước giới hạn đó, thay vì đợi hết cửa sổ mới bàn đường lui. Trong diễn tập, người học chỉ đánh giá tính đầy đủ của các mốc, không thực hiện bảo trì.

## 8. Duy trì ứng dụng khi có gián đoạn dài hơn

### 8.1. Thống nhất mục tiêu phục hồi với nghiệp vụ

- **RTO** là mục tiêu về thời gian đưa chức năng về mức được chấp nhận sau gián đoạn theo điểm bắt đầu và phạm vi đã thỏa thuận.
- **RPO** là mục tiêu về khoảng mất dữ liệu có thể chấp nhận, thể hiện qua điểm dữ liệu có thể khôi phục so với thời điểm gián đoạn.

Ví dụ BaoCao Demo đặt mục tiêu giả định RTO 45 phút cho luồng báo cáo và RPO 5 phút cho dữ liệu nghiệp vụ. Đây là đầu vào lập kế hoạch, không phải kết quả được chứng minh bởi bài tập. Muốn đánh giá RTO cần quy định có tính thời gian phát hiện, phê duyệt và xác nhận hay không; muốn đánh giá RPO cần bằng chứng về điểm khôi phục và các ghi nhận nghiệp vụ liên quan. “Có bản sao lưu gần đây” chưa đủ chứng minh cả hai.

INC-B phục hồi theo kịch bản sau 30 phút, nhưng không có thao tác khôi phục cơ sở dữ liệu. Vì vậy không dùng ca này để tuyên bố đã kiểm chứng RPO 5 phút hoặc quy trình phục hồi dữ liệu. Với INC-A, chưa có mốc phục hồi nên chưa thể khẳng định đạt RTO.

### 8.2. Xác định phần tối thiểu cần hoạt động

Kế hoạch duy trì cần phân biệt:

- Chức năng bắt buộc để tiếp tục công việc và chức năng có thể trì hoãn nếu nghiệp vụ đã chấp nhận.
- Dữ liệu nguồn cần bảo toàn và đầu ra có thể tạo lại theo quy trình đã duyệt.
- API, CLI và worker dùng chung tài nguyên nào, phần nào có phiên bản triển khai riêng.
- Hiện vật, hợp đồng và tài liệu nào phải có sẵn nếu người phụ trách chính vắng mặt.
- Ai có quyền tuyên bố chế độ hoạt động hạn chế và ai chấp nhận quay về bình thường.

Không đưa cơ chế làm việc thay thế vào runbook như lựa chọn sẵn dùng khi chưa được nghiệp vụ đánh giá. Chẳng hạn, đưa báo cáo sang luồng nền vẫn cần xét thời gian chờ, hợp đồng thông điệp và khả năng tạo công việc trùng; không phải cách thay thế miễn phí cho API lỗi.

### 8.3. Bằng chứng diễn tập quan trọng hơn nhãn “đã chuẩn bị”

Một báo cáo diễn tập duy trì hữu ích phải nêu rõ phạm vi, phiên bản, dữ liệu tổng hợp, người duyệt, mốc thời gian, điều kiện chấp nhận, phần đạt và phần chưa đạt. Phải biết cơ sở dữ liệu, phụ thuộc và hiện vật ứng dụng nào đã được xét. Không ghi đã kiểm chứng toàn hệ thống khi chỉ đọc được một báo cáo của riêng ứng dụng web.

Kế hoạch cũng cần xem khả năng bàn giao con người: người dự phòng có truy cập đúng tài liệu, hiểu điểm dừng và biết ai được quyết định không? Điều này có thể diễn tập bằng việc đọc hồ sơ và giải thích quyết định, không cần chạm hệ thống thật.

## 9. Bàn giao sự cố và ghi nhận sau sự cố

### 9.1. Mẫu bàn giao đang mở

Mẫu sau là ghi chú học tập trong hồ sơ, không phải tin nhắn để gửi đi:

```text
Bàn giao INC-A tại 10:15 UTC ngày giả lập 2030-04-10
Trạng thái: Đã phân loại hồi quy cấu hình; chưa phục hồi.
Ảnh hưởng đã xác nhận: 200/1.000 yêu cầu sai trong [10:05, 10:10), E-A04.
Giả thuyết chính: Ứng dụng 2.3.0 không khớp cfg-12, E-A03/E-A05/E-A06.
Phương án đang xét: CHG-A dùng toàn bộ A0; tương thích theo E-A07.
Đã làm trong diễn tập: Chỉ đối chiếu hồ sơ; chưa thay đổi ứng dụng.
Chưa làm/chưa biết: Chưa có phê duyệt; chưa có số liệu sau khôi phục;
phạm vi công việc đang xử lý cần được người sở hữu xác nhận.
Người nhận trách nhiệm tiếp: Vai trò điều phối ca kế tiếp, cần ghi nhận tiếp nhận.
Quyết định kế tiếp: Xác định điều kiện còn thiếu của CHG-A, không tự thực thi.
Mốc rà tiếp đề xuất: 10:25 UTC; không hàm ý sẽ có phê duyệt trước mốc này.
Điểm dừng: Không có duyệt phù hợp hoặc xuất hiện nghi vấn về dữ liệu.
```

Một ghi chú đầy đủ nhưng chưa có người nhận vẫn chưa phải bàn giao hoàn tất. Trong bài tập, nếu không có bản ghi tiếp nhận thì ghi “chờ tiếp nhận”, không tự điền người đã nhận. Mốc rà tiếp dùng để giữ trách nhiệm, không phải lời hứa khôi phục.

### 9.2. Báo cáo sau sự cố

Báo cáo rút kinh nghiệm nên có:

1. Tác động đã xác nhận, phạm vi và nguồn số liệu.
2. Dòng thời gian tách phát hiện, đề xuất, duyệt, bản ghi khôi phục và chấp nhận.
3. Yếu tố gây lỗi trực tiếp cùng điều kiện khiến nó đi qua các lớp kiểm soát.
4. Điều làm tốt, điều làm chậm, phần vẫn chưa biết.
5. Hành động có chủ sở hữu, hạn và cách chứng minh hoàn thành.
6. Runbook hoặc hồ sơ phát hành nào cần cập nhật trước lần thay đổi tiếp theo.

Với INC-B, kết luận “đã phục hồi” có căn cứ E-B04 đến E-B07. Kết luận “quy trình kiểm thử đã được sửa” lại chưa có căn cứ vì MAINT-B-CONTRACT mới là đề xuất. Duy trì ranh giới đó giúp nhóm tránh đóng cả vấn đề dài hạn chỉ vì ảnh hưởng trước mắt kết thúc.

## Lỗi thường gặp và cách sửa

| Cách làm yếu | Hệ quả | Cách viết tốt hơn |
|---|---|---|
| Liệt kê thao tác nhưng không có điều kiện áp dụng | Dễ dùng nhầm ứng dụng hoặc phiên bản | Đưa phạm vi, đầu vào và điều kiện từ chối lên đầu |
| Đồng nhất tiến trình sống với dịch vụ khỏe | Bỏ lọt lỗi nghiệp vụ như INC-A hoặc INC-B | Xét kết quả công việc và các thành phần liên quan |
| Quay lại mỗi mã nguồn | Có thể ghép sai cấu hình, phụ thuộc hoặc dữ liệu | Xét cả bộ tương thích, không mặc định đường lui hợp lệ |
| Đổi nhiều thứ trong một phương án chưa phân loại | Không biết thay đổi nào liên quan và khó bàn giao | Ghi giả thuyết, phạm vi và bằng chứng phân biệt |
| Coi HTTP thành công là báo cáo đúng | Bỏ qua sai kiểu hoặc sai ý nghĩa dữ liệu | Đưa hợp đồng đầu ra vào tiêu chí chấp nhận |
| Chỉ ghi “đợi duyệt” | Không rõ đợi ai, duyệt phương án nào | Ghi mã phiếu, người có quyền, phần còn thiếu và điểm rà tiếp |
| Đóng sự cố theo một mẫu rất nhỏ | Nhầm tín hiệu ban đầu với phục hồi đủ điều kiện | Xác định trước cửa sổ, cỡ mẫu và các điều kiện bổ sung |
| Giao việc bảo trì không có tiêu chí đạt | Việc tồn tại lâu mà không chứng minh giảm rủi ro | Gắn chủ sở hữu, hạn và báo cáo hoàn thành |
| Ghi dữ liệu nhạy cảm vào nhật ký | Làm rộng phạm vi người có thể thấy dữ liệu | Chỉ giữ mã bằng chứng và tóm tắt tối thiểu không nhạy cảm |

## Bài thực hành

Chỉ sử dụng dữ kiện INC-A và INC-B trong bài. Không bổ sung dữ liệu từ dịch vụ, kho mã hay gói bên ngoài.

### Yêu cầu

1. Với INC-A, viết bốn câu: tác động, giả thuyết, đề xuất, trạng thái hiện tại. Mỗi câu gắn mã bằng chứng; không dùng từ “đã khôi phục”.
2. Với INC-B, tính tỷ lệ thành công transport và tỷ lệ đúng ở E-B02; quyết định hai cửa sổ E-B06 có đủ điều kiện CHG-B không. Chỉ rõ bằng chứng bổ sung cần từ E-B07.
3. Cho biết vì sao không được suy từ INC-B rằng RPO 5 phút đã đạt; cho biết vì sao chưa tính được thời gian phục hồi của INC-A.
4. Viết bản bàn giao INC-A dưới 180 từ, có trạng thái chờ tiếp nhận nếu chưa có bằng chứng người nhận đã nhận.
5. Viết hai hạng mục bảo trì: một ngăn lệch hợp đồng cấu hình, một ngăn sai kiểu đầu ra do đổi phụ thuộc. Mỗi mục có vai trò chủ sở hữu, hạn đề xuất, bằng chứng đạt và điều kiện dừng.
6. Soạn một trang runbook phân loại hồi quy cho BaoCao Demo, có ít nhất hai nhánh và nhánh chưa phân loại. Mỗi nhánh phải có bằng chứng cần đọc, đầu ra và điểm dừng.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bốn câu INC-A:** Tác động là 200/1.000 yêu cầu sai trong cửa sổ thứ hai, không phải toàn ứng dụng dừng, theo E-A04. Giả thuyết là ứng dụng 2.3.0 lệch hợp đồng cfg-12, được E-A03/E-A05/E-A06 hỗ trợ trong khi phụ thuộc không đổi ở E-A02. Đề xuất CHG-A dùng lại toàn bộ A0 có tương thích được E-A07 ghi nhận. Trạng thái vẫn là chờ phê duyệt theo E-A08; không có bản ghi hoàn tất hay bằng chứng phục hồi nên chưa thể kết luận hơn.
2. **Tỷ lệ và chấp nhận INC-B:** Transport thành công `1.000 / 1.000 = 100%`; tỷ lệ đúng `800 / 1.000 = 80%`, vì 200 báo cáo dù transport thành công vẫn sai hợp đồng. Mỗi cửa sổ E-B06 đủ 10 phút, 1.000 yêu cầu, 200 báo cáo; đúng 100% vượt 99,5%, không sai kiểu, tuổi tác vụ 40/35 giây dưới 60 giây. Hai cửa sổ đạt phần định lượng CHG-B; E-B07 cần cho đối chiếu dữ liệu, CLI và chấp nhận phục hồi của điều phối, không được chỉ dựa vào HTTP.
3. **Giới hạn kết luận:** RPO đòi bằng chứng điểm dữ liệu khôi phục so với gián đoạn; INC-B không có thao tác khôi phục cơ sở dữ liệu nên không chứng minh được RPO 5 phút. INC-A chưa có mốc chấp nhận phục hồi theo E-A08, do đó thiếu điểm kết thúc để tính thời gian phục hồi. Không dùng mốc đề xuất hay thời gian một ca khác làm thay thế vì chúng không phản ánh trạng thái của INC-A.
4. **Bàn giao mẫu dưới 180 từ:**

   > INC-A, 10:15 UTC ngày giả lập 2030-04-10: đã phân loại hồi quy cấu hình, chưa phục hồi. E-A04 ghi 200/1.000 yêu cầu sai trong [10:05, 10:10). E-A03/E-A05/E-A06 hỗ trợ giả thuyết ứng dụng 2.3.0 không khớp cfg-12. CHG-A đề xuất toàn bộ A0; E-A07 ghi tương thích db-8/api-1/job-1. E-A08 còn chờ duyệt; bài học chỉ đối chiếu hồ sơ, chưa thay đổi ứng dụng. Còn thiếu duyệt đúng phạm vi, tiêu chí kiểm chứng được chấp nhận và đánh giá việc đang xử lý. Vai trò điều phối ca kế tiếp: chờ tiếp nhận. Mốc rà tiếp đề xuất 10:25 UTC để rà điều kiện còn thiếu, không hứa khôi phục. Dừng nếu thiếu duyệt hoặc xuất hiện nghi vấn dữ liệu.

   Mẫu đạt vì phân biệt điều đã biết với việc còn chờ và không bịa người nhận đã xác nhận.
5. **Hai hạng mục bảo trì đề xuất, chưa thực thi:**

   | Hạng mục | Chủ sở hữu và hạn đề xuất | Bằng chứng đạt | Điều kiện dừng |
   |---|---|---|---|
   | MAINT-A-CONFIG: thêm yêu cầu kiểm chứng hợp đồng cấu hình vào hồ sơ phát hành | Chủ ứng dụng; trước lần trình duyệt phát hành tiếp theo có đổi hợp đồng cấu hình | Báo cáo dùng dữ liệu E-A06 phân biệt đúng tổ hợp đạt/không đạt và gắn kết quả với ứng dụng/cfg cụ thể | Chưa rõ phiên bản hoặc chưa có bộ cấu hình tương thích; chuyển người có quyền quyết định |
   | MAINT-B-CONTRACT: chặn hồi quy kiểu `total` | Vai trò kiểm thử hợp đồng; 5 ngày làm việc từ mốc chấp nhận INC-B, khi đưa vào lịch phải ghi ngày cụ thể | Báo cáo tổng hợp B0 đạt, B1 bị phát hiện sai kiểu, nêu phạm vi CLI/API và đúng định danh bộ phụ thuộc | Chưa rõ phạm vi dùng chung logic hoặc thiếu bằng chứng đối chiếu; không đánh dấu hoàn thành |

   Các hạn có mốc gắn với sự kiện cụ thể, không phải lời hứa chung “làm sau”. Chúng vẫn cần duyệt kế hoạch và người chấp nhận bằng chứng; ghi được phiếu không đồng nghĩa đã sửa lỗi.
6. **Runbook một trang gợi ý:** Đặt mã RB-REPORT-REGRESSION, chủ sở hữu là vai trò phụ trách ứng dụng, phạm vi là BaoCao Demo và các bộ/hợp đồng đã ghi trong hồ sơ. Chỉ đối chiếu dữ liệu tổng hợp; đầu vào phải có mã sự cố, thời gian, bộ phát hành và ảnh hưởng. Dừng ngay nếu sai phiên bản hoặc có nghi vấn dữ liệu ngoài phạm vi.

   | Nhánh | Bằng chứng cần đọc | Đầu ra | Điểm dừng |
   |---|---|---|---|
   | Cấu hình | E-A02/E-A03/E-A05/E-A06 để phân loại; E-A07/E-A08 để xét đề xuất | Giả thuyết lệch cfg-12; phiếu CHG-A toàn bộ A0, ghi chờ duyệt | Chưa duyệt, chưa rõ việc đang xử lý hoặc chưa có tiêu chí kiểm chứng |
   | Phụ thuộc | E-B01/E-B03 để phân loại; E-B04 đến E-B07 để xét quyết định | Hồ sơ CHG-B và chấp nhận phục hồi theo tiêu chí tại 14:30; giữ MAINT-B-CONTRACT mở | Duyệt sai phạm vi/hết hiệu lực hoặc thiếu đủ hai cửa sổ và bằng chứng bổ sung |
   | Chưa phân loại | Bộ phát hành, hợp đồng và báo cáo đang có, ghi rõ mã nào thiếu/mâu thuẫn | Danh sách điều chưa biết và bàn giao cho chủ ứng dụng, không ép vào hai nhánh trên | Không có bằng chứng cô lập khác biệt hoặc hồ sơ không thuộc phiên bản áp dụng |

   Kết thúc mỗi nhánh bằng trạng thái, nguồn bằng chứng, người giữ trách nhiệm và mốc rà tiếp. Chỉ ghi bàn giao hoàn tất khi có bản ghi tiếp nhận; cách này giữ được quyền quyết định và tránh biến mẫu runbook thành quyền thay đổi thật.

### Tự đối chiếu chung

- Runbook không cho phép người học thay đổi thật; thiếu phạm vi hoặc bằng chứng phải chuyển nhánh dừng, không đoán tiếp.
- INC-A có tỷ lệ lỗi 20% trong cửa sổ đã nêu; E-A03/E-A05/E-A06 hỗ trợ nhánh cấu hình. E-A08 buộc dừng chờ phê duyệt; E-A07 không tự thay thế quyền duyệt.
- INC-B có transport thành công 100% và tỷ lệ đúng 80% tại E-B02. Hai cửa sổ E-B06 đủ cỡ mẫu, thời lượng và ngưỡng đã định; E-B07 cung cấp đối chiếu dữ liệu, CLI và chấp nhận của điều phối.
- 30 phút của INC-B là từ mốc ảnh hưởng được ghi đến mốc chấp nhận; 20 phút là thời gian quan sát sau bản ghi phương án. Không trộn hai khái niệm.
- Không có khôi phục cơ sở dữ liệu trong kịch bản nên không có bằng chứng kiểm chứng RPO. INC-A không có mốc phục hồi để tính thời gian kết thúc.
- Hạng mục bảo trì phải có tiêu chí kiểm chứng hồi quy bị phát hiện, không chỉ “cập nhật tài liệu” hoặc “nâng gói”.
- Bàn giao đạt khi người tiếp theo biết điều đã biết, phần chưa biết, ai có quyền quyết định và khi nào cần rà tiếp; không được bịa trạng thái tiếp nhận.

</details>

## Câu hỏi tự kiểm tra

1. Runbook và nhật ký sự cố khác nhau ở khả năng tái sử dụng như thế nào?
2. Phiếu thay đổi có đủ trường và đã được duyệt có chứng minh phương án đã hoàn tất không? Vì sao?
3. Vì sao đường lui của ứng dụng Python phải xét cả bộ tương thích thay vì chỉ số phiên bản mã nguồn?
4. Điều gì có thể bị bỏ sót nếu chỉ coi tiến trình tồn tại là dịch vụ khỏe?
5. Vì sao có thể ghi dịch vụ đã phục hồi nhưng việc ngăn tái diễn vẫn còn mở?
6. Hash của hiện vật có thể thay thế kiểm thử hợp đồng nghiệp vụ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Runbook mô tả điều kiện áp dụng, nhánh quyết định và điểm dừng có thể dùng lại; nhật ký ghi các sự kiện quan sát của một lần cụ thể. Nếu chỉ chép nhật ký làm hướng dẫn, người trực có thể lặp lại quyết định không còn đúng điều kiện.
2. Không. Duyệt xác lập quyền cho đúng phương án, phạm vi và thời hạn; bản ghi hoàn tất cùng kết quả kiểm chứng là bằng chứng khác. Trộn các trạng thái sẽ biến dự định thành việc đã làm và che mất trách nhiệm còn chờ.
3. Mã cũ có thể không khớp cấu hình, Python/nền tảng, phụ thuộc, schema hoặc thông điệp hiện tại. Bộ tương thích và ma trận dữ liệu giúp đánh giá đường lui có thực sự hợp lệ, không suy ra chỉ từ nhãn “bản cũ”.
4. Có thể bỏ sót lỗi chỉ xuất hiện khi tạo báo cáo, sai kiểu dữ liệu hoặc worker không hoàn thành công việc. Tiến trình tồn tại chỉ là một mức quan sát, còn sức khỏe cần được định nghĩa theo kết quả đúng trong phạm vi chấp nhận.
5. Bằng chứng phục hồi xác nhận ảnh hưởng trước mắt đã về mức chấp nhận; bằng chứng ngăn tái diễn xác nhận thay đổi kiểm soát lâu dài đã đạt. Hai tiêu chí khác nhau nên đóng ảnh hưởng không được tự đóng hạng mục kiểm thử hay bảo trì.
6. Không. Hash giúp đối chiếu đúng hiện vật, không cho biết hiện vật đó trả đúng kiểu và đúng ý nghĩa nghiệp vụ hay không. Vẫn cần báo cáo hợp đồng gắn với đúng bộ phát hành và phạm vi chức năng.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng ứng dụng, mã runbook, phiên bản áp dụng, chủ sở hữu và vai trò dự phòng; có điều kiện từ chối khi sai phạm vi.
- [ ] Nhận diện đủ bộ ứng dụng, Python/nền tảng, phụ thuộc, cấu hình, schema và thông điệp; không coi thư mục môi trường cũ là toàn bộ đường khôi phục.
- [ ] Gắn tỷ lệ ảnh hưởng với mẫu số, cửa sổ và định nghĩa đúng nghiệp vụ; không cộng trùng lỗi transport với lỗi hợp đồng của cùng yêu cầu.
- [ ] Tách nhánh cấu hình, phụ thuộc và chưa phân loại; mỗi nhánh nêu bằng chứng, đầu ra và điểm dừng.
- [ ] Phiếu đề xuất chỉ rõ bộ tương thích, phạm vi không thay đổi, rủi ro dữ liệu và việc đang xử lý còn phải đánh giá.
- [ ] Đối chiếu người có quyền duyệt, đúng phương án/phạm vi/thời hạn; không ghi đề xuất hoặc duyệt thành bản ghi hoàn tất.
- [ ] Chỉ chấp nhận phục hồi khi đủ cửa sổ, cỡ mẫu, kết quả nghiệp vụ và bằng chứng thành phần liên quan theo tiêu chí đã định.
- [ ] Giữ riêng phục hồi dịch vụ với việc ngăn tái diễn; hạng mục bảo trì có chủ sở hữu, hạn gắn mốc và bằng chứng đạt.
- [ ] Bàn giao nêu việc đã biết, chưa biết, quyết định kế tiếp và mốc rà tiếp; ghi chờ tiếp nhận nếu chưa có xác nhận.
- [ ] Chỉ dùng mã và tóm tắt tối thiểu của hồ sơ tổng hợp; không đưa bí mật/dữ liệu cá nhân, lệnh vận hành hay yêu cầu liên hệ/thay đổi thật vào sản phẩm học tập.

## Kết luận

Runbook hữu ích biến triệu chứng thành quyết định có bằng chứng và giới hạn. Quy trình sự cố giữ rõ người chịu trách nhiệm và quyền phê duyệt. Kế hoạch bảo trì giảm khả năng lỗi quay lại; kế hoạch duy trì bảo đảm còn đường phục hồi và người có thể tiếp nhận. Với ứng dụng Python, hãy quản lý cả bộ ứng dụng, môi trường, phụ thuộc, cấu hình và hợp đồng dữ liệu, rồi chỉ tuyên bố phục hồi trên phạm vi đã kiểm chứng.

## Tài liệu tham khảo

- [Python 3.12: venv](https://docs.python.org/3.12/library/venv.html): tra mối liên hệ giữa môi trường ảo, Python nền và giới hạn di chuyển môi trường khi lập hồ sơ tái tạo ứng dụng.
- [pip: Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/): tra ghim phiên bản, hash và bộ wheel để xác định bằng chứng hiện vật trong kế hoạch bảo trì, khôi phục.
- [ASGI Lifespan Specification](https://asgi.readthedocs.io/en/stable/specs/lifespan.html): tra thông điệp vòng đời khởi tạo/kết thúc và các trường hợp xử lý thất bại để viết tiêu chí quan sát đúng giao diện ứng dụng.
