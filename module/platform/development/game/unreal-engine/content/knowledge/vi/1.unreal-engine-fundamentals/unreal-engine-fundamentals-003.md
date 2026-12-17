# Lựa chọn phiên bản engine, template và nền tảng đích

> **Trọng tâm bài học:** Chọn phiên bản engine, template và nền tảng đích như một bộ quyết định có quan hệ, rồi kiểm chứng bằng lát cắt gameplay đại diện. **Nguyên tắc cốt lõi:** Chỉ khóa baseline mà nhóm có thể xây dựng, đóng gói và chạy thử trên thiết bị đích; một tùy chọn xuất hiện trong Editor hoặc một demo chạy tốt trên máy phát triển chưa chứng minh sản phẩm sẵn sàng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phiên bản engine, template, kiểu dự án Blueprint/C++, preset phần cứng và nền tảng đóng gói.
- Lọc phiên bản engine theo điều kiện bắt buộc trước khi cân nhắc tính năng mới.
- Chọn template dựa trên tương tác cốt lõi và phần việc có thể tận dụng thực sự.
- Mô tả nền tảng đích bằng thiết bị, đầu vào, độ phân giải, ngân sách khung hình và cách kiểm chứng.
- Ghi lại quyết định khởi tạo, bằng chứng thử nghiệm và điều kiện xem xét nâng cấp.

## 1. Bối cảnh và các lớp quyết định

Ba quyết định đầu tiên của dự án Unreal Engine có quan hệ chặt chẽ: phiên bản engine quyết định bộ công cụ và khả năng tương thích; template quyết định điểm xuất phát của gameplay; nền tảng đích quyết định giới hạn mà sản phẩm phải chạy trong đó. Chọn cả ba theo một video hướng dẫn hoặc theo máy mạnh nhất trong nhóm thường dẫn đến việc làm lại vào cuối dự án.

Bài này hướng dẫn cách chọn một bộ khởi tạo có căn cứ, kiểm chứng bằng một bản chơi được nhỏ và ghi lại quyết định để cả nhóm sử dụng thống nhất. Phạm vi là phát triển trò chơi bằng Blueprint và C++; chưa đi sâu vào cài SDK từng nền tảng, tối ưu renderer hay phát hành lên cửa hàng.

Tên tùy chọn, template, biến thể và hỗ trợ nền tảng có thể khác giữa các phiên bản Unreal Engine. Khi thực hành, dùng tài liệu có bộ chọn phiên bản trùng với bản engine của dự án. Bài không chỉ định một phiên bản UE mới nhất hoặc giả định máy học đã cài sẵn công cụ.

| Khái niệm | Trả lời câu hỏi nào? | Ví dụ trong bài | Điều không thể suy ra chỉ từ lựa chọn này |
| --- | --- | --- | --- |
| Phiên bản engine | Dùng bản Unreal Engine cụ thể nào để mở và build? | Một bản UE 5 đã được nhóm xác nhận, ghi đầy đủ số phiên bản | Mọi plugin đều tương thích |
| Cách nhận engine | Dùng bản cài sẵn hay bản build từ mã nguồn? | Bản cài qua Epic Games Launcher | Mọi nền tảng đều build được từ bản cài này |
| Template | Dự án bắt đầu với hành vi, nội dung và thiết lập nào? | Games → Third Person | Trò chơi đã có kiến trúc hoàn chỉnh |
| Blueprint hoặc C++ | Điểm khởi tạo logic và công cụ phát triển là gì? | Blueprint cho bản thử nghiệm tương tác | Dự án không thể bổ sung C++ về sau |
| Target Platform khi tạo dự án | Chọn nhóm thiết lập ban đầu hướng đến loại phần cứng nào? | Nhóm Desktop hoặc Mobile theo giao diện phiên bản | Đã cài đúng SDK hoặc đã tạo gói chạy được |
| Quality Preset | Khởi tạo mức chất lượng đồ họa theo lựa chọn nào? | Preset thiên về chất lượng hoặc khả năng mở rộng | Bảo đảm một mức FPS trên máy người chơi |
| Nền tảng đóng gói | Tạo sản phẩm cho hệ điều hành hoặc thiết bị nào? | Windows 64-bit, Android hoặc một nền tảng được hỗ trợ khác | Chỉ cần đổi tên file để chạy trên nền tảng khác |
| Build configuration | Bản build phục vụ phát triển, kiểm thử hay phân phối? | Development trong lần kiểm chứng đầu | Development có cùng hành vi và công cụ chẩn đoán với Shipping |

Khi tạo dự án, Unreal Project Browser cho phép chọn template và các mặc định như nền tảng, chất lượng, Starter Content. Đây là những lựa chọn khởi tạo; người học vẫn cần kiểm tra Project Settings và quy trình build của dự án. Xem [Creating a New Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-a-new-project-in-unreal-engine).

### 1.1. Máy phát triển khác thiết bị người chơi

Một nhóm có thể dùng máy Windows cấu hình cao để tạo một trò chơi cho điện thoại. Máy Windows là **host phát triển**; điện thoại là **thiết bị đích**. Hai máy có ngân sách bộ nhớ, đồ họa, đầu vào và công cụ kiểm thử khác nhau.

Do đó, phiếu khởi tạo phải có hai dòng riêng:

- **Môi trường phát triển:** hệ điều hành, phần cứng, engine, trình biên dịch nếu có, dung lượng làm việc.
- **Môi trường chạy sản phẩm:** hệ điều hành đích, loại thiết bị, cấu hình đại diện, đầu vào và yêu cầu vận hành.

Đừng lấy cấu hình khuyến nghị cho Unreal Editor làm cấu hình tối thiểu của trò chơi. Cấu hình chạy Editor phục vụ hoạt động phát triển; cấu hình của sản phẩm phải được xác định từ nội dung và bản build thực tế. Đối chiếu công cụ phát triển với [Hardware and Software Specifications](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine).

## 2. Chọn phiên bản engine bằng điều kiện tương thích

### 2.1. Ghi chính xác phiên bản, không chỉ ghi “UE5”

Nếu một máy dùng bản khác các máy còn lại, lỗi có thể xuất hiện ở asset, plugin, biên dịch hoặc quy trình đóng gói. Tên “UE5” không đủ để tái hiện môi trường.

Tối thiểu cần ghi:

1. Số phiên bản đầy đủ của engine được chấp nhận.
2. Cách phân phối: Launcher hoặc source build.
3. Nếu là source build: nhánh và commit hoặc mã build dùng chung.
4. Plugin bắt buộc cùng phiên bản hoặc nguồn phát hành tương ứng.
5. Toolchain và SDK mà dự án thực sự dùng khi build cho nền tảng đích.
6. Đường dẫn tài liệu và ghi chú thử nghiệm của nhóm.

