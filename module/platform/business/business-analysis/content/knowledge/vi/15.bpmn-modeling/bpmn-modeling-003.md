# Phân biệt sequence flow, message flow và association

Trong BPMN, đổi một đường liền thành đường đứt không chỉ là thay cách trình bày. Người đọc có thể hiểu từ “công việc tiếp tục trong cùng quy trình” thành “một bên gửi thông điệp cho bên khác”, hoặc từ “bước cần làm” thành “thông tin chú thích”. Chọn sai loại đường khiến mô hình khác nghĩa dù tên công việc vẫn giữ nguyên.

Bài học thuộc chương **Mô hình BPMN** của module Business Analysis. Bạn sẽ phân biệt ba loại đường nối, kiểm tra ranh giới pool/lane và áp dụng vào tình huống phiếu đề nghị. Phần minh họa tập trung vào mô hình phân tích, chưa khẳng định một sơ đồ đã đủ cấu hình để chạy trên một engine cụ thể.

## 1. Ba câu hỏi trước khi vẽ đường nối

1. Tôi muốn nói công việc nào được đi tiếp trong cùng quy trình?
2. Tôi muốn nói participant nào gửi thông điệp gì cho participant nào khác?
3. Tôi chỉ muốn gắn một ghi chú hoặc thông tin bổ sung với phần tử liên quan?

