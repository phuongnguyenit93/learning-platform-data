# Thiết kế BPMN To-Be với bước kiểm tra chứng từ trước khi phân cấp duyệt

## Mục tiêu bài học

Trong dự án phê duyệt mua hàng, BA không chỉ vẽ lại đường đi của phiếu. BA phải biến một thay đổi nghiệp vụ thành luồng xử lý có thể trao đổi với người vận hành, triển khai và nghiệm thu.

Sau bài này, bạn có thể:

- Đặt bước kiểm tra số tiền và chứng từ đúng thứ tự trước khi chọn cấp duyệt.
- Biểu diễn vòng sửa số tiền, vòng bổ sung chứng từ và các điểm kết thúc bằng BPMN.
- Tách quyết định **chọn cấp duyệt** khỏi thao tác **phê duyệt hoặc từ chối**.
- Chỉ ra nơi gọi bảng quyết định và nơi kiểm tra người đề nghị không tự duyệt.
- Đi theo từng phiếu thử để chứng minh mô hình không bỏ lọt ca biên.

Sản phẩm của bài là một sơ đồ BPMN To-Be kèm bảng mô tả bước, dữ liệu và các đường đi kiểm tra. Chưa cần lập bảng DMN đầy đủ, viết biểu thức FEEL hay tính hiệu quả tài chính.

## 1. Đề bài và dữ liệu để tự thiết kế

### Bối cảnh giả lập

Hiện tại, nhân viên gửi phiếu mua hàng, bộ phận mua hàng chọn cấp duyệt thủ công, rồi người duyệt mới kiểm tra chứng từ. Phiếu thiếu chứng từ bị trả về cho người đề nghị và đi lại từ đầu.

Quy trình mục tiêu chuyển việc kiểm tra chứng từ lên trước bước chọn cấp duyệt. Bộ phận mua hàng muốn giảm ít nhất **30% thời gian chờ trung bình** và không chuyển sai cấp duyệt trong mẫu nghiệm thu. Đây là mục tiêu cần kiểm chứng sau thí điểm, không phải kết quả tự động có được vì đã vẽ sơ đồ mới.

### Quy tắc bắt buộc

1. **Kiểm tra số tiền trước.** Số tiền phải là số nguyên dương, đơn vị đồng. Nếu thiếu số tiền, số tiền không nguyên hoặc không dương, dừng xử lý lượt gửi đó và yêu cầu sửa số tiền. Không gọi bảng quyết định, kể cả khi phiếu đồng thời thiếu chứng từ.
2. **Sau khi số tiền hợp lệ mới kiểm tra chứng từ.** Nếu thiếu, trả lại để bổ sung; chưa chọn cấp và chưa giao phiếu cho người duyệt.
3. Khi đủ chứng từ, phiếu dưới **20.000.000 đồng** thuộc trưởng bộ phận; phiếu từ **đúng 20.000.000 đồng** trở lên thuộc giám đốc.
4. Người đề nghị không được tự duyệt. Nếu người dự kiến duyệt trùng người đề nghị, chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục. Không tự suy ra một cấp duyệt thay thế.
5. Thời gian chờ tính từ lần gửi đầu đến quyết định cuối cùng, có cả thời gian bổ sung chứng từ. Vì vậy, vòng gửi lại không được làm mất dấu thời điểm gửi đầu.

Bài này dùng chính sách gốc với ngưỡng 20 triệu đồng. Không thay ngưỡng trong khi thiết kế hoặc đi thử các ca dưới đây.

### Phiếu thử

| Phiếu/lượt gửi | Số tiền (đồng) | Chứng từ | Thông tin bổ sung |
|---|---:|---|---|
| P01 | 19.999.999 | Đủ | Ca dưới ngưỡng |
| P02 | 20.000.000 | Đủ | Ca đúng ngưỡng |
| P03 | 20.000.001 | Đủ | Ca trên ngưỡng |
| P04 | 12.000.000 | Thiếu lúc đầu | Được bổ sung trước quyết định cuối |
| P09 | 20.000.000 | Thiếu | Ca thiếu chứng từ tại đúng ngưỡng |
| P10 | 0 | Đủ | Ca số tiền không hợp lệ |
| P11 | 12.000.000 | Đủ | Người đề nghị cũng là trưởng bộ phận |
| P12, lần đầu | 0 | Thiếu | Hai lỗi cùng xuất hiện |
| P12, gửi lại lần hai | 20.000.000 | Vẫn thiếu | Chỉ sửa số tiền |
| P12, gửi lại lần cuối | 20.000.000 | Đủ | Đã sửa tiền và bổ sung chứng từ |