Số trong tên thư mục cài đặt chỉ giúp nhận diện; cần xác nhận phiên bản ở môi trường engine thực tế. Với source build, một nhãn nội bộ phải truy ngược được về mã nguồn để tránh hai máy có cùng tên nhưng khác nội dung.

### 2.2. Dùng cổng loại trừ trước khi chấm điểm

Trước khi hỏi “bản nào có nhiều tính năng hơn?”, hãy kiểm tra những điều khiến dự án không thể triển khai.

| Cổng kiểm tra | Câu hỏi cụ thể | Bằng chứng mong đợi |
| --- | --- | --- |
| Nền tảng | Bản engine này hỗ trợ đường build cần dùng không? | Tài liệu đúng phiên bản và một lần build nhỏ |
| Plugin bắt buộc | Plugin có bản phù hợp với engine và nền tảng đích không? | Thông tin hỗ trợ và thử nghiệm trong dự án tối thiểu |
| Công cụ | Máy nhóm và máy build có toolchain, SDK phù hợp không? | Phiếu môi trường và log build |
| Nội dung | Asset hoặc hệ thống bắt buộc có mở được và hoạt động không? | Map thử đại diện và kết quả đọc log |
| Nhân lực | Nhóm có thể xử lý lỗi của lựa chọn này trong thời gian hiện có không? | Phân công người phụ trách và phương án dự phòng |
| Khôi phục | Có bản dự án trước chuyển đổi và cách quay về không? | Mốc version control hoặc bản sao đã kiểm tra |

Một plugin quan trọng chưa được xác nhận tương thích là một rủi ro chưa đóng, không phải một điểm trừ nhỏ có thể bù bằng giao diện đẹp hơn. Bảng chấm điểm chỉ nên dùng sau khi các ứng viên đã vượt qua cổng bắt buộc.

**Ví dụ suy luận:** Một trò chơi cần plugin điều khiển thiết bị tương tác. Bản engine A đã chạy thử plugin trên thiết bị đó; bản B có tính năng ánh sáng hấp dẫn nhưng chưa có bằng chứng plugin hoạt động. Nếu tính năng ánh sáng chưa thuộc yêu cầu bắt buộc, A là lựa chọn có căn cứ hơn cho mốc giao gần nhất. Đây là quyết định của tình huống, không phải quy tắc “bản cũ luôn tốt hơn”.

### 2.3. Phân biệt lợi ích và chi phí chuyển phiên bản

Nâng engine có thể đem lại sửa lỗi, khả năng nền tảng hoặc công cụ cần thiết. Đồng thời, nhóm phải dự trù kiểm tra lại:

- Mã C++ và API đang sử dụng.
- Plugin, module và công cụ build.
- Blueprint có cảnh báo hoặc thay đổi hành vi.
- Material, ánh sáng, camera và hình ảnh so với mốc tham chiếu.
- Đường đi gameplay, lưu/tải và input.
- Cook, packaging và chạy ngoài Editor.

Không nên nâng chỉ vì tên phiên bản lớn hơn, cũng không nên giữ vô thời hạn một bản đang chặn yêu cầu quan trọng. Quyết định nên trả lời được: **vấn đề nào được giải quyết, bằng chứng nào chứng minh và chi phí kiểm chứng nằm ở đâu?**

### 2.4. Bản phát hành thử nghiệm cần phạm vi riêng

Một bản engine được ghi là Preview hoặc một tính năng được đánh dấu thử nghiệm có thể phù hợp cho nhánh nghiên cứu. Không lấy kết quả nghiên cứu đó làm cam kết giao sản phẩm trước khi kiểm tra mức sẵn sàng, hạn chế và khả năng phục hồi của chính phiên bản đang dùng.

Hãy tách hai mục:

- **Baseline sản xuất/học tập:** bộ phiên bản dùng chung cho bài và bản giao hiện tại.
- **Nhánh thử nghiệm:** nơi đánh giá tính năng mới, không tự thay thế baseline.

“Đã mở được dự án” chỉ là một bước của kiểm chứng. Nhóm vẫn phải chạy gameplay, build và thử thiết bị đích trước khi quyết định thay baseline.

## 3. Chọn template theo vòng lặp chơi cốt lõi

Template là điểm xuất phát để giảm phần việc lặp lại. Nó không thay thế việc hiểu Actor, Component, Pawn, Controller, GameMode hay cấu trúc nội dung của dự án.

Theo [Templates Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-templates-reference), các template trò chơi cung cấp điểm khởi đầu cho nhiều góc nhìn và tương tác khác nhau. Tên và các biến thể phải được kiểm tra trong bản engine đang sử dụng.

### 3.1. Bắt đầu từ hành vi cần chứng minh

Trước khi chọn, viết một câu:

> Người chơi điều khiển ai, nhìn qua camera nào, dùng đầu vào gì và lặp lại hành động nào để tiến bộ?

Một số đối chiếu khởi đầu:

| Hành vi chủ đạo | Ứng viên nên khảo sát | Điều phải xác minh thêm |
| --- | --- | --- |
| Đi lại trong không gian, quan sát nhân vật từ phía sau | Third Person | Camera, chuyển động và input phù hợp thiết bị |
| Quan sát thế giới theo góc nhìn nhân vật | First Person | Tương tác, cảm giác camera và yêu cầu riêng của trò chơi |
| Điều khiển từ góc nhìn trên cao | Top Down | Cách chọn điểm đến hoặc điều khiển trực tiếp có đúng thiết kế không |
| Tương tác với thiết bị VR | VR template của phiên bản | Thiết bị, input và plugin thực tế |
| Gameplay độc đáo, không tận dụng nhiều cơ chế có sẵn | Blank | Chi phí tự dựng camera, điều khiển và map thử |

Các tên trong bảng là ứng viên để khảo sát, không phải danh sách cố định cho mọi phiên bản. Một template giàu nội dung hơn chưa chắc tiết kiệm thời gian nếu phần lớn logic phải loại bỏ.

### 3.2. Kiểm kê trước khi giữ hoặc xóa

Sau khi tạo bản thử nghiệm, kiểm kê:

- Map khởi đầu và map thực sự được dùng khi chơi.
- Pawn hoặc Character người chơi.
- Controller và GameMode được sử dụng.
- Input action, mapping và cách kích hoạt.
- Camera cùng thành phần điều khiển góc nhìn.
- Blueprint, material, animation và plugin do template thêm vào.

Chia thành ba nhóm:

1. **Giữ:** trực tiếp phục vụ vòng lặp chơi.
2. **Thay:** cùng mục đích nhưng cần triển khai khác.
3. **Chưa rõ:** cần truy vết tham chiếu trước khi xóa.