Ba câu hỏi tương ứng với sequence flow, message flow và association. Cách phân biệt chức năng của chúng cũng được nêu trong [Camunda: các nhóm phần tử BPMN](https://camunda.com/bpmn/#the-basic-elements-of-bpmn).

| Loại đường | Ý nghĩa cần đọc | Hình thức cơ bản | Ví dụ trong bài |
|---|---|---|---|
| **Sequence flow** | Đường đi/thứ tự giữa các phần tử luồng của một process | Nét liền, đầu mũi tên đặc | Sau kiểm tra tiền hợp lệ, đi đến kiểm tra chứng từ |
| **Message flow** | Thông điệp từ một participant tới participant khác | Nét đứt, vòng tròn rỗng ở nguồn và đầu mũi tên rỗng ở đích | Bên đề nghị gửi phiếu cho bên xử lý ở pool khác |
| **Association** | Liên hệ thông tin bổ sung với phần tử cần giải thích | Nét chấm; có thể không hướng hoặc có hướng tùy quan hệ | Chú thích ngưỡng 20 triệu gắn với bước chọn cấp |

Đặc tả [OMG BPMN 2.0.2](https://www.omg.org/spec/BPMN/2.0.2/PDF) quy định các nét và đầu đường nối này ở các phần Sequence Flow, Message Flow và Association. Khi đọc mô hình, kiểm tra cả kiểu phần tử ở hai đầu và ranh giới, không chỉ nhìn màu hay nhãn.

Minh họa ký tự dưới đây chỉ giúp nhận dạng nét, không phải một sơ đồ BPMN đầy đủ:

```text
Sequence flow:   Công việc A ───────────▶ Công việc B
Message flow:   Bên gửi     ○ - - - - -▷ Bên nhận
Association:    Chú thích   · · · · · ·  Phần tử được giải thích
```

Không dùng đường nét khác nhau chỉ để tránh trùng đường hoặc làm hình dễ nhìn. Nếu hai loại nét có ý nghĩa khác nhau, đổi nét là đổi nghĩa.

## 2. Pool và lane quyết định cách đọc ranh giới

### 2.1. Pool đại diện participant; lane chia công việc bên trong

Pool biểu diễn participant trong một mô hình hợp tác; lane là cách phân chia bên trong process để tổ chức trách nhiệm hoặc nhóm công việc. Chúng không phải hai tên gọi cho cùng một loại khung. Xem [IBM: Swimlanes trong BPMN](https://www.ibm.com/think/topics/bpmn#swimlanes).

Ví dụ lựa chọn mô hình của bài:

- Pool **Bên đề nghị**: participant gửi nội dung phiếu và nhận kết quả trả lại. Có thể thu gọn pool nếu không mô tả công việc bên trong.
- Pool **Bên xử lý phiếu**: participant thực hiện quy trình tiếp nhận và định tuyến.
- Trong pool xử lý có lane **Tiếp nhận/định tuyến**, **Trưởng bộ phận**, **Giám đốc** để phân chia các hoạt động trong phạm vi.

Đây là một lựa chọn ranh giới để thực hành, không bắt buộc mọi tổ chức phải mô hình hóa người gửi thành pool riêng. Một participant có thể là bên nội bộ được chọn như một bên phối hợp độc lập; pool không chỉ dành cho công ty bên ngoài.

### 2.2. Đổi người làm chưa có nghĩa đổi participant

Nếu kiểm tra hồ sơ và trưởng bộ phận tiếp nhận xử lý là hai hoạt động thuộc cùng process trong cùng pool, có thể nối bằng sequence flow dù chúng nằm ở hai lane khác nhau. Khác phòng ban hoặc khác người không tự yêu cầu message flow.

Nếu hai bên được mô hình hóa bằng hai pool, không nối thẳng chúng bằng sequence flow. Phải xem lại việc trao đổi thông điệp và đường đi riêng trong mỗi pool. Cách nhìn orchestration trong một pool và collaboration giữa các pool được giải thích bằng ví dụ ở [Camunda BPMN Reference: Participants](https://camunda.com/bpmn/reference/#participants).

Không tách mỗi ứng dụng hoặc nhân viên thành pool chỉ vì họ có tên riêng. Cũng không gộp hai participant độc lập vào một pool chỉ để vẽ được một đường liền xuyên suốt. Chốt ranh giới dựa trên ý nghĩa cần mô tả rồi chọn đường nối phù hợp.

## 3. Sequence flow: đường đi bên trong process

### 3.1. Đọc như một phần của tiến trình công việc

Ví dụ:

```text
Kiểm tra số tiền → Rẽ nhánh theo kết quả → Kiểm tra chứng từ
```

Mũi tên này diễn tả đường đi trong cùng process. Nó không khẳng định có một gói dữ liệu được truyền qua mạng và không phải đường “gửi email”. Nếu cần thể hiện dữ liệu được dùng, bổ sung phần dữ liệu thích hợp bên cạnh.

Với một process thông thường, sequence flow nối các phần tử luồng phù hợp như activity, event hoặc gateway; không nối vào data object, text annotation, pool hay lane như một bước công việc. Sequence flow không vượt ranh giới pool hoặc nối xuyên vào bên trong subprocess từ bên ngoài. Xem [OMG: Sequence Flow Rules](https://www.omg.org/bpmn/Samples/Elements/SequenceFlowRules.htm).

### 3.2. Qua lane được, qua pool thì không

| Kết nối đang xét | Cách xử lý trong lựa chọn ranh giới của bài |
|---|---|
| Kiểm tra tiền → kiểm tra chứng từ, cùng lane xử lý | Sequence flow khi đúng đường đi |
| Tạo hàng chờ TBP → hoạt động nhận xử lý ở lane TBP, cùng pool | Sequence flow qua ranh giới lane |
| Công việc gửi của pool đề nghị → công việc nhận của pool xử lý | Không dùng sequence flow xuyên pool; xem message flow |
| Công việc bên ngoài → một task nằm sâu trong subprocess mở rộng | Không xuyên ranh giới subprocess; nối tới phần tử subprocess ở mức ngoài, mô tả bên trong riêng |

Một lane là vùng phân chia, không phải điểm nhận việc có thể nối sequence flow vào viền. Nối vào hoạt động cụ thể của lane để người đọc biết phần công việc nào được đi tiếp.

### 3.3. Nhánh điều kiện vẫn là sequence flow

Trong ví dụ phiếu, gateway dựa dữ liệu tách các đường “tiền không hợp lệ”, “hợp lệ”, “thiếu chứng từ”, “đủ chứng từ” và hai miền số tiền. Các đường ra dùng sequence flow với điều kiện rõ theo loại gateway được chọn.

Điều kiện không biến đường thành message flow. Một đường mặc định cũng không có nghĩa “coi mọi giá trị chưa biết là hợp lệ”. Trong miền bài tập đã có đủ/thiếu chứng từ được xác định; nếu xuất hiện “chưa xác minh”, cần khai thác đường xử lý trước khi hoàn thiện mô hình.

Vẽ đường đúng loại chưa bảo đảm điều kiện đúng. Nếu đi từ tiền nhỏ hơn 20 triệu sang trưởng bộ phận trước khi xét tính nguyên dương và chứng từ, mô hình vẫn sai quy tắc nghiệp vụ.

### 3.4. Sequence flow không phải một cột trạng thái hay số đo thời gian

Đường nối từ tạo hàng tới tiếp nhận xử lý không có nghĩa người duyệt bắt đầu ngay hoặc phiếu đã được duyệt. Cần làm rõ hoạt động, mốc tạo lượt, mốc bắt đầu và kết quả quan sát.

Tương tự, một đường liền không tự đo độ trễ, ghi nhật ký hoặc giữ nhận diện lần gửi. Khi muốn triển khai hoặc đối soát, bổ sung dữ liệu và tiêu chí kiểm tra tương ứng.

## 4. Message flow: giao tiếp giữa hai participant

### 4.1. Có bên gửi, bên nhận và thông điệp cụ thể

Message flow đi giữa hai pool khác nhau. Điểm nối có thể là biên participant/pool hoặc activity/event phù hợp; gateway, data object và text annotation không phải nơi nhận message flow. Không phải mọi loại event đều nhận/gửi thông điệp, nên khi dựng sơ đồ cần chọn đúng loại phần tử. Xem phần Message Flow và Interaction Node trong [OMG BPMN 2.0.2, mục 9.4](https://www.omg.org/spec/BPMN/2.0.2/PDF#page=149).

Ví dụ theo lựa chọn ranh giới của bài:

| Trao đổi | Nguồn | Đích | Tên message flow |
|---|---|---|---|
| Gửi phiếu | Pool Bên đề nghị | Message start event của pool xử lý | Yêu cầu xử lý phiếu |
| Trả sai số tiền | Send task của pool xử lý | Pool Bên đề nghị | Kết quả cần sửa số tiền |
| Trả thiếu chứng từ | Send task của pool xử lý | Pool Bên đề nghị | Yêu cầu bổ sung chứng từ |

Nếu chỉ biết bên đề nghị gửi/nhận gì, có thể nối vào biên pool thu gọn, không cần bịa quy trình bên trong của họ. Nếu mở pool và muốn thể hiện chỗ chờ nhận, nối vào phần tử nhận thích hợp ở bên đó.

### 4.2. Không chuyển một token từ pool này sang pool kia

Mỗi participant có đường đi nội bộ riêng. Message flow mô tả tương tác, không phải một sequence flow kéo dài xuyên hai quy trình. Ví dụ bên A gửi yêu cầu rồi có thể tiếp tục việc khác hoặc chờ trả lời, tùy mô hình nội bộ của A.

Vì vậy:

- Một đường message flow đi không tự vẽ ra bước chờ phản hồi của bên gửi.
- Muốn thể hiện phản hồi, dùng một trao đổi có hướng từ bên phản hồi về bên nhận, với nội dung rõ.
- Hoàn tất công việc gửi không tự chứng minh bên nhận đã xử lý xong nghiệp vụ.

Cách đọc các quy trình độc lập phối hợp bằng thông điệp có thể đối chiếu với [Camunda BPMN Reference: Pools và collaboration](https://camunda.com/bpmn/reference/#participants).

Trong ví dụ phiếu, “đã gửi kết quả cần bổ sung” khác “người gửi đã bổ sung đủ” và khác “phiếu đã vào hàng duyệt”. Không gộp ba kết quả đó thành một mũi tên tên “xong”.

### 4.3. Email, API hay đổi người không tự quyết định loại đường

| Tình huống | Cần xác định trước khi chọn đường |
|---|---|
| Một lane gửi email cho lane khác trong cùng process | Có hoạt động gửi/thông báo trong quy trình, nhưng không vì có email mà nối message flow nội bộ cùng pool |
| Một hệ thống gọi API của participant khác đã được tách pool | Có thể mô tả request/response bằng message flow; vẫn cần hoạt động/điểm nhận và đường đi nội bộ |
| Hai ứng dụng hỗ trợ hai bước trong cùng pool | Có thể vẫn là sequence flow giữa hoạt động; dữ liệu và chi tiết tích hợp mô tả bổ sung |
| Người gửi là nhân viên cùng công ty nhưng được chọn như participant riêng | Dùng message flow qua pool theo ranh giới đó; không căn cứ riêng chuyện có cùng công ty |

Nhãn đường nên nêu nội dung như “Phiếu đề nghị”, “Kết quả tiếp nhận” hoặc “Yêu cầu bổ sung”. Tên thao tác như “gửi”, “gọi API” có thể đặt cho activity; bản thân thông điệp cần biết mang kết quả hay yêu cầu gì.

### 4.4. Message flow không tự giải quyết gửi trùng hoặc sai thứ tự

Nếu thiết bị gửi lại một yêu cầu, sơ đồ có message flow chưa chứng minh bên nhận nhận diện được bản trùng. Cần đặc tả mã tương quan, nội dung, lần gửi và quy tắc tiếp nhận lại. Không tự coi mỗi lần truyền qua mạng là một yêu cầu nghiệp vụ mới.

Với sự kiện API giao hàng trong tình huống được cung cấp, cần đối soát theo mã vận đơn và mã sự kiện. Bản trùng cùng nội dung không được tự tạo tác động mới; sự kiện đến sau về mặt tiếp nhận không nhất thiết xảy ra sau về mặt nghiệp vụ. Việc kết luận thất lạc còn cần nguồn kỳ vọng và điều kiện chờ/đối soát đã thống nhất.

Những quy tắc này nằm trong đặc tả tiếp nhận/xử lý dữ liệu và vòng đời, không được bảo đảm chỉ bằng cách vẽ đúng nét đứt giữa hai pool.

## 5. Association: liên hệ thông tin, không thay đường đi công việc

### 5.1. Dùng cho chú thích và thông tin bổ sung

Association có thể nối một text annotation với activity, gateway hoặc phần tử/đường cần giải thích. Nó giúp người đọc biết ghi chú thuộc đâu. Bảng phần tử của [Bizagi Modeler: Connectors](https://help.bizagi.com/docs/en/connectors.htm) phân biệt association dùng liên kết thông tin/artifact với sequence flow dùng cho thứ tự.

Ví dụ ghi chú **“Đúng 20 triệu đồng thuộc giám đốc”** gắn với bước chọn cấp hoặc gateway tương ứng. Ghi chú giúp người đọc hiểu; nó không tự tạo nhánh xử lý, điều kiện thực thi hoặc kết quả chọn cấp.

Nếu chỉ nối “Kiểm tra tiền” với “Kiểm tra chứng từ” bằng association, người đọc chưa có đường đi công việc giữa hai activity. Nếu chỉ gắn chữ “không hoàn trùng” vào một task, chưa có bằng chứng task thực hiện nhận diện trùng.

### 5.2. Hướng của association không biến nó thành sequence flow

Một association có mũi tên vẫn mang nghĩa liên hệ thông tin theo phần tử đang mô tả. Không đọc mọi đầu mũi tên là “bước tiếp theo”. Với chú thích chỉ cần biết đối tượng được giải thích, có thể dùng association không hướng.

Bài tập này dùng association thông thường cho text annotation. BPMN còn có cách dùng đặc thù liên quan compensation; cần học ngữ nghĩa riêng khi mô hình hóa trường hợp đó, không lấy nó làm lý do dùng nét chấm tùy ý giữa mọi công việc.

### 5.3. Data association cần được phân biệt riêng

BPMN 2.0.2 có data input/output association để diễn tả dữ liệu vào/ra. Dữ liệu có thể đi giữa data object và đầu vào/đầu ra của activity; token điều khiển không đi theo data association. Xem [OMG BPMN 2.0.2, mục 10.4.1: Data Associations](https://www.omg.org/spec/BPMN/2.0.2/PDF#page=250).

Ví dụ minh họa bằng lời:

```text
Data object “Nội dung phiếu” → đầu vào của activity “Kiểm tra số tiền”
Đầu ra activity “Kiểm tra chứng từ” → data object “Kết quả chứng từ”
```

Dùng data association đúng loại trong công cụ BPMN, không dùng sequence flow đi qua một tệp như qua một task. Data association có thể được thể hiện bằng kiểu nét association; vì vậy cần kiểm tra **loại phần tử mô hình**, không chỉ kiểu nét nhìn thấy.

Ba nghĩa khác nhau có thể cùng xuất hiện quanh một activity:

| Mối nối | Câu hỏi nó trả lời |
|---|---|
| Sequence flow vào activity | Khi nào đường đi của process tới công việc này? |
| Data input association vào activity | Công việc nhận dữ liệu gì từ phạm vi được mô tả? |
| Association từ text annotation | Người đọc cần biết thêm điều gì về công việc? |

Có dữ liệu đầu vào chưa chứng minh dữ liệu đã hợp lệ. Việc kiểm tra số nguyên dương, đủ chứng từ và chọn cấp vẫn phải được thể hiện trong hoạt động/điều kiện nghiệp vụ. Trong triển khai cụ thể, cần đặc tả dữ liệu và cấu hình phù hợp; vẽ một data object không tự thiết lập mọi biến hay phép ánh xạ của engine.

## 6. Ví dụ tự chứa: phiếu đề nghị qua ba lớp đường nối

### 6.1. Dữ kiện bắt buộc và lựa chọn mô hình

Quy tắc nghiệp vụ:

1. Trước tiên, số tiền phải là số nguyên dương.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ, đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Các lựa chọn minh họa cần xác nhận khi áp dụng thật:

- Hai pool là Bên đề nghị và Bên xử lý phiếu, với các lane như mục 2.
- Phạm vi một lần tiếp nhận kết thúc ở kết quả trả lại hoặc lúc ghi nhận người đúng cấp bắt đầu xử lý; chưa mô hình kết quả phê duyệt cuối cùng.
- Lần gửi nghiệp vụ mới có thể khởi tạo một lần xử lý mới; phải làm rõ riêng việc sửa rồi gửi lại và việc truyền lại cùng yêu cầu do mất phản hồi.
- Trong miền ví dụ, tình trạng chứng từ đã có thể xác định đủ/thiếu; cách xác minh thực tế cần khai thác thêm, không suy từ số tệp tải lên.
- Việc ghi mốc tạo lượt và bắt đầu xử lý là phần bổ sung cho phép đo, cần định nghĩa rõ sự kiện quan sát.

### 6.2. Danh mục phần tử để dựng trong công cụ BPMN

| Mã | Phần tử và tên | Vị trí/ý nghĩa trong ví dụ |
|---|---|---|
| A | Pool Bên đề nghị, thu gọn | Gửi yêu cầu và nhận kết quả trả lại; chưa mô tả quy trình bên trong |
| B | Pool Bên xử lý phiếu | Chứa process kiểm tra, định tuyến và ghi nhận bắt đầu |
| B1 | Message start event “Nhận lần gửi phiếu” | Điểm nhận yêu cầu của pool B |
| T1 | Activity “Kiểm tra số tiền” | Lane tiếp nhận/định tuyến |
| G1 | Exclusive gateway “Số tiền hợp lệ?” | Chọn nhánh theo kết quả T1 |
| T2 | Send task “Gửi kết quả cần sửa số tiền” | Trả kết quả sang pool A |
| T3 | Activity “Kiểm tra chứng từ” | Chỉ tới đây khi qua điều kiện tiền |
| G2 | Exclusive gateway “Đủ chứng từ?” | Chọn nhánh theo kết quả T3 trong miền đã xác định |
| T4 | Send task “Gửi yêu cầu bổ sung” | Trả kết quả sang pool A |
| T5 | Activity “Xác định cấp duyệt” | Chỉ tới đây khi đủ điều kiện |
| G3 | Exclusive gateway “Cấp theo số tiền” | Hai nhánh dưới 20 triệu/từ 20 triệu |
| T6 | Activity “Tạo lượt chờ trưởng bộ phận” | Lane tiếp nhận/định tuyến; ghi mốc vào hàng |
| T7 | Activity “Tạo lượt chờ giám đốc” | Lane tiếp nhận/định tuyến; ghi mốc vào hàng |
| T8 | User task “Ghi nhận bắt đầu xử lý ở TBP” | Lane trưởng bộ phận; hành động xác nhận bắt đầu, chưa là quyết định duyệt |
| T9 | User task “Ghi nhận bắt đầu xử lý ở GD” | Lane giám đốc; cùng giới hạn phạm vi |
| E1–E4 | Các none end event tương ứng | Kết thúc phạm vi ở nhánh trả lại hoặc sau ghi nhận bắt đầu |

Tên và việc chia activity là phương án học tập, không bắt buộc một engine phải có đúng số task này. Loại task chi tiết cho T1/T3/T5 còn tùy ai/hệ thống nào thực hiện sau khi khảo sát; không tự khẳng định mọi bước đã được tự động hóa.

### 6.3. Các sequence flow bên trong pool B

Danh sách kề dưới đây là **đặc tả cấu trúc bằng chữ để dựng sơ đồ**, không thay ký pháp hình BPMN:

```text
B1 → T1 → G1
G1 [số tiền không là số nguyên dương] → T2 → E1
G1 [số tiền là số nguyên dương] → T3 → G2
G2 [thiếu chứng từ] → T4 → E2
G2 [đủ chứng từ] → T5 → G3
G3 [số tiền < 20.000.000] → T6 → T8 → E3
G3 [số tiền >= 20.000.000] → T7 → T9 → E4
```

Tất cả các mũi tên trong danh sách là sequence flow. T6 → T8 và T7 → T9 đi qua ranh giới lane nhưng vẫn trong pool B. Chúng không biến thành message flow chỉ vì người tiếp nhận và người duyệt khác nhau.

Hai nhánh của G3 chỉ được xét sau khi qua G1 và G2. Vì vậy số tiền 0 không lọt vào trưởng bộ phận, còn phiếu 30 triệu thiếu chứng từ không đi tới giám đốc.

E3/E4 chỉ kết thúc phạm vi minh họa sau hành động ghi nhận bắt đầu. Chúng không có nghĩa phiếu đã được duyệt hoặc vòng đời đối tượng phiếu không còn tiếp diễn. Tương tự, E1/E2 kết thúc lần xử lý trong phạm vi đang chọn; mô hình sửa/gửi lại cần được xác nhận nếu mở rộng.

### 6.4. Các message flow qua ranh giới pool

| Mã | Nguồn → đích | Nội dung |
|---|---|---|
| M1 | Pool A → B1 | Yêu cầu xử lý phiếu, có nhận diện lần gửi và nội dung liên quan |
| M2 | T2 → Pool A | Kết quả cần sửa số tiền, có mã phiếu/lần gửi và lý do |
| M3 | T4 → Pool A | Yêu cầu bổ sung chứng từ, có nhận diện và nội dung cần biết |

B1 đã là điểm nhận thông điệp; sau B1, sequence flow tiếp tục tới T1 trong pool B. Không kéo message flow từ pool A tới G1 để “gateway nhận phiếu”. Không kéo sequence flow từ T2/T4 xuyên sang pool A.

Nếu mở rộng thông báo vào hàng, thêm activity/điểm gửi và message flow tương ứng, với nội dung khớp kết quả đã ghi. Đó là mở rộng mô hình cần xác nhận, chưa phải kết quả phê duyệt cuối cùng.

### 6.5. Các association và data association bên cạnh

| Mối nối đề xuất | Loại | Ý nghĩa |
|---|---|---|
| Text annotation “Kiểm tra tiền trước chứng từ” với T1/T3 hoặc vùng liên quan | Association chú thích | Giải thích; thứ tự thật vẫn do sequence flow đã dựng |
| Text annotation “Đúng 20 triệu thuộc giám đốc” với G3/T5 | Association chú thích | Nêu quy tắc đọc mô hình; không thay hai điều kiện của G3 |
| Data object “Nội dung lần gửi” với đầu vào T1 | Data input association | T1 nhận đúng dữ liệu cần kiểm tra |
| Data object “Bộ chứng từ của lần gửi” với đầu vào T3 | Data input association | Liên hệ bộ chứng từ đúng ca, không suy rằng chỉ có tệp là đủ |
| Đầu ra T3 với data object “Kết quả chứng từ” | Data output association | Giữ kết quả được dùng ở bước sau theo đặc tả dữ liệu |

Một ghi chú rất đúng vẫn không sửa được sequence flow sai. Nếu vẽ G3 trước G2 nhưng gắn chú thích “chứng từ trước cấp”, mô hình đang tự mâu thuẫn; cần sửa đường đi và điều kiện, không chỉ sửa lời giải thích.

## 7. Lỗi thường gặp và cách đọc lại mô hình

| Cách vẽ/hiểu | Vấn đề | Cách sửa hoặc làm rõ |
|---|---|---|
| Sequence flow xuyên từ pool đề nghị sang pool xử lý | Trộn đường đi của hai participant | Xác nhận ranh giới; mô tả thông điệp qua pool và đường đi nội bộ riêng |
| Message flow từ lane tiếp nhận sang lane giám đốc cùng pool | Dùng giao tiếp giữa participant cho phần việc nội bộ | Dùng sequence flow nếu đó là đường đi của process; mô tả activity thông báo nếu cần |
| Association giữa hai task nhưng đọc như “làm xong A thì làm B” | Chưa có sequence flow thể hiện thứ tự | Dựng đường đi điều khiển; giữ association cho thông tin liên quan đúng nghĩa |
| Sequence flow đi vào data object “Chứng từ” rồi tới task | Biến dữ liệu thành một bước công việc | Dùng data association cho dữ liệu; sequence flow đi tới activity phù hợp |
| Message flow đi vào gateway G1 | Gateway không phải điểm nhận thông điệp | Nhận ở phần tử phù hợp, sau đó dùng sequence flow tới xử lý/rẽ nhánh |
| Một mũi tên hai chiều tên “Phiếu/Kết quả” | Không rõ bên nào gửi nội dung nào, lúc nào | Tách các trao đổi có hướng, đặt tên nội dung tương ứng |
| Vẽ một message flow đi rồi cho rằng bên gửi đã chờ và nhận kết quả | Thiếu hành vi của process bên gửi | Mô tả điểm chờ/nhận nếu phạm vi yêu cầu; không suy từ riêng đường gửi |
| Gắn ghi chú “kiểm tra đủ chứng từ” nhưng luồng vẫn bỏ qua | Lời chú thích không thay hoạt động hoặc điều kiện | Sửa đường đi, điều kiện và căn cứ dữ liệu |
| Đổi một nét liền thành nét chấm chỉ để giảm rối hình | Thay đổi nghĩa để giải quyết bố cục | Sắp xếp lại hoặc phân rã mô hình, giữ đúng loại phần tử |
| Thấy phần mềm cho nối thì kết luận mô hình đã đúng | Công cụ chưa kiểm chứng đủ nghĩa nghiệp vụ | Đọc từng ca với ranh giới, điều kiện và dữ liệu thực hành |

### Một phép đọc ba lượt

**Lượt đường đi:** tạm bỏ chú thích và dữ liệu bên cạnh, đọc các sequence flow trong từng pool. Có còn giải thích được thứ tự và nhánh bắt buộc không?

**Lượt trao đổi:** đọc riêng message flow. Biết ai gửi gì cho ai, đích nhận có phù hợp và nội dung có nhận diện ca không? Có giả định chờ hoặc phản hồi nào chưa được vẽ không?

**Lượt thông tin:** đọc association và data association. Ghi chú có đúng phần tử, dữ liệu có đúng đầu vào/đầu ra, có nét chấm nào đang bị dùng thay một bước công việc không?

Đây là cách đọc để kiểm chứng mô hình cùng các bên liên quan. Mỗi lượt tập trung một loại nghĩa, sau đó đối chiếu chúng với nhau.

## 8. Gắn phép đo với sự kiện và dữ liệu, không chỉ chú thích

R4 yêu cầu đo thời gian chờ và tỷ lệ sai cấp. Hai công thức sau là **đề xuất cần nghiệp vụ xác nhận**, không phải ngữ nghĩa có sẵn của đường nối BPMN.

### 8.1. Thời gian chờ của một lượt

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Trong ví dụ, mốc vào hàng gắn với kết quả T6/T7, mốc bắt đầu gắn với hành động được xác nhận ở T8/T9. Cần định nghĩa rõ hai mốc có nghĩa gì và ghi thế nào. Không mặc nhiên lấy lúc task sẵn sàng làm lúc người đã bắt đầu, hoặc lấy thời điểm duyệt cuối cùng thay mốc bắt đầu.

Ví dụ bổ sung: lượt vào hàng lúc 09:15, người đúng cấp bắt đầu lúc 09:45 cùng ngày thì chờ 30 phút theo thời gian liên tục. Cần chốt lịch làm việc hay thời gian liên tục, múi giờ, từng lượt vào hàng và cách báo lượt còn mở/thiếu dữ liệu. Lượt chưa bắt đầu không được tự gán thời gian chờ hoàn tất bằng 0.

Association từ ghi chú “đo thời gian chờ” tới task không tự tạo các mốc này. Cần đặc tả dữ liệu, sự kiện và bằng chứng cần thu.

### 8.2. Tỷ lệ sai cấp lần định tuyến đầu

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần giữ mã phiếu/lần gửi, căn cứ đủ điều kiện, cấp thực tế chọn lần đầu và quy tắc áp dụng. Cấp hiện tại sau sửa không thay lịch sử lần đầu. Phiếu không đủ điều kiện nhưng vẫn vào hàng được báo riêng là vi phạm điều kiện tiếp nhận theo định nghĩa này.

Một tập báo cáo giả lập có 4 phiếu đủ điều kiện được định tuyến lần đầu, 1 sai cấp thì tỷ lệ là 25%. Mẫu số bằng 0 nghĩa là chưa có tập phiếu để đánh giá, không tự ghi 0%.

Vẽ hai nhánh đúng từ G3 giúp mô tả quy tắc, nhưng muốn chứng minh thực tế chọn đúng cần kết quả ghi nhận của từng ca. Không chỉ so hình với hình hoặc dùng cấp tính lại đúng thay cấp thực tế.

## 9. Bài tập thực hành

Dùng ranh giới và mã phần tử của mục 6. Làm phần này trước khi đọc tự đối chiếu. Chưa cần chạy engine hoặc tạo tệp BPMN.

### Bài 1. Chọn loại đường và sửa điểm nối

Với từng đề xuất, ghi sequence flow, message flow, association, data association hoặc “không nối như vậy”. Nếu sai, mô tả cách sửa:

| Mã | Đề xuất |
|---|---|
| C01 | T1 “Kiểm tra số tiền” tới G1 “Số tiền hợp lệ?” trong pool B |
| C02 | T6 “Tạo lượt chờ TBP” tới T8 ở lane trưởng bộ phận trong cùng pool B |
| C03 | Pool A tới B1, mang yêu cầu xử lý phiếu |
| C04 | T4 gửi yêu cầu bổ sung về pool A |
| C05 | Text annotation ngưỡng 20 triệu với G3 |
| C06 | Data object bộ chứng từ vào dữ liệu đầu vào của T3 |
| C07 | Gateway G1 của pool B nhận message flow trực tiếp từ pool A |
| C08 | Sequence flow từ T2 trong pool B đi xuyên sang một activity trong pool A |
| C09 | Association từ T1 tới T3, được dùng như đường duy nhất cho thứ tự kiểm tra |
| C10 | Sequence flow từ T3 tới data object kết quả chứng từ |

### Bài 2. Phân biệt pool/lane với kênh truyền

Một đồng nghiệp nói: “Trưởng bộ phận thuộc phòng khác nên phải dùng message flow; người gửi cùng công ty thì phải dùng sequence flow.” Hãy giải thích thông tin còn thiếu và áp dụng vào lựa chọn mô hình mục 6.

Nếu thực tế hai bên được mô hình hóa như hai participant độc lập, việc sửa một nét đường có đủ hay phải xem lại các process bên trong? Vì sao?

### Bài 3. Đọc đường đi theo dữ kiện phiếu

Các lần gửi độc lập có tình trạng chứng từ đã xác định:

| Ca | Số tiền, đồng | Chứng từ |
|---|---:|---|
| P1 | 0 | Thiếu |
| P2 | 19.999.999 | Thiếu |
| P3 | 19.999.999 | Đủ |
| P4 | 20.000.000 | Đủ |
| P5 | 20.000.000,5 | Đủ |

P5 là số có phần thập phân, không phải lỗi trình bày dấu phân cách. Với từng ca, viết đường đi bằng các mã T/G và nêu có đi tới T6/T7 hay không. Nêu message flow trả lại nếu có; không tự làm tròn hoặc thêm quy tắc mới.

### Bài 4. Sửa mô hình chỉ có chú thích

Một bản nháp nối B1 → T5 → G3, bỏ T1/G1/T3/G2. Người vẽ gắn association tới ghi chú: “Chỉ chọn cấp khi số tiền nguyên dương và đủ chứng từ.” Họ cho rằng ghi chú đã đủ bảo đảm thứ tự kiểm tra.

Chỉ ra phần cần sửa để mô hình thể hiện đầy đủ các nhánh bắt buộc. Vì sao association đúng loại vẫn không cứu được đường đi thiếu điều kiện?

### Bài 5. Gửi lại yêu cầu giữa hai pool

Một sơ đồ có message flow “Sự kiện giao hàng” từ đối tác tới bên nhận. Đối tác gửi cùng mã vận đơn và mã sự kiện hai lần do mất phản hồi. Người vẽ nói: “Đã có message flow nên hệ thống sẽ tự biết là trùng và chỉ thông báo giao hàng một lần.”

Đánh giá kết luận. Nêu dữ liệu và quy tắc còn cần làm rõ. Nếu một sự kiện phát sinh trước nhưng nhận sau, hoặc nghi thiếu một sự kiện, riêng đường message flow có đủ giải quyết không?

### Bài 6. Phân biệt đường nối và bằng chứng đo

Với ví dụ lượt vào hàng 09:15, bắt đầu 09:45, tính thời gian chờ liên tục và nêu hai mốc phải gắn với đúng đối tượng nào. Trong một tập báo cáo độc lập có 4 phiếu đủ điều kiện định tuyến lần đầu, 1 phiếu sai cấp rồi đã sửa; có thêm 1 phiếu thiếu chứng từ vẫn vào hàng.

Tính tỷ lệ theo mục 8, nêu cách báo phiếu thiếu chứng từ và giải thích vì sao không chỉ nhìn cấp hiện tại. Một text annotation “đo chờ và sai cấp” có đủ làm bằng chứng không?

## 10. Tự đối chiếu

### Bài 1

| Mã | Kết luận và cách sửa |
|---|---|
| C01 | Sequence flow: đường đi từ activity tới gateway trong pool B |
| C02 | Sequence flow: qua lane nhưng vẫn trong cùng process/pool |
| C03 | Message flow: yêu cầu qua hai pool, B1 là message start event đã chọn |
| C04 | Message flow: kết quả bổ sung từ send task T4 tới participant A |
| C05 | Association chú thích: giải thích ngưỡng, không thay điều kiện của G3 |
| C06 | Data input association phù hợp: bộ chứng từ là dữ liệu vào T3 |
| C07 | Không nối như vậy: nhận ở phần tử phù hợp như B1, sau đó sequence flow tới xử lý/gateway |
| C08 | Không dùng sequence flow xuyên pool: xác nhận trao đổi và các phần tử gửi/nhận phù hợp, cùng đường đi riêng |
| C09 | Association không thể là đường duy nhất cho thứ tự: cần sequence flow và nhánh kiểm tra đúng; giữ ghi chú nếu cần |
| C10 | Dùng data output association cho kết quả dữ liệu, không sequence flow tới data object |

Không đổi C02 thành message flow chỉ vì có hai người làm. Không dùng nhãn “gửi” trên C08 để làm một sequence flow xuyên pool trở nên hợp lệ.

### Bài 2

Thông tin quyết định là ranh giới process/participant đã chọn, không chỉ cơ cấu công ty hoặc kênh liên lạc. Trong mô hình mục 6, trưởng bộ phận là lane trong pool B nên T6 → T8 là sequence flow; bên đề nghị là pool A nên trao đổi với pool B dùng message flow.

Nếu đổi thành hai participant độc lập, phải xem lại công việc gửi/nhận, điều kiện chờ/phản hồi và đường đi của từng process. Chỉ đổi nét mà giữ nguyên ý tưởng một token đi xuyên hai bên sẽ làm mô hình khó hiểu hoặc sai nghĩa.

### Bài 3

Mọi ca bắt đầu ở B1 → T1 → G1:

| Ca | Đường đi tiếp | Kết quả trong phạm vi |
|---|---|---|
| P1 | G1 không hợp lệ → T2 → E1 | Trả sửa tiền qua M2; chưa xét nhánh chọn cấp |
| P2 | G1 hợp lệ → T3 → G2 thiếu → T4 → E2 | Trả bổ sung qua M3; chưa chọn cấp |
| P3 | G1 hợp lệ → T3 → G2 đủ → T5 → G3 dưới ngưỡng → T6 | Tạo lượt chờ trưởng bộ phận; sau đó chờ hành động T8 trong phạm vi |
| P4 | G1 hợp lệ → T3 → G2 đủ → T5 → G3 từ ngưỡng → T7 | Tạo lượt chờ giám đốc; sau đó chờ hành động T9 |
| P5 | G1 không hợp lệ → T2 → E1 | Số có phần thập phân không qua điều kiện số nguyên; không làm tròn |

P1 không vào trưởng bộ phận chỉ vì 0 nhỏ hơn 20 triệu. P2 thiếu chứng từ nên dừng trước T5 dù số tiền hợp lệ. P4 đúng 20 triệu thuộc giám đốc. Các message flow M2/M3 mang kết quả của nhánh trả lại; sequence flow T2 → E1 hoặc T4 → E2 vẫn thuộc pool B.

### Bài 4

Cần đưa kiểm tra số tiền lên trước, có nhánh trả sửa khi không hợp lệ; chỉ khi qua bước đó mới kiểm tra chứng từ, có nhánh trả bổ sung; chỉ khi đủ mới chọn cấp theo hai miền số tiền. Có thể dùng cấu trúc mục 6 hoặc mô hình khác giữ đúng nghĩa và thứ tự.

Association nối ghi chú hợp lệ chỉ cho người đọc biết lời giải thích liên quan. Nó không tạo activity kiểm tra, điều kiện gateway hay đường trả lại. Nếu mục tiêu có thực thi tự động, còn cần dữ liệu và cấu hình phù hợp; một dòng ghi chú chưa chứng minh hệ thống sẽ chặn được đầu vào sai.

### Bài 5

Kết luận chưa đủ căn cứ. Message flow biểu diễn trao đổi; phải đặc tả nhận diện trùng theo mã vận đơn/mã sự kiện trong phạm vi nguồn, so nội dung, liên kết kết quả cũ và ngăn tác động mới. Cùng cặp mã khác nội dung cần đường xử lý xung đột theo hợp đồng.

Cần phân biệt thời điểm phát sinh với thời điểm nhận và có quy tắc vòng đời/thứ tự được xác nhận; không dùng thông điệp nhận cuối làm trạng thái mới nhất một cách mặc định. Kết luận thất lạc cần nguồn kỳ vọng và điều kiện chờ/đối soát, không suy từ một mã chưa thấy.

Một mô hình hợp tác đúng loại đường là nền tảng để nói rõ các trao đổi, chưa thay bộ tiêu chí xử lý trùng, sai thứ tự hoặc thiếu dữ liệu. Ví dụ, việc vẽ lại E-02 không được làm phát thông báo giao hàng thêm lần nữa.

### Bài 6

Thời gian chờ là 30 phút theo thời gian liên tục. Hai mốc phải gắn với cùng lượt chờ, liên kết đúng phiếu/lần gửi và đúng nghĩa tạo hàng/bắt đầu.

Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%`. Sửa cấp không xóa lỗi lần đầu. Phiếu thiếu chứng từ vẫn vào hàng được báo riêng là vi phạm điều kiện tiếp nhận, không thêm vào mẫu số 4. Nếu chỉ nhìn cấp hiện tại sau sửa, có thể bỏ sót ca sai trước đó.

Text annotation không đủ bằng chứng đo. Cần dữ liệu gốc, lịch sử định tuyến, điều kiện tập phiếu và cách tính đã xác nhận. Nếu mẫu số bằng 0, chưa có tập dữ liệu để đánh giá tỷ lệ.

## 11. Dùng đúng loại đường khi bàn giao mô hình

Khi bàn giao cho nghiệp vụ, người phát triển hoặc người nghiệm thu, kèm lựa chọn ranh giới, danh mục thông điệp, các điều kiện đường đi và phần dữ liệu quan trọng. Cho người đọc theo một ca sai tiền, một ca thiếu chứng từ và hai ca dưới/đúng ngưỡng để kiểm tra mô hình.

Nếu dùng hình minh họa hoặc ký tự thay cho công cụ BPMN, nêu rõ giới hạn như trong bài này; không gắn nhãn một lưu đồ bất kỳ là BPMN đầy đủ. Khi chuyển sang mô hình BPMN, chọn đúng loại phần tử và đường nối, không chỉ làm các nét trông giống nhau.

Trong hồ sơ năng lực BA, có thể trình bày một lỗi điển hình và bản sửa có giải thích: message flow nội bộ cùng pool đổi về sequence flow; hoặc ghi chú điều kiện được bổ sung bằng các nhánh kiểm tra thật. Giá trị của bài làm là giữ đúng nghĩa quy trình và quy tắc, đồng thời cho người khác kiểm tra lại được bằng tình huống cụ thể.