Các lượt P12 là cùng một phiếu được gửi lại, không phải ba phiếu độc lập. P09–P12 là ca kiểm thử biên riêng, không cộng vào mẫu đo thời gian chờ của dự án.

## 2. Chọn ranh giới và ký hiệu BPMN

### Một pool, nhiều lane

Có thể dùng một **pool “Tổ chức mua hàng”**, gồm các lane:

| Lane | Trách nhiệm trong phạm vi bài |
|---|---|
| Người đề nghị | Gửi phiếu, sửa số tiền, bổ sung chứng từ |
| Bộ phận mua hàng | Kiểm tra chứng từ, yêu cầu bổ sung, xử lý ủy quyền |
| Hệ thống | Xác thực số tiền, gọi quyết định chọn cấp, xác định người nhận, kiểm tra quyền và ghi nhận kết quả |
| Trưởng bộ phận / người được ủy quyền hợp lệ | Thực hiện quyết định trong phạm vi thẩm quyền trưởng bộ phận |
| Giám đốc / người được ủy quyền hợp lệ | Thực hiện quyết định trong phạm vi thẩm quyền giám đốc |

Phân công kiểm tra chứng từ cho bộ phận mua hàng là **lựa chọn thiết kế của mô hình tham khảo**. BA cần xác nhận với bên vận hành ai chịu trách nhiệm kết luận “đủ chứng từ”. Không mặc nhiên coi việc có tệp đính kèm là bằng chứng hồ sơ đã đầy đủ.

Trong cùng một pool, đường đi giữa các lane dùng **sequence flow**. Không dùng message flow chỉ vì công việc chuyển từ người đề nghị sang bộ phận mua hàng. Nếu tách các bên thành pool độc lập, cần mô hình hóa trao đổi thông điệp và trách nhiệm của từng bên tương ứng.

### Các phần tử cần dùng

| Phần tử | Vai trò | Cách dùng trong bài |
|---|---|---|
| Start Event | Điểm bắt đầu một phiên xử lý phiếu | Phiếu được gửi lần đầu |
| User Task | Công việc người dùng thực hiện qua hệ thống | Sửa phiếu, kiểm tra chứng từ, duyệt |
| Service Task | Công việc tự động | Xác thực số tiền, ghi nhận kết quả |
| Business Rule Task | Đánh giá quy tắc nghiệp vụ | Gọi quyết định chọn cấp duyệt |
| Exclusive Gateway, ký hiệu X | Chỉ đi một nhánh phù hợp | Hợp lệ/không hợp lệ, đủ/thiếu, hai cấp duyệt |
| End Event | Kết thúc phiên xử lý | Đã phê duyệt hoặc đã từ chối |
| Data Object / Data Association | Dữ liệu và quan hệ dữ liệu với bước xử lý | Phiếu, bộ chứng từ, kết quả chọn cấp, quyết định cuối |

Gateway không thực hiện việc kiểm tra thay cho task. Ví dụ, task “Kiểm tra số tiền” tạo kết quả hợp lệ hay không; gateway sử dụng kết quả đó để chọn nhánh.

Tương tự, task “Chọn cấp duyệt” trả về cấp cần xử lý. Gateway phía sau chỉ định tuyến theo kết quả, không phải nơi người dùng chọn tùy ý.

### Trả bổ sung không phải từ chối mua hàng

Hai kết quả này khác nhau:

- **Yêu cầu sửa/bổ sung:** Phiếu chưa sẵn sàng để duyệt; chờ người đề nghị thực hiện rồi kiểm tra lại.
- **Từ chối:** Người có thẩm quyền đã đưa ra quyết định cuối về đề nghị.

Trong mô hình tham khảo, một phiếu giữ nguyên phiên xử lý khi chờ sửa/bổ sung. User Task của người đề nghị thể hiện công việc đang chờ; không cần End Event rồi tạo phiếu mới cho mỗi lần bổ sung. Cách này giúp bảo toàn lịch sử và thời điểm gửi đầu.