Không xóa hàng loạt nội dung chưa hiểu chỉ để thư mục trông gọn. Ngược lại, không giữ toàn bộ demo chỉ vì sợ thiếu. Mục tiêu là hiểu những phụ thuộc đang phục vụ bản thử nghiệm.

### 3.3. Blueprint hay C++ là quyết định tổ chức công việc

Một nhóm thiên về thiết kế có thể bắt đầu với Blueprint để kiểm chứng tương tác nhanh. Một nhóm đã chuẩn bị toolchain C++ có thể chọn template C++ để triển khai sớm nền tảng gameplay bằng mã.

Unreal Engine cho phép kết hợp hai cách. Dự án Blueprint có thể bổ sung lớp C++ sau đó; lựa chọn ban đầu không phải cam kết chỉ dùng một công nghệ suốt vòng đời. Xem [Coding in Unreal Engine: Blueprint vs. C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus) và [C++ Quick Start](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-cpp-quick-start).

Cách đặt câu hỏi hữu ích:

- Ai cần chỉnh hành vi hằng ngày?
- Logic nào cần khả năng mở rộng, kiểm thử hoặc tích hợp riêng?
- Nhóm có thể biên dịch và chẩn đoán lỗi C++ trên các máy cần thiết không?
- Bản thử nghiệm hiện tại cần chứng minh thiết kế hay một yêu cầu kỹ thuật?

Không kết luận “Blueprint luôn chậm” hoặc “C++ tự động giúp trò chơi đạt FPS”. Nếu nghi ngờ hiệu năng, đo vấn đề cụ thể trước khi chuyển cách triển khai. Ở thời điểm chọn template, hãy ưu tiên năng lực nhóm và mục tiêu kiểm chứng.

### 3.4. Starter Content là lựa chọn cho quy trình, không phải gameplay

Starter Content có thể cung cấp vật liệu, mesh và nội dung đơn giản để dựng map thử nhanh. Việc bật hoặc tắt nên dựa trên nhu cầu học và dựng nguyên mẫu.

- Dùng khi cần khối hình và vật liệu để quan sát tương tác.
- Không dựa vào sự hiện diện của gói này để kết luận sản phẩm đã có bộ asset phát hành.
- Ghi lại phần nào là nội dung thử nghiệm và phần nào sẽ được thay.
- Kiểm tra nội dung tham chiếu trước khi dọn dẹp.

Lựa chọn này độc lập với việc template có đủ cơ chế cần dùng hay không.

## 4. Xác định nền tảng đích trước khi khóa hình ảnh

### 4.1. Viết mục tiêu thành điều kiện đo được

“Chạy trên PC” quá rộng. Một mô tả có ích hơn là:

- Hệ điều hành và kiến trúc cần hỗ trợ.
- Thiết bị thấp nhất mà nhóm cam kết kiểm chứng.
- Thiết bị đại diện cho phần lớn người dùng.
- Độ phân giải hoặc phạm vi độ phân giải.
- Kiểu đầu vào: bàn phím/chuột, tay cầm, chạm hoặc thiết bị XR.
- Mức tốc độ khung hình mục tiêu và cảnh đo.
- Giới hạn bộ nhớ, dung lượng cài đặt và thời gian tải mà sản phẩm tự đặt ra.
- Cách cài và chạy bản build trong đợt kiểm thử.

Không lấy một con số dung lượng hay bộ nhớ tùy ý làm yêu cầu phổ quát. Mọi ngân sách trong dự án cần có lý do từ thiết bị và trải nghiệm mong muốn.

### 4.2. Chuyển FPS thành ngân sách thời gian

Với mục tiêu tốc độ khung hình không đổi, có thể tính ngân sách khung hình lý tưởng:

```text
Ngân sách khung hình (ms) = 1000 / FPS mục tiêu

30 FPS  → khoảng 33,33 ms mỗi khung hình
60 FPS  → khoảng 16,67 ms mỗi khung hình
90 FPS  → khoảng 11,11 ms mỗi khung hình
```

Đây là phép quy đổi mục tiêu, không phải kết quả đo của một dự án. CPU và GPU có thể xử lý chồng lấp; không cộng máy móc hai thời gian rồi xem đó là toàn bộ thời gian khung hình. Ở bước khởi tạo, điều cần làm là ghi được ngân sách và cảnh nào sẽ dùng để kiểm tra nó.

Một map trống đạt 60 FPS chỉ chứng minh cấu hình map trống đó. Map kiểm chứng nên có một phần đại diện cho trò chơi: nhân vật, vật thể tương tác, ánh sáng và lượng nội dung dự kiến ở mức nguyên mẫu.

### 4.3. Renderer và tính năng phải theo thiết bị

Mobile có đường dựng hình và tập tính năng cần được xem xét riêng, không đơn thuần là bản desktop thu nhỏ. Chất lượng hình ảnh phải được đối chiếu với rendering path, API đồ họa, thiết bị và bản engine cụ thể. Xem [Unreal Engine Creating Mobile Games](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-creating-mobile-games).

Vì vậy, đừng quyết định một hệ thống ánh sáng hoặc material phức tạp chỉ từ ảnh trong Editor desktop rồi để việc kiểm tra điện thoại đến cuối. Nếu tính năng là bắt buộc, hãy tạo cảnh nhỏ có tính năng đó và kiểm chứng ngay trên thiết bị đích trước khi nhân rộng nội dung.

Preset chất lượng là điểm bắt đầu. Nó không thể thay cho:

- Ma trận tính năng hỗ trợ của phiên bản.
- Thiết lập cụ thể của renderer.
- Quy mô nội dung thực tế.
- Kết quả chạy bản build trên phần cứng.

### 4.4. Hỗ trợ nền tảng còn liên quan đến đường build

Một nền tảng có thể cần SDK, công cụ hoặc thành phần engine riêng. Chẳng hạn, tài liệu packaging của Epic nêu yêu cầu source build đối với phát triển và đóng gói console. Không suy rằng bản engine cài qua Launcher luôn đủ cho mọi đích. Xem [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project).

Tại thời điểm khởi tạo, chưa cần hoàn thiện toàn bộ quy trình phát hành nhưng phải có người chịu trách nhiệm trả lời:

1. Nhóm có thể chuẩn bị công cụ hợp lệ để build đích này không?
2. Có thiết bị kiểm thử hoặc cách truy cập thiết bị phù hợp không?
3. Có thể tạo một bản build nhỏ ngay trong giai đoạn đầu không?
4. Nếu chưa, rủi ro đó có làm thay đổi phạm vi hay mốc giao không?

