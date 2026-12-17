# Mô hình hóa ca sử dụng (use case) và quan hệ giữa các ca sử dụng

Sơ đồ use case giúp các bên cùng nhìn phạm vi chức năng theo góc nhìn những vai trò tương tác với hệ thống. Nó trả lời ai sử dụng hệ thống để đạt mục tiêu gì và các phần hành vi liên quan thế nào. Để hiểu thứ tự kiểm tra, điều kiện thất bại hoặc dữ liệu được tạo, BA còn cần mô tả kịch bản, quy tắc và các mô hình hành vi phù hợp.

Bài học thuộc chương **Kịch bản và chức năng** của module **BUSINESS_ANALYSIS**. Use case nối nhu cầu khảo sát với chức năng, BPMN, DMN, đặc tả và nghiệm thu. Nó cũng giúp chọn tình huống Fit–Gap, xác định giao diện hệ thống và phạm vi đối soát SQL. Các ký pháp được trình bày theo cách dùng UML, với ví dụ học tập giữ rõ những giả định bổ sung.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Xác định chủ thể được mô hình hóa, ranh giới và actor.
- Đặt tên ca sử dụng theo mục tiêu có ý nghĩa với vai trò tương tác.
- Phân biệt association, include, extend và generalization.
- Vẽ đúng hướng quan hệ và không dùng chúng thay cho trình tự nghiệp vụ.
- Liên kết sơ đồ với luồng chính, luồng thay thế, quy tắc, dữ liệu và ca kiểm chứng.

## 2. Actor, chủ thể và ca sử dụng

### 2.1. Actor là vai trò ở ngoài chủ thể được mô hình hóa