Nếu hệ thống thực tế bắt buộc kết thúc phiên mỗi lần trả lại, BA phải bổ sung cách liên kết các phiên bằng mã phiếu ổn định và vẫn giữ mốc gửi đầu. Không được đổi định nghĩa thời gian chờ chỉ để phù hợp cấu trúc phần mềm.

## 3. Bài thực hành

Trước khi xem mô hình tham khảo, hãy hoàn thành bốn việc:

### Việc 1: Vẽ luồng chính

Từ “Phiếu được gửi”, đưa phiếu hợp lệ, đủ chứng từ đến đúng người có quyền duyệt và kết thúc bằng một quyết định được ghi nhận.

Đánh dấu rõ:

- Bước kiểm tra số tiền.
- Bước kiểm tra chứng từ.
- Điểm gọi quyết định chọn cấp.
- Điểm xác nhận người duyệt không phải người đề nghị.
- Hai nhánh cấp duyệt và hai kết quả cuối.

### Việc 2: Thêm các vòng xử lý lại

Thể hiện riêng vòng sửa số tiền và vòng bổ sung chứng từ. Với mỗi vòng, ghi rõ quay lại bước nào và dữ liệu nào phải giữ.

Đừng đưa phiếu vừa bổ sung chứng từ thẳng vào hàng chờ duyệt. Người đề nghị có thể đã chỉnh phiếu; mỗi lượt gửi lại phải bắt đầu bằng kiểm tra số tiền.

### Việc 3: Gắn dữ liệu và trách nhiệm

Với mỗi task, ghi một dòng: ai thực hiện, đọc dữ liệu gì, tạo kết quả gì. Với bước gọi quyết định, ghi đầu vào, đầu ra và điều kiện được phép gọi.

Với bước xử lý ủy quyền, nêu rõ điều kiện nào cho phép phiếu tiếp tục. Nếu chưa có người được ủy quyền hợp lệ, phiếu phải còn chờ, không được tự động bỏ qua kiểm tra.

### Việc 4: Đi thử phiếu trên sơ đồ

Dùng từng dòng dữ liệu P01–P04 và P09–P12. Ghi đường đi dự kiến trước khi chạy thử. Với P12, kiểm tra riêng từng lượt gửi.

Bàn giao:

1. Một sơ đồ BPMN có pool, lane, task, gateway, điều kiện nhánh và điểm kết thúc.
2. Một bảng mô tả các bước và hợp đồng gọi quyết định.
3. Một bảng đường đi cho các phiếu thử.
4. Danh sách điểm cần người phụ trách quy trình xác nhận.

**Dừng ở đây nếu bạn đang tự thực hành. Phần dưới là mô hình tham khảo để đối chiếu sau khi làm bài.**

## 4. Tự đối chiếu: cấu trúc To-Be tham khảo

### 4.1. Luồng logic tổng thể

Sơ đồ Mermaid sau minh họa **logic xử lý**, không phải tệp BPMN chuẩn. Khi dựng trong công cụ BPMN, dùng loại phần tử và lane trong bảng ở mục 4.2; các hình chữ nhật Mermaid không tự biểu thị đúng loại task BPMN.

```mermaid
flowchart TD
    E01(("E01: Phiếu được gửi"))
    T01["T01: Hệ thống kiểm tra số tiền"]
    G01{"G01: Số tiền hợp lệ?"}
    T02["T02: Thông báo yêu cầu sửa số tiền"]
    T03["T03: Người đề nghị sửa và gửi lại"]
    T04["T04: Mua hàng kiểm tra chứng từ"]
    G02{"G02: Đủ chứng từ?"}
    T05["T05: Mua hàng yêu cầu bổ sung"]
    T06["T06: Người đề nghị bổ sung và gửi lại"]
    T07["T07: Gọi quyết định D01 chọn cấp duyệt"]
    T08["T08: Xác định người duyệt dự kiến theo cấp"]
    T09["T09: Kiểm tra danh tính và thẩm quyền người duyệt"]
    G03{"G03: Người duyệt hợp lệ, không tự duyệt?"}
    T10["T10: Mua hàng xử lý ủy quyền"]
    G04{"G04: Cấp duyệt từ D01?"}
    T11["T11: Trưởng bộ phận hoặc người được ủy quyền quyết định"]
    T12["T12: Giám đốc hoặc người được ủy quyền quyết định"]
    G05{"G05: Gộp một nhánh duyệt"}
    T13["T13: Ghi quyết định cuối và thông báo"]
    G06{"G06: Quyết định cuối?"}
    E02(("E02: Đã phê duyệt"))
    E03(("E03: Đã từ chối"))

    E01 --> T01 --> G01
    G01 -->|"Không"| T02 --> T03 --> T01
    G01 -->|"Có"| T04 --> G02
    G02 -->|"Không"| T05 --> T06 --> T01
    G02 -->|"Có"| T07 --> T08 --> T09 --> G03
    G03 -->|"Không"| T10 --> T09
    G03 -->|"Có"| G04
    G04 -->|"Trưởng bộ phận"| T11 --> G05
    G04 -->|"Giám đốc"| T12 --> G05
    G05 --> T13 --> G06
    G06 -->|"Phê duyệt"| E02
    G06 -->|"Từ chối"| E03
```