Nếu câu trả lời chưa có bằng chứng, ghi rõ “chưa xác minh”, không ghi “được hỗ trợ” chỉ dựa trên một menu.

## 5. Quy trình khởi tạo và kiểm chứng tối thiểu

Sơ đồ dưới đây là quy trình ra quyết định, không phải tự động hóa của Unreal Engine:

```mermaid
flowchart TD
    A["Mô tả vòng lặp chơi và thiết bị"] --> B["Xác định điều kiện bắt buộc"]
    B --> C["Lọc phiên bản engine"]
    C --> D["Khảo sát template phù hợp"]
    D --> E["Tạo dự án thử nghiệm nhỏ"]
    E --> F["Kiểm tra gameplay và công cụ"]
    F --> G["Đóng gói và chạy trên đích"]
    G --> H{"Đạt điều kiện đã đặt?"}
    H -- "Có" --> I["Ghi baseline và lý do"]
    H -- "Chưa" --> J["Xác định giả định sai"]
    J --> C
```

### Bước 1: Chuẩn bị phiếu mục tiêu

Viết ngắn về sản phẩm, thiết bị, đầu vào và mốc cần chứng minh. Ví dụ: trò chơi khám phá góc nhìn thứ ba, một người chơi, điều khiển bàn phím/chuột, chạy trên hai máy Windows kiểm thử đã xác định.

Chưa chọn engine chỉ vì đã có sẵn trên máy nếu bản đó chưa vượt qua cổng tương thích.

### Bước 2: Chọn ứng viên engine và kiểm tra tài liệu

Đối chiếu plugin bắt buộc, toolchain, yêu cầu nền tảng và ghi chú thay đổi liên quan. Ghi những gì đã biết và những gì còn phải chạy thử.

Giữ số ứng viên vừa đủ để kiểm chứng. Nếu chỉ có một ứng viên đáp ứng toàn bộ điều kiện, không cần chấm điểm nhiều bản để tạo vẻ chính xác.

### Bước 3: Tạo project kiểm chứng riêng

Trong Unreal Project Browser của engine được chọn:

1. Chọn nhóm Games.
2. Chọn template phù hợp vòng lặp chơi.
3. Chọn Blueprint hoặc C++ theo kế hoạch nhóm.
4. Chọn nhóm nền tảng và chất lượng khởi tạo phù hợp.
5. Quyết định có dùng Starter Content.
6. Đặt tên dự án và thư mục rõ ràng.
7. Tạo dự án rồi xác nhận engine thực sự dùng để mở nó.

Giao diện có thể thay đổi theo phiên bản; nếu không thấy đúng nhãn trong tài liệu, kiểm tra bộ chọn phiên bản thay vì đoán tùy chọn tương đương.

### Bước 4: Hiểu bản khởi tạo

Chơi thử map của template, xác định Pawn, camera, GameMode và input đang tham gia. Ghi ít nhất một điểm template giúp tiết kiệm việc làm và một điểm cần thay.

Nếu chọn C++, thực hiện một lần biên dịch bằng toolchain dự kiến. Nếu chưa có C++, không dùng việc Play In Editor thành công để suy ra môi trường C++ đã sẵn sàng.

### Bước 5: Tạo một lát cắt gameplay nhỏ

Thêm một mục tiêu tương tác đơn giản, chẳng hạn đi từ vị trí bắt đầu tới ba điểm đánh dấu trong map nhỏ. Dùng hình học và nội dung tối thiểu đủ kiểm tra camera, di chuyển, va chạm và đầu vào.

Đây là lát cắt kiểm chứng lựa chọn nền tảng, chưa phải hệ thống nhiệm vụ đầy đủ. Tránh đưa nhiều plugin tùy chọn vào cùng lúc vì sẽ khó xác định nguyên nhân khi lỗi xuất hiện.

### Bước 6: Kiểm tra bản chạy ngoài Editor

Tạo bản đóng gói thử cho nền tảng đã chọn bằng đường build đúng phiên bản. Mở bản đó trên thiết bị đại diện, kiểm tra map khởi đầu, điều khiển, hình ảnh và đường đi chính.

Phân biệt các giai đoạn build, cook, stage, package, deploy và run. Build tạo hoặc biên dịch phần cần thiết; cook chuẩn bị nội dung cho đích; package tạo bộ phân phối; deploy và run đưa bản build lên thiết bị rồi chạy. Tài liệu [Build Operations](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine) giải thích quy trình và yêu cầu SDK phù hợp.

Nếu mới thử trong Editor hoặc chỉ mới package thành công, phiếu kết quả phải phản ánh đúng mức đã làm, không ghi “đã kiểm chứng trên thiết bị”.

### Bước 7: Khóa baseline và ghi các điểm còn mở

Khi lát cắt nhỏ đạt điều kiện, ghi baseline để mọi máy theo cùng một bộ lựa chọn. Đính kèm thông tin phiên bản, log hoặc vị trí bản build mà nhóm có thể kiểm tra lại.

Một quyết định tốt vẫn có thể có rủi ro còn mở. Điều quan trọng là chỉ rõ rủi ro nào được chấp nhận, ai xử lý và khi nào cần đánh giá lại.

## 6. Sản phẩm mẫu: chọn cấu hình cho trò chơi khám phá nhỏ

### 6.1. Đề bài và dữ kiện

Đây là tình huống giả lập phục vụ suy luận, không phải kết quả benchmark hay thử nghiệm engine đã được thực hiện.

Nhóm ba người chuẩn bị bản chơi thử trong sáu tuần:

- Người chơi điều khiển một nhân vật, camera phía sau nhân vật.
- Lối chơi chính là di chuyển qua một khu vườn nhỏ và kích hoạt ba điểm quan sát.
- Bản giao đầu tiên chạy trên Windows 64-bit bằng bàn phím/chuột.
- Nhóm có một máy phát triển và hai máy kiểm thử đã ghi cấu hình trong phiếu thiết bị.
- Mục tiêu thiết kế là 60 FPS ở 1920 × 1080 trên máy kiểm thử thấp hơn, trong tuyến đi bộ chuẩn dài ba phút.
- Nhóm biết Blueprint; một thành viên biết C++ nhưng chưa chuẩn bị đầy đủ toolchain trên mọi máy.
- Không có plugin bắt buộc ngoài nhu cầu mà engine/template đã đáp ứng.
- Nhóm không có yêu cầu bắt buộc về một tính năng đồ họa vừa được bổ sung.

Có hai ứng viên engine:

- **E0:** nhãn cho một bản phát hành cụ thể đã có phiếu môi trường dùng chung. Trong giả định bài tập, nhóm đã tạo và chạy được bản build nhỏ trên cả hai máy.
- **E1:** nhãn cho một bản mới hơn. Chưa kiểm tra hết đường build và hành vi trên hai máy.