Actor biểu diễn một vai trò tương tác với chủ thể, có thể do con người, hệ thống khác hoặc thiết bị ngoài đảm nhiệm. Một người có thể đóng nhiều vai trò; nhiều người có thể đóng cùng vai trò. Điều quyết định là quan hệ với ranh giới đã chọn, không phải họ có thuộc công ty hay không. [Nguồn: Sparx Systems – Actor, dẫn giải UML](https://sparxsystems.com/resources/user-guides/17.0/large-print/model-domains/uml-models.pdf#page=283).

Nếu chủ thể là phần mềm phiếu chi, nhân viên trong công ty vẫn là actor bên ngoài phần mềm. Cơ sở dữ liệu nằm trong giải pháp không tự trở thành actor chỉ vì phần mềm đọc/ghi nó. Một dịch vụ ngoài chỉ là actor trong mô hình khi thực sự có tương tác liên quan đến ca sử dụng đang xem.

### 2.2. Ranh giới cần được nói trước

| Chủ thể được chọn | Điều thường nằm trong phạm vi | Điều cần mô hình khác hoặc khảo sát thêm |
|---|---|---|
| Phần mềm tiếp nhận–định tuyến phiếu | Nhận đầu vào, phản hồi, dùng trạng thái chứng từ và chọn cấp. | Toàn bộ quyết định chi, thanh toán hoặc nhân sự kiểm tra nếu chưa được giao. |
| Toàn dịch vụ xử lý phiếu | Có thể gồm cả công việc con người và phần mềm theo phạm vi. | Cần phân biệt các vai trò ngoài dịch vụ với người làm bên trong. |
| Một hệ thống nhận sự kiện giao hàng | Tiếp nhận, xử lý và cung cấp kết quả thuộc hệ thống đó. | Hành vi nội bộ của đối tác phát nếu nằm ngoài ranh giới. |

Không trộn hai ranh giới trong cùng sơ đồ mà không giải thích. “Hệ thống” đứng ở vị trí actor của chính nó thường là dấu hiệu ranh giới chưa rõ. Chủ thể không cần một actor tên Hệ thống để mô tả mọi xử lý nội bộ.

### 2.3. Use case mô tả mục tiêu hoặc phần hành vi có ý nghĩa

Tên nên dùng động từ và đối tượng, như “Gửi phiếu chi”, “Gửi lại phiếu sau bổ sung”, “Tra cứu tình trạng phiếu”. “Bấm nút gửi”, “Nhập ô số tiền” hoặc “Ghi bảng dữ liệu” thường là bước hoặc chi tiết giao diện/thiết kế, chưa cần trở thành ca riêng ở mức mục tiêu người dùng.

Có thể tách phần hành vi dùng chung thành ca được include khi điều đó giúp mô hình rõ hơn. Không phải mọi oval đều cần một actor khởi tạo riêng. Tuy nhiên, mô hình cần giải thích phần dùng chung phục vụ các mục tiêu nào, tránh một danh sách thao tác nội bộ không có bối cảnh.

## 3. Association: vai trò nào tham gia ca nào?

Association giữa actor và use case được vẽ bằng đường liền. Nó cho biết vai trò tham gia tương tác với hành vi, không tự mô tả bước nào trước, ai gửi dữ liệu trước hoặc ai có quyền phê duyệt một tài liệu yêu cầu.

Ví dụ: người gửi liên kết với “Gửi phiếu chi”. Nếu người kiểm tra nhập kết quả chứng từ vào phần mềm, họ có thể liên kết với ca “Ghi nhận kết quả kiểm tra chứng từ” sau khi phạm vi, quyền và hành vi đó được xác nhận.

Không vẽ người duyệt nối với mọi ca chỉ vì chức danh cao. Cần tương tác thực và quyền trong phạm vi tương ứng. Một bên liên quan chỉ nhận báo cáo dự án hoặc xác nhận chính sách chưa tự là actor của phần mềm nếu không có tương tác trong mô hình.

### 3.1. Actor và phân quyền không hoàn toàn trùng nhau

Sơ đồ cho biết vai trò liên quan đến ca, nhưng chưa đủ đặc tả quyền theo đơn vị, đối tượng, trạng thái hoặc ủy quyền. Những điều đó cần quy tắc và mô tả riêng.

Nếu cùng ca “Tra cứu phiếu” phục vụ hai vai trò, không suy họ được nhìn mọi phiếu của nhau. Phải giữ điều kiện dữ liệu được phép xem và nguồn thẩm quyền. Không tự thêm quyền vì một đường association đã được vẽ.

## 4. Include: chèn phần hành vi được dùng chung

`A «include» B` nghĩa là hành vi của B được chèn vào A tại nơi mô tả tương ứng. Quan hệ phù hợp khi tách một phần hành vi được dùng lại, giúp tránh chép nhiều bản và giữ cách thực hiện nhất quán. Mũi tên nét đứt đi **từ ca bao gồm A đến ca được bao gồm B**. [Nguồn: Sparx Systems – Include, dẫn giải UML 2.5.1](https://www.sparxsystems.com/enterprise_architect_user_guide/17.0/modeling_languages/include.html).

```text
Ca bao gồm A  - - - «include» - - ->  Ca được bao gồm B
```

Nội dung B là một phần được mô hình xác định để A thực hiện, không dùng include như nhãn cho một tính năng tùy ý có thể bỏ. Khi cần nói đoạn luồng nào dẫn đến điểm bao gồm hoặc kết thúc trước đó, phải mô tả trong hành vi; sơ đồ include tự nó không biểu diễn thứ tự hay điều kiện chi tiết.

### 4.1. Ví dụ phù hợp và giới hạn

Nếu “Gửi phiếu mới” và “Gửi lại phiếu” đều thực hiện cùng một hành vi tiếp nhận theo quy tắc, có thể tách ca “Tiếp nhận phiếu theo quy tắc” và để hai ca include nó. Phần tiếp nhận phải chứa cả nhánh không hợp lệ, thiếu chứng từ và đủ điều kiện, không giả định mọi lần gọi đều đi đến chọn cấp.

Việc dùng lại ở ca gửi lại là một chính sách cần xác nhận. Trong ví dụ mục 8, bài nêu rõ giả định mô hình này để học ký pháp; nó chưa tự quyết định quy tắc mã, trạng thái hoặc quyền đối với phiếu gửi lại trong một dự án thật.

Không nên để ca “Tiếp nhận mọi phiếu” include thẳng “Chọn cấp duyệt” mà bỏ các nhánh có thể kết thúc trước chọn cấp. Điều đó dễ làm người đọc hiểu chọn cấp xảy ra cho cả phiếu thiếu điều kiện. Có thể giữ quyết định này trong luồng của ca chung và chỉ thực hiện khi đủ điều kiện.

### 4.2. Đăng nhập không tự là include của mọi ca

Nếu phiên đã được xác thực là điều kiện trước, có thể ghi tiền điều kiện thay vì vẽ mọi ca include “Đăng nhập” và khiến mỗi lần sử dụng đều có vẻ phải chạy lại đăng nhập. Cách mô hình hóa phụ thuộc phạm vi và hành vi thật, không phải quy tắc bắt buộc mọi sơ đồ phải có một oval đăng nhập.

## 5. Extend: bổ sung hành vi tại điểm mở rộng

`E «extend» B` bổ sung hành vi E vào ca cơ sở B tại những điểm mở rộng được xác định, có thể theo điều kiện. B được định nghĩa và có ý nghĩa độc lập với E. Mũi tên nét đứt đi **từ ca mở rộng E về ca cơ sở B**. [Nguồn: Sparx Systems – Extend, dẫn giải UML 2.5.1](https://sparxsystems.org/enterprise_architect_user_guide/17.2/modeling_languages/extend.html).

```text
Ca mở rộng E  - - - «extend» - - ->  Ca cơ sở B
```

Cần nói rõ điểm mở rộng nằm ở đâu, điều kiện nào áp dụng nếu có và hành vi quay lại hoặc kết thúc thế nào. “Tùy chọn” không có nghĩa nhóm triển khai được bỏ một quy tắc bắt buộc. Khi điều kiện đã được quy định phải xử lý, hành vi tương ứng phải được đáp ứng.

### 5.1. Ví dụ riêng để học quan hệ

Giả sử phạm vi bổ sung đã được chấp thuận cho phép người gửi tra cứu tình trạng, rồi yêu cầu xem lịch sử theo quyền. Có thể mô hình:

- Ca cơ sở: “Tra cứu tình trạng phiếu”, tự hoàn thành bằng việc hiển thị tình trạng được phép xem.
- Điểm mở rộng: sau khi đã hiển thị tình trạng.
- Ca mở rộng: “Xem lịch sử xử lý”.
- Điều kiện: người dùng yêu cầu và có quyền theo cơ chế đã xác nhận.

Đây là ví dụ bổ sung giả lập, chưa có trong quy tắc phiếu chi ban đầu. Nó giúp học extend, không tự đưa chức năng lịch sử hoặc chính sách quyền vào phạm vi phải xây.

### 5.2. Không phải mọi nhánh lỗi đều cần một ca extend

Tiền không hợp lệ hoặc hồ sơ thiếu có thể được mô tả bằng luồng thay thế ngay trong ca tiếp nhận. Không cần biến mỗi thông báo hoặc mỗi điều kiện thành một oval mở rộng.

Nếu thiếu chứng từ là một nhánh bắt buộc của tiếp nhận, ghi nó là extend rồi giải thích “có thể bỏ để xử lý nhanh” là sai nghĩa nghiệp vụ. Việc chọn dùng luồng thay thế hay tách mô-đun không làm thay đổi thứ tự và điều kiện đã được giao.

## 6. Generalization: quan hệ chuyên biệt hóa

Generalization cho biết một phần tử chuyên biệt là một dạng của phần tử tổng quát, khác với include là dùng một phần hành vi. Nó có thể áp dụng giữa các actor hoặc giữa các use case. Hướng đường liền với tam giác rỗng đi **từ phần tử con đến phần tử cha**. IBM mô tả quan hệ này như quan hệ phần tử con dựa trên và kế thừa những đặc điểm/quan hệ của phần tử cha. [Nguồn: IBM – Relationships in use-case diagrams](https://www.ibm.com/docs/en/dma?topic=diagrams-relationships-in-use-case).

```text
Phần tử chuyên biệt  ─────▷  Phần tử tổng quát
                         tam giác rỗng ở phía cha
```

Cần kiểm tra câu “con là một dạng của cha” có đúng về mục tiêu và quan hệ không. Không dùng generalization như cây phòng ban hoặc sơ đồ quản lý nhân sự.

### 6.1. Ví dụ use case giả lập

Giả sử đã có nhu cầu “Xuất báo cáo” với ý nghĩa chung tạo một bản kết quả theo phạm vi, có thể có hai dạng chuyên biệt “Xuất báo cáo CSV” và “Xuất báo cáo PDF”. Hai ca con có thể kế thừa mục tiêu/điều kiện chung rồi đặc tả định dạng riêng, nếu mô hình thật sự cần sự phân biệt đó.

Đây là ví dụ học ký pháp, không phải yêu cầu báo cáo của tình huống đã được chấp thuận. Nếu khác biệt chỉ là một lựa chọn định dạng nhỏ, có thể một ca với tham số và luồng tương ứng dễ hiểu hơn hai ca con.

### 6.2. Thận trọng khi tổng quát hóa actor duyệt

Có thể xem “Người duyệt” là vai trò tổng quát, với các vai trò chuyên biệt chỉ khi chúng thật sự chia sẻ các tương tác đã xác định. Tuy nhiên, trưởng bộ phận và giám đốc có phạm vi phiếu khác nhau theo quy tắc tiền; không được vẽ giám đốc là con của trưởng bộ phận rồi suy mọi quyền được thừa kế theo tuyến chức danh.

Sơ đồ actor không thay bảng điều kiện phân quyền. Nếu chưa có chức năng tương tác duyệt trong phạm vi, có thể chưa cần đưa cấu trúc actor này vào sơ đồ tiếp nhận–định tuyến.

## 7. Bảng đối chiếu quan hệ

| Quan hệ | Đọc bằng lời | Hướng | Điều không được suy ra |
|---|---|---|---|
| Association | Actor tham gia ca. | Đường liền giữa actor và ca trong ví dụ. | Thứ tự, luồng dữ liệu đầy đủ hoặc quyền vô hạn. |
| Include | A dùng hành vi B như phần được bao gồm. | A → B, nét đứt, `«include»`. | Đây là bước kế tiếp trong một quy trình hoặc tùy ý bỏ B. |
| Extend | E bổ sung hành vi vào B tại điểm mở rộng. | E → B, nét đứt, `«extend»`. | Mọi trường hợp “nếu” phải tách oval, hoặc quy tắc được bỏ khi muốn. |
| Generalization | Con là dạng chuyên biệt của cha. | Con → cha, nét liền, tam giác rỗng ở cha. | Tuyến cấp quản lý hay cơ chế dùng một phần hành vi như include. |

Nếu mục tiêu là biểu diễn kiểm tra tiền trước chứng từ, rồi nhánh ngưỡng, dùng luồng chữ, activity hoặc BPMN và bảng quy tắc/DMN. Hai đường include đến hai ca không tự bảo đảm thứ tự trái–phải trên hình.

## 8. Mô hình phiếu chi: sơ đồ và mô tả phải phối hợp

### 8.1. Phạm vi cùng dữ kiện bắt buộc

Chủ thể là **phần mềm tiếp nhận và định tuyến phiếu chi**. Phần mềm nhận dữ liệu phiếu, dùng kết quả kiểm tra chứng từ từ nguồn có thẩm quyền và phản hồi kết quả tiếp nhận/định tuyến. Quy tắc:

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Hợp lệ và đủ chứng từ: **trưởng bộ phận** dưới 20.000.000 đồng; **giám đốc** từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Danh mục chứng từ chi tiết, quyền xác nhận và cơ chế ủy quyền chưa được cung cấp. Ca không tự biến việc tải tệp thành xác nhận đủ. Phần quyết định đồng ý chi/thanh toán chưa được đặc tả từ các dữ kiện này.

### 8.2. Giả định mô hình riêng để minh họa include

Trong sơ đồ học tập, giả sử người gửi có hai mục tiêu: gửi phiếu mới và gửi lại sau bổ sung. Cả hai đều đi qua cùng hành vi tiếp nhận theo quy tắc với dữ liệu được cung cấp cho lần đó. Chính sách gửi lại, mã và lịch sử phải được xác nhận trong bối cảnh thật; giả định này chưa cho phép xóa lịch sử hoặc tự mở lại phiếu đã có quyết định.

Mã PlantUML sau mô tả ký pháp UML; đây là nội dung sơ đồ trong bài, không phải lệnh thực thi giao dịch:

```plantuml
@startuml
left to right direction
actor "Người gửi phiếu" as Sender

rectangle "Phần mềm tiếp nhận và định tuyến phiếu chi" {
  usecase "UC-01\nGửi phiếu mới" as Submit
  usecase "UC-02\nGửi lại sau bổ sung" as Resubmit
  usecase "UC-03\nTiếp nhận phiếu\ntheo quy tắc" as Intake
}

Sender -- Submit
Sender -- Resubmit
Submit ..> Intake : <<include>>
Resubmit ..> Intake : <<include>>
@enduml
```

UC-03 là phần hành vi chung hỗ trợ hai mục tiêu, nên không cần thêm actor “Hệ thống” để khởi tạo nó. Trưởng bộ phận và giám đốc là kết quả cấp được chọn trong phạm vi này; chỉ thêm association của họ nếu có tương tác phần mềm cụ thể được đưa vào phạm vi. Không thể suy quyền chỉ từ việc tên cấp xuất hiện trong quy tắc.

### 8.3. Mô tả ngắn UC-03

| Thuộc tính | Nội dung |
|---|---|
| Mục đích | Xử lý đầu vào theo thứ tự và chỉ chọn cấp khi đủ điều kiện. |
| Cách được gọi trong mô hình | Được bao gồm tại bước tiếp nhận của UC-01/UC-02. |
| Đầu vào | Số tiền, đơn vị và tình trạng chứng từ từ nguồn được xác định. |
| Quy tắc | Ba điều kiện ở mục 8.1; tiêu chí/quyền chứng từ còn mở. |
| Kết quả thành công đủ điều kiện | Cấp được chọn đúng; kết quả gắn với phiếu/lượt theo quy tắc định danh cần chốt. |
| Kết quả nhánh không đi tiếp | Tiền không hợp lệ hoặc trả lại bổ sung; chưa chọn cấp, chưa tạo lượt duyệt. |
| Dữ liệu/giới hạn | Chưa có hợp đồng nguồn chứng từ, đầy đủ lịch sử hoặc mọi mốc thời gian. |

Luồng cho nhánh đủ điều kiện:

1. Hệ thống nhận dữ liệu của lần gửi.
2. Kiểm tra số tiền là số nguyên dương.
3. Với tiền hợp lệ, xác định tình trạng chứng từ từ nguồn phù hợp.
4. Với chứng từ đủ, chọn cấp theo dưới/từ 20 triệu.
5. Ghi và phản hồi kết quả trong phạm vi đã xác nhận.

Luồng thay thế:

- Tại bước 2, tiền không hợp lệ: phản hồi không hợp lệ; không thực hiện chọn cấp.
- Tại bước 3, chứng từ thiếu: trả lại bổ sung; chưa chọn cấp hoặc tạo lượt vào hàng chờ duyệt.
- Nếu tình trạng chứng từ chưa xác định hoặc nguồn không cung cấp được, cần quy tắc xử lý được xác nhận; không tự mặc định đủ. Đây là câu hỏi mở, chưa phải một chính sách do bài tự đặt.

Việc mô tả các nhánh làm rõ thứ tự mà sơ đồ include không thể hiện. Không đặt tiền điều kiện “phiếu đã hợp lệ và đủ” cho UC-03 nếu chính ca này phải nhận và xử lý cả đầu vào không hợp lệ/thiếu; làm vậy sẽ loại những nhánh cần đặc tả ra khỏi phạm vi.

## 9. Minh họa ký pháp extend và generalization ở ví dụ bổ sung

Đoạn sau chỉ để đọc hướng quan hệ, chưa bổ sung các chức năng này vào phạm vi bắt buộc của phiếu chi:

```plantuml
@startuml
left to right direction
actor "Người tra cứu theo quyền" as Viewer

rectangle "Phạm vi minh họa bổ sung" {
  usecase "Tra cứu tình trạng phiếu\n--\nextension points\nsau khi hiển thị tình trạng" as Status
  usecase "Xem lịch sử xử lý" as History
  usecase "Xuất báo cáo" as Export
  usecase "Xuất báo cáo CSV" as Csv
  usecase "Xuất báo cáo PDF" as Pdf
}

Viewer -- Status
History ..> Status : <<extend>>
note on link
  tại điểm sau khi hiển thị tình trạng;
  người dùng yêu cầu và đủ quyền
end note
Csv -|> Export
Pdf -|> Export
@enduml
```

Ca tra cứu có thể kết thúc có ý nghĩa sau hiển thị trạng thái; lịch sử là phần bổ sung tại điểm nêu. Hai ca xuất là chuyên biệt của cùng mục tiêu chung trong giả định ví dụ. Không có đường giữa tra cứu và xuất vì chưa nêu quan hệ hành vi cần thiết; không nối mọi oval chỉ để sơ đồ thành một khối.

Nếu một công cụ không hiển thị mã này trực tiếp, dùng bảng mục 7 để kiểm tra hướng và đọc mã như đặc tả sơ đồ. Khi chuyển sang công cụ UML, cần giữ ý nghĩa, điều kiện và phạm vi, không chỉ sao hình mũi tên.

## 10. Bài thực hành: sửa mô hình ca sử dụng thiếu rõ ràng

### 10.1. Đề bài

Dùng phạm vi và quy tắc mục 8. Bản mô hình nháp có các mô tả:

| Mã lỗi | Nội dung đang được đề xuất |
|---|---|
| E1 | Vẽ actor “Hệ thống phiếu chi” ở ngoài rồi nối đến mọi ca nằm trong chính hệ thống đó. |
| E2 | Mỗi thao tác “Nhập tiền”, “Bấm gửi”, “Ghi dữ liệu”, “Hiện thông báo” đều là ca mục tiêu ngang hàng. |
| E3 | “Tiếp nhận phiếu” include “Chọn cấp” cho mọi đầu vào, không mô tả nhánh kết thúc trước đó. |
| E4 | “Kiểm tra chứng từ” extend “Gửi phiếu”, giải thích người dùng có thể bỏ nếu muốn nhanh. |
| E5 | Vẽ mũi tên include từ “Tiếp nhận theo quy tắc” về “Gửi phiếu mới”. |
| E6 | Vẽ giám đốc là actor con của trưởng bộ phận chỉ vì cấp quản lý cao hơn. |
| E7 | Xếp oval kiểm tra tiền bên trái và chứng từ bên phải, coi như đã chứng minh thứ tự. |
| E8 | Đặt tiền điều kiện của ca tiếp nhận là “mọi phiếu đã hợp lệ và đủ chứng từ”, rồi nói ca đó xử lý cả tiền sai/hồ sơ thiếu. |

Các ca đầu vào:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| U01 | 0 | Đủ |
| U02 | 1.000.000,5 | Đủ |
| U03 | 25.000.000 | Thiếu |
| U04 | 19.999.999 | Đủ |
| U05 | 20.000.000 | Đủ |

Dấu chấm phân tách hàng nghìn, dấu phẩy biểu thị thập phân; U02 không nguyên. Chưa có kết quả thực tế hoặc thời điểm, chỉ là dữ liệu dùng kiểm tra mô hình.

Yêu cầu:

1. Sửa E1–E8, giải thích lỗi về phạm vi, mức mục tiêu, quan hệ hoặc luồng.
2. Đề xuất danh sách actor/use case tối thiểu và những giả định cần xác nhận.
3. Viết đúng hướng include của mô hình chia sẻ hành vi tiếp nhận.
4. Nêu khi nào dùng extend, khi nào giữ một luồng thay thế; không coi mọi lỗi là ca mở rộng.
5. Xác định kết quả U01–U05 và điều chưa được tạo, liên kết với luồng của UC-03.
6. Nếu cần đo chờ và sai cấp, ghi những thông tin bổ sung ngoài sơ đồ use case.

## 11. Tự đối chiếu

### 11.1. Sửa mô hình nháp

| Mục | Hướng sửa |
|---|---|
| E1 | Chủ thể là hệ thống trong ranh giới; tìm vai trò ngoài thật sự tương tác. Không dùng chính hệ thống như actor của nó. |
| E2 | Nhóm thao tác vào mục tiêu như gửi/tra cứu; chỉ tách hành vi nội bộ dùng chung khi có lý do rõ. |
| E3 | Giữ các nhánh tiền sai/thiếu trong hành vi tiếp nhận; chọn cấp chỉ sau đủ điều kiện. Có thể mô tả bước thay vì include vô điều kiện mọi đầu vào đến chọn cấp. |
| E4 | Kiểm tra chứng từ và trả lại là điều kiện bắt buộc theo quy tắc khi tiền hợp lệ. Không được giải thích extend như quyền bỏ bước. |
| E5 | “Gửi phiếu mới” → “Tiếp nhận theo quy tắc”, nhãn `«include»`. |
| E6 | Generalization phải là quan hệ vai trò chuyên biệt có nghĩa, không phải sơ đồ chức danh. Giữ phạm vi dưới/từ ngưỡng và xác minh quyền riêng. |
| E7 | Sơ đồ vị trí không thể hiện trình tự. Ghi luồng, dùng BPMN/activity và bảng quyết định khi cần. |
| E8 | Chọn tiền điều kiện phù hợp điểm bắt đầu; không loại chính các đầu vào ca cần xử lý. Tách điều kiện của nhánh thành công với tiền điều kiện chung. |

Danh sách tối thiểu có thể là người gửi với ca gửi, cùng hành vi tiếp nhận trong mô tả, chưa cần tách include nếu chỉ có một ca dùng nó. Nếu dùng mô hình UC-01/UC-02 và include UC-03, phải nêu giả định gửi lại và xác nhận chính sách liên quan như bài đã làm.

Nếu người kiểm tra nhập kết quả, cần khảo sát quyền, tương tác và bổ sung ca tương ứng. Nếu kết quả đến từ một hệ thống ngoài, có thể cần actor hệ thống đó. Dữ kiện chưa xác định cách cung cấp nên không tự vẽ cả hai như hành vi đã được chấp thuận.

### 11.2. Kết quả các phiếu

| Phiếu | Kết quả theo quy tắc | Phần hành vi/giới hạn |
|---|---|---|
| U01 | Tiền không hợp lệ; chưa chọn cấp. | Kết thúc nhánh tại kiểm tra tiền. |
| U02 | Tiền không nguyên; chưa chọn cấp. | Không tự làm tròn để đi tiếp. |
| U03 | Trả lại bổ sung; chưa chọn cấp. | Sau tiền hợp lệ, xử lý thiếu chứng từ trước chọn cấp; chưa có lượt duyệt. |
| U04 | Chuyển trưởng bộ phận. | Đủ điều kiện, sát dưới ngưỡng. |
| U05 | Chuyển giám đốc. | Đủ điều kiện, đúng mốc từ 20 triệu. |

Sơ đồ use case giống nhau có thể được mô tả bằng hai luồng khác nhau, trong đó một luồng sai. Vì vậy, ca kiểm chứng phải dựa cả mô tả và nguồn quy tắc. Thông báo trả lại đúng trên giao diện chưa đủ nếu dữ liệu vẫn ghi cấp giám đốc cho U03.

### 11.3. Dữ liệu và cách đo ngoài sơ đồ

Có thể đề xuất để chủ chỉ số xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần mã phiếu/lượt, đầu vào tại thời điểm chọn, cấp thực tế lần đầu, hai sự kiện thời gian và nguồn đủ tin cậy. Cần thống nhất giờ liên tục hay giờ làm việc, gửi lại, dữ liệu thiếu và phiếu còn chờ. Phiếu chưa đủ điều kiện vẫn bị định tuyến là vi phạm tiếp nhận, theo dõi riêng; mẫu số bằng 0 thì không có tập để tính, không mặc định sai cấp 0%.

Bảng U01–U05 không có dữ liệu thực tế nên chưa tính được hai chỉ số. Thời điểm quyết định cuối chưa thay được bắt đầu xử lý; cấp hiện tại chưa thay được lịch sử cấp đầu. Nếu điểm kết thúc của ca tiếp nhận là định tuyến, sự kiện bắt đầu xử lý duyệt có thể do phần khác cung cấp; cần làm rõ giao diện và trách nhiệm thay vì tự mở rộng toàn bộ ca.

## 12. Liên hệ các tình huống độc lập khác

**Hoàn tiền:** đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Use case cần mục tiêu xử lý yêu cầu, luồng nhận lại và dữ liệu định danh; nhận bản trùng thường là một biến thể cần mô tả, không tự nghĩa phải tạo ca mục tiêu mới “Hoàn lần ba”. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng.

**Fit–Gap:** dùng các mục tiêu và kịch bản để so hai CRM theo công việc và ngoại lệ. Số oval nhiều hơn chưa chứng minh phương án đáp ứng tốt hơn. Cần dữ liệu, quy tắc, giao diện, chất lượng và bằng chứng của từng tình huống.

**Nhà cung cấp:** ba hồ sơ độc lập với Fit–Gap phải loại bên chưa chứng minh đủ điều kiện trước chấm điểm. Có thể mô hình mục tiêu xét điều kiện và chấm nhóm đủ điều kiện, nhưng quan hệ use case không tự thể hiện thứ tự cổng. Cần luồng và quy tắc, không dùng include/extend để ngụ ý bỏ cổng khi muốn.

**API giao hàng:** actor hệ thống đối tác tùy ranh giới được chọn; ca xử lý sự kiện cần luồng cho sai thứ tự, gửi trùng hoặc thất lạc và đối soát theo mã vận đơn, mã sự kiện. Sơ đồ không thay hợp đồng thông tin, nguồn kỳ vọng, điều kiện chờ và trách nhiệm khôi phục. “Đã nhận” khác “đã cập nhật đúng”; chưa thấy sự kiện chưa đủ kết luận mất.

## 13. Bàn giao mô hình đủ để hiểu và kiểm chứng

Bộ mô hình nên có phạm vi, actor, mục tiêu, sơ đồ quan hệ, mô tả luồng, quy tắc, nguồn dữ liệu, giả định/câu hỏi và các ca ranh giới. Chỉ dùng include, extend hoặc generalization khi chúng làm rõ hành vi hoặc quan hệ; không cần cố đưa đủ mọi loại vào sơ đồ thật.

Trong hồ sơ năng lực BA, có thể lưu sơ đồ gọn cùng một ca có nhánh thất bại và giải thích lựa chọn quan hệ bằng dữ liệu giả lập. Sản phẩm cần cho thấy người đọc có thể lần từ mục tiêu đến điều kiện và bằng chứng, thay vì chỉ nhận ra hình người, oval và mũi tên UML.