“Dừng” khi số tiền không hợp lệ có nghĩa là **không đánh giá tiếp trong lượt gửi đó**. Phiên xử lý chuyển sang chờ sửa ở T03. Chỉ khi người đề nghị gửi lại mới quay về T01.

G05 là gateway XOR hội tụ, không phải gateway song song. Một phiếu chỉ đi qua một cấp duyệt; không đợi cả trưởng bộ phận và giám đốc cùng xử lý.

### 4.2. Đặc tả phần tử để dựng lại bằng BPMN

| Mã | Loại BPMN / lane | Đầu vào và đầu ra cần thể hiện |
|---|---|---|
| E01 | Start Event / Người đề nghị | Bắt đầu xử lý phiếu đã gửi; ghi nhận mã phiếu và thời điểm gửi đầu |
| T01 | Service Task / Hệ thống | Đọc số tiền hiện tại; trả kết quả có phải số nguyên dương hay không |
| G01 | Exclusive Gateway / Hệ thống | Có → T04; không → T02; hai nhánh loại trừ nhau |
| T02 | Service Task / Hệ thống | Ghi lỗi số tiền, chuyển phiếu về chờ sửa; không gọi D01 |
| T03 | User Task / Người đề nghị | Sửa và gửi lại cùng phiếu; hoàn tất task mới quay về T01 |
| T04 | User Task / Bộ phận mua hàng | Đối chiếu bộ chứng từ với yêu cầu; ghi kết luận và nội dung thiếu nếu có |
| G02 | Exclusive Gateway / Bộ phận mua hàng | Đủ → T07; thiếu → T05; không có đường đi thẳng từ nhánh thiếu đến người duyệt |
| T05 | User Task / Bộ phận mua hàng | Gửi yêu cầu bổ sung có nội dung cụ thể; ghi nhận phiếu chờ bổ sung |
| T06 | User Task / Người đề nghị | Bổ sung và gửi lại; giữ lịch sử, quay về T01 |
| T07 | Business Rule Task / Hệ thống | Gọi D01 bằng dữ liệu đã kiểm tra; nhận cấp duyệt, chưa tạo quyền phê duyệt |
| T08 | Service Task / Hệ thống | Từ cấp đã chọn, tra người dự kiến nhận theo phân công được quản lý |
| T09 | Service Task / Hệ thống | Kiểm tra danh tính, quyền theo cấp và điều kiện người duyệt khác người đề nghị |
| G03 | Exclusive Gateway / Hệ thống | Hợp lệ → G04; chưa hợp lệ hoặc trùng người đề nghị → T10 |
| T10 | User Task / Bộ phận mua hàng | Xử lý ủy quyền; chỉ hoàn tất khi có thông tin người được ủy quyền để kiểm tra lại tại T09 |
| G04 | Exclusive Gateway / Hệ thống | Định tuyến theo cấp D01 đã trả về, không theo ý chọn của người gửi |
| T11 | User Task / Trưởng bộ phận hoặc người được ủy quyền | Nhận nhiệm vụ sau khi qua T09; tạo quyết định phê duyệt hoặc từ chối thuộc thẩm quyền trưởng bộ phận |
| T12 | User Task / Giám đốc hoặc người được ủy quyền | Nhận nhiệm vụ sau khi qua T09; tạo quyết định phê duyệt hoặc từ chối thuộc thẩm quyền giám đốc |
| G05 | Exclusive Gateway hội tụ / Hệ thống | Gộp một trong hai đường xử lý; không đồng bộ hai người duyệt |
| T13 | Service Task / Hệ thống | Lưu quyết định, người thực hiện, thời điểm cuối và thông báo kết quả |
| G06 | Exclusive Gateway / Hệ thống | Tách theo quyết định cuối đã lưu: phê duyệt hoặc từ chối |
| E02, E03 | End Event / Hệ thống | Phiếu hoàn tất với kết quả tương ứng |