E0 và E1 chỉ là nhãn phân tích trong tình huống. Khi áp dụng thực tế, phải thay bằng số phiên bản hoặc mã build chính xác; không nhập các nhãn này làm phiên bản engine.

### 6.2. So sánh quyết định

| Quyết định | Lựa chọn ban đầu | Căn cứ | Điều phải xác minh |
| --- | --- | --- | --- |
| Engine | E0 theo dữ kiện giả lập | Đã có bằng chứng cho đường build cần dùng | Khả năng chạy lát cắt gameplay thật |
| Template | Third Person | Camera và điều khiển gần vòng lặp chơi | Các Blueprint, input và nội dung thực sự được tạo |
| Logic khởi đầu | Blueprint | Phù hợp nhân lực và mục tiêu tương tác | Tổ chức logic có rõ ràng và dễ sửa không |
| Nền tảng đầu tiên | Windows 64-bit | Đúng bản giao và thiết bị hiện có | Bản đóng gói chạy trên cả hai máy |
| Chất lượng | Preset khởi đầu thiên về khả năng mở rộng nếu phù hợp bản engine | Giảm rủi ro khóa hình ảnh quá sớm | Đo thực tế và chỉnh theo cảnh đại diện |
| Phạm vi hình ảnh | Map nhỏ, hình khối và vật liệu đơn giản | Kiểm chứng gameplay trước | Có đủ nội dung đại diện để việc đo có nghĩa |

Không có lý do để chọn template Blank chỉ nhằm chứng minh nhóm “tự làm từ đầu”. Cũng không cần lấy một dự án mẫu lớn với nhiều hệ thống ngoài phạm vi nếu nhóm chưa hiểu các phụ thuộc của nó.

Lựa chọn E0 không xác nhận E1 kém chất lượng. Nhóm chỉ đang ưu tiên bằng chứng có liên quan đến bản giao hiện tại. Nếu E1 giải quyết một lỗi đang chặn dự án, đánh giá phải được thực hiện lại với dữ kiện mới.

### 6.3. Sản phẩm ghi nhận quyết định

Hồ sơ dưới đây chốt quyết định ở mức thiết kế theo đúng dữ kiện giả lập. E0 tham chiếu phiếu môi trường của nhóm đã có trong đề; không phát minh số phiên bản hay số đo chưa được cung cấp. Đây không phải cấu hình để Unreal Engine tự đọc hoặc một bản build đã được bài học chạy thử.

```text
QUYẾT ĐỊNH KHỞI TẠO: GardenWalk

Mục tiêu:
- Khám phá góc nhìn thứ ba, một người chơi.
- Tuyến kiểm tra: bắt đầu → điểm A → điểm B → điểm C → kết thúc.
- Thiết bị kiểm thử: máy thấp và máy đại diện trong phiếu thiết bị.
- Mục tiêu: 60 FPS, 1920 × 1080, tuyến chuẩn ba phút.

Engine:
- Chọn E0: baseline có đường build nhỏ đã được xác nhận trong dữ kiện.
- Giữ nguyên cách nhận engine và toolchain thuộc phiếu E0 đã khóa.
- E1 ở nhánh khảo sát, chưa thay E0.
- Khi tạo dự án thật, tra phiếu E0 để dùng đúng số phiên bản/mã build.

Project:
- Games / Third Person.
- Blueprint ở lát cắt đầu.
- Starter Content: chỉ tận dụng vật liệu và mesh cho map kiểm chứng.
- Đích giao: Windows 64-bit, bàn phím/chuột.
- Chất lượng: khởi đầu hướng khả năng mở rộng, sau đó quyết định bằng đo.
- Preset không được xem là bằng chứng đạt 60 FPS.

Bằng chứng bắt buộc:
- Đường đi chính hoạt động trong Editor.
- Bản đóng gói mở đúng map trên cả hai máy.
- Input và camera sử dụng được ở bản đóng gói.
- Số liệu đo có tên máy, cấu hình, cảnh và bản build.
- Lỗi quan trọng được ghi lại, không chỉ mô tả “máy em chạy được”.

Xem xét lại khi:
- Xuất hiện yêu cầu nền tảng mới.
- Plugin bắt buộc thay đổi.
- Engine hiện tại có lỗi chặn không thể xử lý hợp lý.
- Tính năng mới đem lại lợi ích đủ lớn để trả chi phí kiểm chứng.
```

### 6.4. Tiêu chí nghiệm thu lát cắt

Để chấp nhận bộ khởi tạo cho mốc tiếp theo, người học cần cung cấp:

1. Phiếu ghi đầy đủ engine và lựa chọn project, không dùng “UE5 bản mới”.
2. Map nhỏ có thể hoàn thành tuyến đi bộ bằng đầu vào đã xác định.
3. Bản đóng gói mở được trên thiết bị đích, không phụ thuộc việc Editor đang mở.
4. Kết quả kiểm tra camera, va chạm và ba điểm quan sát.
5. Bảng đo hiệu năng ghi điều kiện đo và nhận xét so với ngân sách khoảng 16,67 ms.
6. Danh sách lỗi còn mở và quyết định chấp nhận hoặc cần sửa trước.

Mức 60 FPS trong tình huống là yêu cầu giả lập của nhóm. Bài không khẳng định một template, engine hay preset cụ thể sẽ tự đạt con số đó.

Nếu bản build mới chỉ chạy được trên máy mạnh, chưa được nghiệm thu tiêu chí thiết bị thấp. Nếu chưa có số liệu, ghi “chưa đo”, không điền một kết quả mong muốn vào cột kết quả thực tế.

### 6.5. Hợp đồng nghiệm thu hoàn chỉnh GardenWalk

Sản phẩm đầu ra của bài lựa chọn này là **hồ sơ quyết định kèm bộ quy tắc chấp nhận**, không phải một trò chơi hoàn chỉnh. Hợp đồng dưới đây đủ để hai người đọc cùng dữ kiện đi đến cùng kết luận; các kết quả chạy máy thật vẫn phải được thực hiện riêng.

| Mã | Given — điều kiện đầu vào | When — hành động kiểm tra | Then — kết quả phải đạt |
| --- | --- | --- | --- |
| GW-01 | E0 có phiếu môi trường và đường build nhỏ đã xác nhận; E1 chưa đủ bằng chứng | Chọn baseline cho mốc sáu tuần | Chọn E0, lưu tham chiếu phiếu engine/toolchain; không thay bằng E1 chỉ vì mới hơn |
| GW-02 | Vòng lặp gồm di chuyển góc nhìn thứ ba và ba điểm quan sát | Tạo bản kiểm chứng Third Person bằng Blueprint | Kiểm kê được Character, camera, GameMode, input và map; hoàn thành tuyến bắt đầu → A → B → C → kết thúc |
| GW-03 | Cùng một bản đóng gói Windows 64-bit được giao cho hai máy trong phiếu thiết bị | Mở bản ngoài Editor và đi hết tuyến bằng bàn phím/chuột | Cả hai máy mở đúng map, di chuyển và kích hoạt đủ ba điểm; thiếu một máy thì chưa đạt kiểm chứng thiết bị |
| GW-04 | Tuyến chuẩn ba phút, 1920 × 1080 và mục tiêu 60 FPS | Thu số liệu với cấu hình thực tế đã ghi, trên máy thấp hơn | Báo cáo đối chiếu ngân sách khoảng 16,67 ms và nêu hiện tượng vượt ngân sách; không suy kết quả từ preset hoặc chỉ một ảnh FPS |
| GW-05 | Gameplay đạt nhưng máy thấp hơn chưa được đo | Người rà soát quyết định khóa bản giao | Giữ kết luận hiệu năng ở “chưa xác minh”; không ký đạt toàn bộ chỉ nhờ chạy được trên máy mạnh |
| GW-06 | E1 sửa một lỗi chặn đã được tái hiện ở E0 | Thử nâng trên bản sao có đủ asset và cấu hình | Chỉ thay baseline khi plugin/toolchain, gameplay và bản đóng gói trên hai máy vượt lại bộ kiểm tra; nếu không, giữ nguyên bản E0 để khôi phục |

Trình tự dùng hợp đồng: chốt GW-01 trước, thực hiện GW-02, tạo một bản đóng gói cho GW-03 rồi đo theo GW-04. Chỉ kết luận đạt phạm vi đã có bằng chứng; GW-05 là nhánh thiếu bằng chứng, còn GW-06 là nhánh ngoại lệ làm mở lại quyết định engine. Bộ quy tắc là đầu ra đã hoàn thành của ví dụ; không có số đo giả được điền vào kết quả thực tế.

**Ba lý do thiết kế:**

1. **Tách chọn baseline khỏi chọn tính năng:** E0 được chọn vì bằng chứng liên quan đến bản giao, không phải vì số phiên bản thấp hơn; điều này tránh chấm điểm che điều kiện chặn của E1.
2. **Tách gameplay khỏi hiệu năng:** Third Person và Blueprint giảm việc dựng lại tương tác sẵn có, nhưng GW-03/GW-04 vẫn phải kiểm tra độc lập vì tận dụng template không bảo đảm bản đóng gói hoặc FPS.
3. **Tách kiểm chứng khỏi chuyển đổi:** dùng cùng bản đóng gói cho hai máy giúp so sánh có nghĩa; bản sao nâng cấp giữ đường quay về khi asset đã được lưu bằng engine mới.

## 7. Thay đổi phiên bản hoặc nền tảng sau khi khởi tạo

### 7.1. Nâng engine trên bản sao hoặc nhánh riêng