Chỉ T11 hoặc T12 mới là bước giao quyền thao tác duyệt. T08 chỉ xác định người nhận **dự kiến**, không đưa phiếu vào hàng chờ của người đó.

T10 không cho phép bộ phận mua hàng tự duyệt thay. Nếu chưa có người được ủy quyền đúng thẩm quyền và khác người đề nghị, công việc ủy quyền còn mở. Sau khi có đề xuất người được ủy quyền, phải qua T09 lần nữa; không nối T10 trực tiếp đến T11 hoặc T12.

Đầu ra bình thường của T07 chỉ có hai cấp đã quy định. Nếu hệ thống gặp đầu ra rỗng hoặc lỗi gọi quyết định, đó không phải lý do để mặc định chuyển trưởng bộ phận. Cần giữ phiếu chưa giao quyền, ghi lỗi để xử lý; cách cảnh báo và vận hành khi lỗi là điểm phải đặc tả thêm trước triển khai.

### 4.3. Hợp đồng tại điểm gọi quyết định D01

Để người triển khai không hiểu Business Rule Task như một hộp đen, BA ghi rõ:

| Nội dung | Đặc tả trong bài |
|---|---|
| Câu hỏi nghiệp vụ | Phiếu đã hợp lệ và đủ chứng từ thuộc cấp duyệt nào? |
| Điều kiện trước khi gọi | T01 xác nhận số tiền nguyên dương; T04 xác nhận đủ chứng từ |
| Đầu vào | Số tiền theo đồng và kết quả đủ chứng từ của lượt gửi hiện tại |
| Chính sách áp dụng | Ngưỡng gốc 20.000.000 đồng; dưới ngưỡng thuộc trưởng bộ phận, từ ngưỡng thuộc giám đốc |
| Đầu ra dùng để định tuyến | Cấp trưởng bộ phận hoặc cấp giám đốc |
| Không phải đầu ra của D01 | Quyết định đồng ý/từ chối mua hàng; quyền tự duyệt; danh tính người được ủy quyền |
| Bằng chứng cần lưu | Dữ liệu đã dùng, kết quả chọn cấp và chính sách áp dụng |

Bảng DMN dùng chung của dự án có thể trả cả “Trả bổ sung” cho phiếu thiếu chứng từ sau khi số tiền hợp lệ. Trong To-Be này, G02 đã chặn trường hợp đó trước T07, nên trên đường đi bình thường chỉ gọi D01 khi chứng từ đã đủ. Không vì bảng có dòng “Trả bổ sung” mà bỏ bước kiểm tra chứng từ hoặc gọi bảng trước khi xác thực số tiền.

Một nguyên tắc thiết kế hữu ích là dùng cùng dữ liệu đã được kiểm tra để gọi quyết định và giao việc. Nếu phiếu bị sửa trong khoảng đó, phải có cơ chế bảo đảm không giao quyền dựa trên kết quả cũ. Cách khóa phiên bản phiếu hoặc tái kiểm tra là nội dung BA cần thống nhất với nhóm triển khai, không tự coi là đã được giải quyết bởi gateway.

## 5. Tự đối chiếu: đường đi của phiếu thử

Bảng này kiểm tra đường đi và cấp được phép nhận. Kết quả “được chuyển” chưa có nghĩa phiếu chắc chắn được phê duyệt; người có thẩm quyền vẫn có thể từ chối.