Epic khuyến nghị chuyển đổi trên bản sao dự án. Một dự án đã chuyển sang phiên bản mới không được giả định có thể mở lại bằng phiên bản cũ. Xem [Updating Projects to Newer Versions](https://dev.epicgames.com/documentation/en-us/unreal-engine/updating-projects-to-newer-versions-of-unreal-engine).

Quy trình có kiểm soát:

1. Xác nhận bản hiện tại mở, build và chạy được.
2. Lưu mốc khôi phục đầy đủ, bao gồm asset và cấu hình cần thiết.
3. Tạo nhánh hoặc bản sao cho thử nghiệm nâng cấp.
4. Kiểm tra plugin và toolchain cho engine mới.
5. Chuyển đổi trên bản sao.
6. Đọc log, xử lý lỗi biên dịch và cảnh báo quan trọng.
7. Chạy lại tuyến gameplay và các cảnh kiểm chứng.
8. Đóng gói rồi thử lại trên thiết bị đích.
9. So sánh với baseline và quyết định có thay baseline không.

Thay trường liên kết phiên bản của project không phải cách hạ cấp an toàn asset đã được lưu bằng engine mới. Đường quay về đáng tin là bản trước chuyển đổi được giữ nguyên.

Bản sao và nhánh phục vụ mục đích khác nhau nhưng đều cần bảo đảm dữ liệu nhị phân quan trọng được giữ lại. Một nhánh chỉ chứa mã nguồn mà bỏ thiếu asset không phải bản khôi phục đầy đủ của trò chơi.

### 7.2. Đổi nền tảng là mở lại một nhóm giả định

Nếu GardenWalk bổ sung Android, nhóm phải đánh giá lại:

- Đầu vào chạm và camera.
- Chữ, nút và bố cục giao diện.
- Rendering path và tính năng sử dụng.
- Bộ nhớ, dung lượng, tải nội dung.
- SDK, quy trình build và cài lên thiết bị.
- Thiết bị đại diện và kịch bản đo.

Bản Windows vẫn hữu ích để phát triển nhưng không thay thế bằng chứng chạy trên Android. Nếu chưa có thiết bị hoặc chưa xác nhận đường build, đó phải là rủi ro được ghi rõ trong kế hoạch.

### 7.3. Bổ sung C++ là thay đổi môi trường nhóm

Khi dự án Blueprint bắt đầu có C++, cần cập nhật phiếu môi trường và hướng dẫn build. Việc một thành viên có thể biên dịch không chứng minh máy khác đã có đầy đủ công cụ.

Tạo một thay đổi nhỏ, build lại theo quy trình chung và xác nhận thành viên cần thiết có thể mở dự án. Không dồn việc chuyển toàn bộ logic sang C++ vào cùng lần nâng engine nếu không có lý do; tách thay đổi giúp xác định nguyên nhân lỗi.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Dấu hiệu / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chọn engine mới nhất theo thói quen | Plugin hoặc build mới trở thành nút chặn | Lập bảng nền tảng/plugin/toolchain theo bản cụ thể; chỉ so sánh tính năng sau khi build lát cắt vượt các cổng |
| Giữ engine cũ bất kể lỗi đang chặn | Nhóm làm giải pháp tạm kéo dài dù đã có bản sửa phù hợp | Tái hiện lỗi chặn, thử bản sửa trên bản sao, rồi so sánh kết quả gameplay và đóng gói với baseline |
| Mỗi máy một phiên bản | Asset mở khác nhau, biên dịch không tái hiện được | Ghi số bản đầy đủ hoặc commit source build vào phiếu môi trường; đồng nhất máy rồi tái hiện lại lỗi |
| Nhầm template với kiến trúc sản phẩm | Dùng mọi lớp demo mà không hiểu vai trò | Truy từ map/GameMode đến Pawn, Controller và input; ghi phần giữ, phần thay trước khi mở rộng demo |
| Chọn Blank để tránh “phụ thuộc template” | Tốn thời gian dựng lại cơ chế chuẩn chưa liên quan mục tiêu | So sánh công việc camera/điều khiển cần tự làm ở Blank với template gần vòng lặp nhất; chọn từ chi phí đó |
| Tin quality preset bảo đảm FPS | Map thật chậm dù preset có tên phù hợp | Ghi cảnh, thiết bị, độ phân giải và bản build; đo thời gian khung hình rồi chỉnh tính năng gây vượt ngân sách |
| Đồng nhất máy phát triển với máy người chơi | Bản chạy tốt trên GPU mạnh nhưng kém ở thiết bị thấp | Chỉ định máy thấp và máy đại diện bằng cấu hình cụ thể; dùng cùng bản đóng gói để kiểm tra cả hai |
| Coi Play In Editor là nghiệm thu nền tảng | Bản đóng gói sai map, thiếu nội dung hoặc input khác | Đóng Editor, mở bản đóng gói trên đích và kiểm tra map đầu, input, tuyến gameplay bằng tiêu chí đã ghi |
| Chỉ thử mobile bằng preview | Bỏ sót hạn chế của thiết bị và đường build thực | Dùng preview để rà sơ bộ; đóng gói, cài và chạy cùng cảnh trên thiết bị mobile có tên trong phiếu |
| Nâng in-place bản duy nhất | Không có đường quay về khi asset đã chuyển đổi | Giữ mốc có đủ asset/cấu hình, xác nhận mở được bản gốc rồi chuyển đổi một bản sao tách biệt |
| Ghi “plugin hỗ trợ UE5” là đủ | Plugin không có binary hoặc hỗ trợ đích cần dùng | Ghi phiên bản plugin và nền tảng được hỗ trợ, chạy chức năng bắt buộc trong dự án tối thiểu rồi đóng gói |
| Thay nhiều biến cùng lúc | Không biết lỗi do engine, plugin, nội dung hay nền tảng | Tách thử nâng engine, cập nhật plugin và đổi nền tảng thành từng thay đổi; kiểm tra lại cùng tuyến sau mỗi lần |

Khi gặp lỗi, tách thành ba nhóm trước khi sửa: lỗi môi trường, lỗi tương thích, hoặc lỗi nội dung/gameplay. Không xóa tùy tiện asset hay thay engine nhiều lần để “thử may” khi chưa đọc log và chưa có mốc phục hồi.

## Bài thực hành

### Bài 1: Chọn template từ yêu cầu

Một ứng dụng học tập yêu cầu người dùng đi bộ trong một bảo tàng ảo, quan sát từ góc nhìn nhân vật và nhấn tương tác để xem thông tin. Nhóm chỉ cần bản desktop bằng bàn phím/chuột ở giai đoạn đầu.

**Đầu ra:** lập một hàng quyết định gồm template ứng viên, hai thành phần phải kiểm tra sau khi tạo và một lý do không chọn dự án mẫu lớn hơn. Giải thích lựa chọn dựa vào góc nhìn và đầu vào, không dựa vào số lượng asset demo.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

First Person là ứng viên hợp lý vì góc nhìn và điều khiển gần yêu cầu. Cần kiểm tra camera/input và Pawn hoặc Character được tạo. Nội dung demo không liên quan không làm tăng giá trị bản kiểm chứng, nhưng làm tăng phần phụ thuộc cần hiểu. Đáp án tốt vẫn phải kiểm tra template trong phiên bản engine đang dùng.

</details>

### Bài 2: Đánh giá engine có điều kiện chặn

Engine A có đường build đích đã xác nhận nhưng thiếu một công cụ thuận tiện. Engine B có công cụ đó, song plugin nhập dữ liệu bắt buộc chưa xác nhận tương thích. Mốc thử nghiệm còn hai tuần.

**Đầu ra:** viết bảng hai ứng viên có cột điều kiện chặn, bằng chứng còn thiếu và quyết định tạm thời; thêm điều kiện cụ thể cho phép đổi quyết định. Không dùng lợi ích công cụ mới để bù việc plugin bắt buộc chưa qua cổng.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

Tình trạng plugin của B là điểm cần giải quyết trước khi xem B như ứng viên đã đủ điều kiện. Chọn A tạm thời có thể hợp lý nếu công cụ mới chưa bắt buộc. Quyết định có thể thay khi plugin đã chạy thử thành công và nhóm có đủ thời gian kiểm chứng lại phần liên quan. Không dùng tổng điểm tính năng để che một điều kiện bắt buộc chưa đạt.

</details>

### Bài 3: Kiểm tra một cam kết hiệu năng

Nhóm nói “đã chọn Mobile và chất lượng thấp nên chắc chắn đạt 60 FPS”. Họ chỉ có ảnh chụp Editor trên máy phát triển.

**Đầu ra:** viết lại kết luận trong hai câu và lập danh sách dữ liệu cần bổ sung để kiểm chứng. Quy đổi 60 FPS sang ngân sách ms, nhưng không ghi ngân sách đó thành số đo thực tế.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

Chỉ có thể kết luận nhóm đã chọn một bộ mặc định ban đầu. Cần thiết bị, bản build, cảnh đại diện, độ phân giải, thiết lập thực tế, thời lượng/kịch bản chạy và số liệu đo. Mục tiêu 60 FPS tương ứng ngân sách lý tưởng khoảng 16,67 ms, chưa phải kết quả đo.

</details>

### Bài 4: Lập kế hoạch nâng engine

Dự án đang chạy trên một baseline xác định. Nhóm muốn nâng engine để xử lý một lỗi chặn đường phát hành. Một thành viên đề nghị mở trực tiếp bản duy nhất bằng engine mới rồi lưu lại.

**Đầu ra:** thiết kế kế hoạch theo thứ tự chuẩn bị mốc khôi phục → thử nâng → chạy kiểm tra → quyết định; mỗi bước có bằng chứng cần giữ. Nêu cả đường xử lý nếu Editor mở được nhưng bản đóng gói thất bại.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

Cần giữ bản trước chuyển đổi; thử trên bản sao/nhánh có đầy đủ asset; xác nhận plugin/toolchain; kiểm tra gameplay, hình ảnh và bản đóng gói trên đích. Không coi việc mở Editor thành công là đủ và không hứa hạ cấp asset bằng cách đổi nhãn phiên bản. Nếu packaging thất bại, giữ baseline cũ, đọc log ở bản sao và chỉ chấp nhận nâng sau khi khắc phục rồi kiểm chứng lại đường build.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ghi “UE5” chưa đủ để một thành viên khác tái hiện môi trường dự án?
2. Template và kiến trúc sản phẩm khác nhau ở trách nhiệm nào?
3. Một máy chạy Unreal Editor tốt có chứng minh trò chơi đạt yêu cầu trên thiết bị đích không? Vì sao?
4. Chọn Blueprint khi khởi tạo có ngăn nhóm bổ sung C++ về sau không? Điều gì cần thay đổi ở môi trường?
5. Chọn Target Platform là Mobile đã chứng minh SDK và bản đóng gói mobile hoạt động chưa?
6. Tại sao “đã package thành công” và “đã kiểm chứng trên thiết bị” là hai mức bằng chứng khác nhau?
7. Khi bản nâng cấp mở được nhưng làm hỏng một asset quan trọng, đâu là đường quay về đáng tin thay vì đổi nhãn phiên bản?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–7</summary>

1. “UE5” chỉ nhận diện một dòng engine. Cần số phiên bản đầy đủ, cách phân phối, plugin và toolchain/SDK liên quan; source build còn cần commit hoặc mã build để hai máy không dùng hai nội dung khác nhau dưới cùng một tên.
2. Template cung cấp điểm bắt đầu với nội dung và hành vi sẵn có. Nhóm vẫn phải hiểu, tổ chức và thay đổi Pawn/Character, Controller, GameMode, input cùng phụ thuộc nội dung theo vòng lặp chơi; template không tự xác nhận kiến trúc cuối.
3. Không. Host phát triển và thiết bị người chơi có vai trò, phần cứng và giới hạn khác nhau. Phải kiểm tra bản sản phẩm trên thiết bị đã cam kết, không lấy yêu cầu chạy Editor làm yêu cầu tối thiểu của trò chơi.
4. Không. Có thể bổ sung lớp C++ và kết hợp với Blueprint, nhưng phải chuẩn bị toolchain phù hợp, cập nhật phiếu môi trường và xác nhận quy trình build trên các máy cần thiết.
5. Chưa. Đó là lựa chọn mặc định khởi tạo; còn phải xác nhận SDK/thành phần engine, cấu hình build, thiết bị và bản chạy thực tế theo đúng phiên bản.
6. Packaging tạo bộ phân phối; chưa chứng minh bộ đó mở đúng map, nhận input và chạy đủ tuyến trên máy đích. Chỉ ghi đã kiểm chứng khi có kết quả chạy bản tương ứng trên thiết bị xác định.
7. Quay về bản trước chuyển đổi đã được giữ nguyên và có đủ asset/cấu hình. Đổi trường liên kết engine không hoàn tác định dạng asset đã lưu bằng bản mới; vì vậy thử nâng phải tách khỏi bản phục hồi.

</details>

## Checklist nghiệm thu

- [ ] Ghi số phiên bản engine đầy đủ hoặc commit/mã source build để một máy khác nhận đúng cùng baseline.
- [ ] Đối chiếu các plugin bắt buộc với cả engine cụ thể và nền tảng đích, lưu bằng chứng thử chức năng cần dùng.
- [ ] Xác nhận toolchain/SDK trên máy phát triển và máy build cần thiết, không chỉ dựa vào lần Play In Editor.
- [ ] Ghi template, Blueprint/C++ và phần Starter Content thực sự giữ lại, kèm lý do phục vụ vòng lặp chơi.
- [ ] Kiểm kê được map, GameMode, Pawn/Character, Controller, camera và input trước khi xóa hoặc thay nội dung mẫu.
- [ ] Tách phiếu host phát triển khỏi phiếu thiết bị người chơi; ghi thiết bị thấp và thiết bị đại diện.
- [ ] Ghi độ phân giải, đầu vào, FPS mục tiêu và tuyến đo; quy đổi ngân sách ms mà không gọi đó là số đo.
- [ ] Kiểm tra cùng bản đóng gói ngoài Editor trên đủ thiết bị đã cam kết, gồm map đầu và đường đi chính.
- [ ] Đánh dấu riêng kết quả đã đo, chưa xác minh và lỗi còn mở; không ký đạt khi thiếu bằng chứng ở máy thấp.
- [ ] Giữ mốc khôi phục đủ asset/cấu hình và thử nâng trên bản sao; chạy lại tiêu chí chấp nhận trước khi đổi baseline.

Nếu chưa trả lời được câu hỏi hoặc chưa đánh dấu được một tiêu chí, trở lại phiếu khởi tạo và ghi thông tin còn thiếu. Sự chưa chắc chắn cụ thể hữu ích hơn một cam kết chung chung.

## Tổng kết

Bộ khởi tạo phù hợp được chọn từ yêu cầu sản phẩm, khả năng nhóm và bằng chứng chạy thực tế. Engine cần đáp ứng điều kiện tương thích; template cần phục vụ vòng lặp chơi; nền tảng đích cần được mô tả bằng thiết bị và giới hạn có thể đo.

Kết quả của bài là một quyết định có thể giải thích và tái hiện: dùng engine nào, bắt đầu từ đâu, chạy cho ai, đã kiểm chứng tới mức nào và khi nào sẽ xem xét lại. Đây là nền tảng cho các bài tiếp theo về gameplay, nội dung, kiểm thử và đóng gói.

## Tài liệu tham khảo

Các đường dẫn dưới đây có thể mặc định hiển thị tài liệu của bản engine khác với bản dự án. Chọn đúng phiên bản trước khi áp dụng hướng dẫn giao diện, toolchain hoặc tính năng.

- [Creating a New Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-a-new-project-in-unreal-engine): template và lựa chọn khởi tạo.
- [Templates Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-templates-reference): điểm xuất phát và phạm vi các template.
- [Coding in Unreal Engine: Blueprint vs. C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus): cách cân nhắc hai phương thức triển khai gameplay.
- [C++ Quick Start](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-cpp-quick-start): bổ sung lớp C++ và môi trường lập trình.
- [Hardware and Software Specifications](https://dev.epicgames.com/documentation/en-us/unreal-engine/hardware-and-software-specifications-for-unreal-engine): điều kiện máy và công cụ phát triển.
- [Unreal Engine Creating Mobile Games](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-creating-mobile-games): tra đường dựng hình, giới hạn phần cứng và kiểm thử khi hướng tới thiết bị mobile.
- [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project): nền tảng và khái niệm packaging.
- [Build Operations](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-operations-cooking-packaging-deploying-and-running-projects-in-unreal-engine): build, cook, stage, package, deploy và run.
- [Updating Projects to Newer Versions](https://dev.epicgames.com/documentation/en-us/unreal-engine/updating-projects-to-newer-versions-of-unreal-engine): chuyển đổi dự án và giữ bản khôi phục.