| Phiếu/lượt gửi | Đường đi quan trọng | Kết quả mong đợi |
|---|---|---|
| P01 | T01 đạt → T04 đủ → T07 → kiểm tra người duyệt → T11 | Thuộc trưởng bộ phận vì 19.999.999 < 20.000.000 |
| P02 | T01 đạt → T04 đủ → T07 → kiểm tra người duyệt → T12 | Thuộc giám đốc vì đúng 20.000.000; trưởng bộ phận không được phê duyệt thay |
| P03 | T01 đạt → T04 đủ → T07 → kiểm tra người duyệt → T12 | Thuộc giám đốc vì trên ngưỡng |
| P04, lúc đầu | T01 đạt → T04 thiếu → T05 → T06 | Chờ bổ sung, chưa gọi chọn cấp và chưa giao người duyệt |
| P04, sau bổ sung | T06 → T01 đạt → T04 đủ → T07 → kiểm tra người duyệt → T11 | Thuộc trưởng bộ phận; vẫn giữ thời điểm gửi đầu |
| P09 | T01 đạt → T04 thiếu → T05 → T06 | Trả bổ sung dù số tiền đúng ngưỡng; chưa vào hàng chờ giám đốc |
| P10 | T01 không đạt → T02 → T03 | Yêu cầu sửa số tiền; không qua T04 hoặc T07 trong lượt gửi này |
| P11 | T01 đạt → T04 đủ → T07 chọn cấp trưởng bộ phận → T09 phát hiện trùng → T10 | Chờ xử lý ủy quyền; người đề nghị không có quyền tự duyệt |
| P12, lần đầu | T01 không đạt → T02 → T03 | Chỉ xử lý lỗi số tiền trước, chưa đánh giá chứng từ và chưa gọi D01 |
| P12, lần hai | T01 đạt → T04 thiếu → T05 → T06 | Số tiền đã đúng nhưng vẫn trả bổ sung; chưa giao giám đốc |
| P12, lần cuối | T01 đạt → T04 đủ → T07 → kiểm tra người duyệt → T12 | Thuộc giám đốc theo ngưỡng gốc |

Với P01–P03, P04 sau bổ sung và P12 lần cuối, việc đến T11/T12 còn phụ thuộc T09 xác nhận người duyệt hợp lệ. Dữ liệu không nêu xung đột danh tính cho các ca này; không được hiểu sự vắng mặt thông tin xung đột là cho phép bỏ kiểm tra.

### Ba phép thử cấu trúc sơ đồ

**Thử đường tắt:** Tìm mọi đường từ E01 đến T11/T12. Nếu có đường bỏ T01, T04, T07 hoặc T09, mô hình chưa thể hiện đủ kiểm soát bắt buộc.

**Thử ngưỡng:** Đi lần lượt P01, P02, P03. Nếu P02 đến trưởng bộ phận, đã để lọt lỗi ở dấu bằng. Trong dữ liệu hiện trạng, P02 từng được chuyển sai cấp; To-Be phải loại được lỗi đó.

**Thử vòng lặp:** Đi P12 qua đủ ba lượt. Nếu lần đầu tới T07, lần hai tới giám đốc hoặc lần cuối vẫn bị giữ do dùng kết quả thiếu chứng từ cũ, vòng xử lý lại chưa đúng.

## 6. Dữ liệu cần giữ để đo sau thay đổi

BPMN giúp biết đo tại đâu; bản thân hình vẽ không tạo ra bằng chứng hiệu quả. Tại tối thiểu các điểm sau, cần có nhật ký liên kết cùng mã phiếu:

| Điểm ghi nhận | Dữ liệu cần giữ | Lý do |
|---|---|---|
| E01 | Mã phiếu, người đề nghị, thời điểm gửi đầu | Mốc bắt đầu thời gian chờ |
| Mỗi lượt gửi lại | Thời điểm, nội dung thay đổi, phiên bản phiếu/chứng từ | Phân biệt các lượt mà không tạo phiếu đo mới |
| T01, T04 | Kết quả kiểm tra và lý do chưa đạt | Chứng minh đúng thứ tự kiểm tra |
| T07 | Số tiền đã kiểm tra, kết quả chọn cấp, chính sách áp dụng | Đối chiếu cấp mong đợi |
| Khi giao T11/T12 | Cấp nhận đầu tiên sau khi đủ chứng từ, người thực nhận | Đo sai cấp bằng việc giao thực tế, không chỉ bằng đầu ra D01 |
| T09, T10 | Kết quả kiểm tra xung đột, căn cứ ủy quyền nếu có | Chứng minh không tự duyệt |
| T13 | Quyết định cuối, người thực hiện, thời điểm cuối | Mốc kết thúc thời gian chờ và bằng chứng hoàn tất |

Không ghi đè thời điểm gửi đầu bằng thời điểm bổ sung xong. Không ghi nhận việc trả bổ sung là quyết định cuối. Cũng không lấy “cấp được tính ra” thay cho “cấp nhận đầu tiên” khi kiểm tra sai cấp: bảng quyết định có thể đúng nhưng cấu hình giao việc vẫn sai.

Các công thức KPI và phân tích mức cải thiện thuộc bài đo lường sau. Ở đây, nhiệm vụ là thiết kế luồng và vị trí ghi dữ liệu để các phép đo đó kiểm tra lại được.

## 7. Lỗi thường gặp và điểm cần xác nhận

### Lỗi cần sửa ngay trên mô hình

| Lỗi | Hậu quả | Sửa theo hướng |
|---|---|---|
| So số tiền với ngưỡng trước khi biết số tiền hợp lệ | Phiếu thiếu/0/không nguyên có thể bị định tuyến | Đặt T01 và G01 trước mọi lời gọi D01 |
| Chọn giám đốc cho P09 rồi mới đòi chứng từ | Tái tạo điểm nghẽn hiện trạng | Đưa nhánh thiếu về bổ sung trước T07 |
| Gộp hai nhánh duyệt bằng gateway song song | Quy trình có thể đợi một nhánh không bao giờ chạy | Dùng XOR hội tụ |
| Đường từ bổ sung đi thẳng vào bước duyệt | Bỏ qua kiểm tra tiền và có thể dùng cấp cũ | Quay về T01 trên cùng mã phiếu |
| Kết thúc phiếu khi trả bổ sung nhưng không liên kết lần gửi lại | Mất lịch sử và sai thời gian chờ | Giữ phiên chờ hoặc liên kết đầy đủ các phiên |
| Cho người đề nghị tự duyệt vì “đúng vai trò” | Đúng cấp nhưng sai người được quyền | Kiểm tra danh tính trước giao nhiệm vụ |
| Vẽ xử lý ủy quyền như một nhánh tự động thành công | Phiếu tiếp tục dù chưa có căn cứ ủy quyền | Giữ công việc chờ và tái kiểm tra người được ủy quyền |

### Điểm BA cần xác nhận trước triển khai

- Danh mục chứng từ bắt buộc theo loại mua hàng, người chịu trách nhiệm xác nhận và bằng chứng đã kiểm tra.
- Quy định ủy quyền, người có quyền xác lập ủy quyền và cách chứng minh hiệu lực.
- Quy tắc xử lý khi không tìm được người duyệt hợp lệ hoặc khi dịch vụ quyết định bị lỗi.
- Cách xử lý phiếu bị thay đổi sau kiểm tra nhưng trước khi người duyệt thao tác.
- Người vận hành xem và xử lý danh sách phiếu chờ sửa, chờ bổ sung, chờ ủy quyền như thế nào.

Đây là các khoảng trống cần làm rõ, không phải quyền cho BA tự đặt thêm chính sách. Không tự thêm cấp “kế toán”, cho mua hàng duyệt thay hoặc tự động đồng ý khi quá hạn nếu đề bài chưa quy định.

## 8. Tiêu chí hoàn thành bài

Tự chấm theo bốn tiêu chí, mỗi tiêu chí 0–2 điểm: 0 nếu thiếu, 1 nếu có nhưng thiếu bằng chứng, 2 nếu người khác kiểm tra lại được.

1. **Phạm vi và trách nhiệm:** Có tác nhân, lane, điểm bắt đầu/kết thúc và người xác nhận các trách nhiệm còn mở.
2. **Nhất quán quy tắc:** Thứ tự tiền → chứng từ → chọn cấp → kiểm tra người duyệt được thể hiện; các ca biên đi đúng đường.
3. **Truy vết và bằng chứng:** Mỗi đường thử gắn được với mã bước, dữ liệu đầu vào và kết quả phải quan sát.
4. **Giải thích thiết kế:** Nêu được vì sao chuyển bước kiểm tra chứng từ lên trước, rủi ro còn lại và dữ liệu cần thu để đo sau thay đổi.

Nếu P02/P09/P12 bị chuyển sai hoặc P11 tự duyệt được, bài chưa đạt dù tổng điểm cao. Sửa đúng đường đi gây lỗi và thử lại chính phiếu đã để lọt.

**Điểm cốt lõi:** To-Be tốt không chỉ có đường đi nhanh hơn. Nó làm rõ khi nào phiếu được phép tiếp tục, ai được phép quyết định và bằng chứng nào chứng minh quy trình đã chạy đúng.
