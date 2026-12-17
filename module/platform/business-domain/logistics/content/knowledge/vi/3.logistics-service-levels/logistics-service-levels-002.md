# Vùng phục vụ, địa chỉ ngoài vùng và dịch vụ phụ thuộc địa bàn

> **Trọng tâm bài học:** Xác định khả năng phục vụ của đúng điểm lấy hoặc giao theo công đoạn, sản phẩm, loại kiện, COD và phiên bản đang hiệu lực. **Nguyên tắc cốt lõi:** Địa chỉ hợp lệ và phương án khả thi chưa phải sự chấp thuận hay kết quả giao; thay đổi vùng không được xóa trách nhiệm giữ kiện, lịch sử POD hoặc dòng tiền đã phát sinh.

## Mục tiêu học tập

- Phân biệt địa chỉ đã xác minh, mã địa bàn, vùng dịch vụ và vùng tính cước để không suy khả năng giao từ một khóa tra cứu.
- Lập ma trận khả năng theo công đoạn, sản phẩm, đặc tính từng kiện, COD và lịch phục vụ.
- Phân loại chính xác trường hợp ngoài vùng, thiếu sản phẩm, tạm ngừng và chưa đủ dữ kiện xác minh.
- Thiết kế hồ sơ quyết định có phiên bản, căn cứ và chấp thuận khi đổi địa chỉ, đổi điểm nhận hoặc thay cấu hình vùng.
- Kiểm chứng tác động của thay đổi dịch vụ lên từng kiện, bằng chứng giao, lần giao và khoản thu/nộp COD mà không tạo kết quả trùng.

Một địa chỉ có thể tìm thấy trên bản đồ nhưng không có dịch vụ giao tận nơi; cùng một địa chỉ có thể nhận hàng tiêu chuẩn nhưng không nhận hàng hẹn giờ hoặc không hỗ trợ thu hộ. Bài toán nghiệp vụ không phải chỉ trả lời “địa chỉ này thuộc tỉnh nào”, mà là **đơn vị nào có thể thực hiện công đoạn nào, cho loại hàng nào, tại địa điểm và thời điểm nào, với những điều kiện đã được chấp nhận**.

Bài học tập trung vào vùng lấy hàng, vùng giao, khả năng của điểm phục vụ và cách xử lý địa chỉ ngoài vùng trong mạng logistics. Các vùng, mã, lịch, giới hạn và số tiền trong ví dụ đều là dữ liệu giả định để phân tích, không phải biểu dịch vụ hoặc quy định của một nhà vận chuyển.

## 1. Vùng phục vụ không đồng nghĩa với địa giới hay mã bưu chính

**Vùng phục vụ** là phạm vi mà một bên vận hành chấp nhận thực hiện một hoặc nhiều công đoạn theo một cấu hình dịch vụ có hiệu lực. Phạm vi có thể được mô tả bằng danh sách khu vực, mã địa chỉ, tuyến đường, vùng hình học hoặc danh sách điểm phục vụ. Cách mô tả phải đủ để người vận hành đưa ra cùng một quyết định cho cùng dữ kiện.

| Khái niệm | Nó cho biết gì? | Không được suy ra điều gì? |
| --- | --- | --- |
| Địa chỉ được khai báo | Nơi người gửi hoặc người nhận yêu cầu thực hiện công việc | Có địa chỉ không có nghĩa địa chỉ đã được xác minh hoặc có dịch vụ |
| Địa chỉ đã chuẩn hóa | Các thành phần được diễn đạt theo cấu trúc thống nhất | Chuẩn hóa không chứng minh có đường tiếp cận hoặc có tuyến giao |
| Mã bưu chính hoặc mã địa bàn | Khóa tra cứu hoặc nhóm địa lý theo hệ thống tương ứng | Mọi địa điểm cùng mã đều có cùng sản phẩm, phụ phí hoặc lịch phục vụ |
| Vùng dịch vụ | Phạm vi áp dụng của một cấu hình nghiệp vụ | Vùng lấy hàng và vùng giao luôn trùng nhau |
| Điểm phục vụ | Cơ sở có vị trí, giờ hoạt động và chức năng được phép | Cơ sở gần nhất chắc chắn nhận đúng loại kiện hoặc được thu COD |
| Vùng tính cước | Nhóm dùng trong quy tắc giá của sản phẩm | Có thể báo giá thì chắc chắn đã nhận vận chuyển hoặc giao được |
| Lịch tuyến | Những thời điểm mạng dự kiến thực hiện công đoạn | Cứ đến ngày có tuyến là kiện đã được xếp lên chuyến hoặc đã giao |

Một hãng có thể lấy hàng tại khu công nghiệp theo lịch riêng nhưng không giao dân cư ở khu vực lân cận; một bưu cục có thể tiếp nhận khách mang hàng đến nhưng không có đội lấy tận nơi. Một đối tác có thể giao tại địa chỉ đích nhưng không cung cấp COD trong cùng phạm vi.

Vì vậy, kết luận “có phục vụ” phải luôn kèm **công đoạn và sản phẩm**. Một cột `isServiceable=true` dùng chung cho mọi mục đích sẽ không đủ để quyết định nhận yêu cầu, giao việc hoặc thông báo cho khách.

## 2. Lập ma trận khả năng theo công đoạn, sản phẩm và địa bàn

Một yêu cầu cần đi qua ba lớp kiểm tra riêng:

1. **Xác định điểm cần phục vụ:** có đủ bằng chứng về địa chỉ lấy, giao hoặc nhận hoàn hay chưa?
2. **Kiểm khả năng dịch vụ:** cấu hình nào cho phép thực hiện yêu cầu với loại hàng và điều kiện đi kèm?
3. **Kiểm khả năng thực hiện tại thời điểm đó:** có lịch, năng lực nhận việc và hạn chế vận hành đang hiệu lực hay không?

Các lớp không thay thế cho nhau. Một địa chỉ xác định đúng có thể nằm ngoài sản phẩm hẹn giờ; một yêu cầu phù hợp sản phẩm vẫn có thể phải tạm ngừng vì tuyến bị gián đoạn.

| Chiều cần xét | Ví dụ câu hỏi phải chốt | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| Chiều đi và công đoạn | Lấy tại nguồn, giao tại đích hay nhận hàng hoàn? | Chấp nhận lấy hàng ở nơi chỉ có điểm nhận gửi |
| Sản phẩm | Tiêu chuẩn, nhanh, hẹn giờ hay giao theo lịch tuyến? | Bán lời hẹn không thể thực hiện tại địa bàn |
| Đặc tính hàng | Từng kiện có khối lượng, kích thước, yêu cầu bảo quản nào? | Nhận kiện không qua được thiết bị hoặc điểm bàn giao |
| Dịch vụ bổ sung | Địa bàn có COD, kiểm hàng hoặc giao tại tầng theo cấu hình không? | Giao được hàng nhưng không có quyền thực hiện phần dịch vụ đã bán |
| Phạm vi tiền | Giới hạn COD áp dụng theo kiện, vận đơn hay lượt thu? | Tách hồ sơ để vô tình vượt giới hạn đã thiết kế |
| Lịch và thời điểm | Nhận yêu cầu lúc nào; lịch tuyến nào; có giờ chốt nhận không? | Dùng cùng lời hẹn cho yêu cầu trước và sau giờ chốt |
| Bên thực hiện | Mạng tự giao hay đối tác nào; đối tác xác nhận đến mức nào? | Coi thư mục đối tác là bằng chứng họ đã nhận việc |
| Điểm giao thực tế | Tại cửa, cổng cơ sở, quầy nhận hay một điểm hẹn được chấp thuận? | Ghi đã giao khi hàng mới đến khu vực hoặc đến bưu cục |
| Hiệu lực và ngoại lệ | Quy tắc nào có hiệu lực; có tạm ngừng tuyến không? | Dùng danh mục cũ để nhận thêm yêu cầu đã không còn phù hợp |

Không cần đưa mọi yếu tố thành một bảng khổng lồ. Có thể quản lý vùng cơ sở, năng lực từng sản phẩm, lịch phục vụ và các hạn chế riêng rồi kết hợp khi ra quyết định. Tuy nhiên, sản phẩm cuối phải giải thích được **đầu vào nào dẫn đến kết quả nào**, không chỉ trả về một màu xanh hoặc đỏ.

Với COD, “địa bàn hỗ trợ” chỉ nói về điều kiện dịch vụ. Nó không phải khoản thực thu. Số tiền khách phải trả khi nhận, tiền nhân viên đã thu, tiền đã nộp và tiền đã chuyển cho chủ hàng vẫn là các mốc riêng.

## 3. Xử lý địa chỉ: từ chuỗi khách nhập đến điểm được chấp thuận

### 3.1. Giữ được cả dữ liệu gốc và kết quả xác minh

Một hồ sơ địa chỉ nên giúp truy lại:

| Lớp dữ liệu | Nội dung mẫu | Ý nghĩa nghiệp vụ |
| --- | --- | --- |
| Khai báo gốc | Chuỗi khách nhập, ghi chú tìm đường, nơi lấy/giao được yêu cầu | Không mất ý định ban đầu khi sửa cách trình bày |
| Thành phần có cấu trúc | Tên đường, số nhà hoặc điểm mốc, địa bàn, mã tra cứu nếu có | Hỗ trợ tra cứu và kiểm thiếu; không ép cấu trúc không phù hợp thực tế |
| Kết quả xác minh | Điểm đã tìm, nguồn xác minh, mức chắc chắn, vấn đề chưa rõ | Cho biết đã định vị đến khu vực hay đúng cửa nhận |
| Địa chỉ được chấp thuận | Phiên bản địa chỉ dùng cho dịch vụ, người xác nhận và thời điểm | Căn cứ đánh giá vùng, lập tuyến và kiểm soát thay đổi |

Nếu người nhận nói “giao ở kho phía sau”, cần làm rõ đó là chỉ dẫn tiếp cận cùng địa chỉ hay đổi sang một cơ sở khác. Sửa một dòng ghi chú không được ngầm thay điểm kết thúc trách nhiệm.

Khi tên địa bàn hoặc danh mục địa chỉ thay đổi, cần lưu được tên đã khai báo, mã hoặc phiên bản danh mục dùng để đối chiếu và kết quả xác minh. Không coi một tên cũ còn trong chứng từ là bằng chứng người gửi khai sai; cũng không mặc định mọi tên cũ đều ánh xạ duy nhất sang tên mới.

### 3.2. Các dấu hiệu phải chuyển sang chờ xác minh

- Chỉ có tên một khu vực lớn, thiếu chi tiết để phân tuyến hoặc xác định điểm nhận.
- Cùng tên đường hoặc điểm mốc nhưng có nhiều vị trí phù hợp.
- Mã bưu chính và thành phần địa bàn không khớp trong nguồn tra cứu đang dùng.
- Tọa độ khách ghim chỉ tới cổng khu dân cư, còn điểm giao nằm ở khu vực có quy tắc khác.
- Địa chỉ sát ranh giới phục vụ mà dữ liệu hiện tại không đủ xác định thuộc bên nào.
- Địa chỉ được xác định nhưng chưa rõ phương tiện có thể tiếp cận điểm bàn giao đã hứa.

**Không tìm được kết quả tra cứu không đồng nghĩa đã xác nhận ngoài vùng.** Kết quả có thể là thiếu dữ liệu, danh mục lỗi hoặc nguồn xác minh chưa sẵn sàng. Trong các trường hợp đó, cần một trạng thái chờ có lý do và người xử lý thay vì tự từ chối hoặc mặc định nhận.

Một số thông tin tiếp cận, như giờ mở cổng hoặc vị trí quầy nhận, có thể bổ sung sau. Nhưng dữ liệu chưa có không được biến thành lời hẹn chắc chắn nếu nó quyết định khả năng phục vụ.

## 4. Quy tắc vùng phải có hiệu lực, mức ưu tiên và căn cứ

Một phiên bản cấu hình vùng cần tối thiểu: mã vùng, cách xác định thành viên, công đoạn/sản phẩm được áp dụng, điều kiện hàng và dịch vụ bổ sung, lịch, thời điểm hiệu lực, bên phê duyệt và căn cứ vận hành. Với đối tác, cần liên kết được với cấu hình hoặc xác nhận của đúng đối tác.

**Không dùng “bản cập nhật cuối cùng thắng” làm quy tắc nghiệp vụ mặc định.** Bản ghi mới nhất có thể là thông báo sửa mô tả chứ không phải thay đổi khả năng; một ngoại lệ tạm thời có thể chỉ áp dụng cho một tuyến hoặc một sản phẩm.

Thứ tự xử lý dưới đây là một thiết kế minh họa, cần được chủ vận hành chấp thuận trước khi áp dụng:

1. Xác định đúng địa chỉ, công đoạn và yêu cầu cần đánh giá.
2. Tìm tập quy tắc có hiệu lực tại thời điểm đánh giá và phù hợp phạm vi.
3. Kiểm các hạn chế tạm thời hoặc ngoại lệ được duyệt cho chính phạm vi đó.
4. Kiểm điều kiện của sản phẩm và các dịch vụ bổ sung bắt buộc.
5. Đưa ra phương án hợp lệ; nếu nhiều quy tắc còn mâu thuẫn thì chuyển người có quyền xác minh, không chọn tùy ý.
6. Lưu kết quả, căn cứ, phiên bản và phần điều kiện còn mở.

Nếu doanh nghiệp dùng vùng hình học, phải định nghĩa cách xử lý điểm trên đường ranh và độ chính xác của nguồn vị trí. Một tọa độ do hệ thống đoán từ tên khu phố không đủ để khẳng định điểm giao nằm trong vùng chỉ vì nó hiện ở phía trong đa giác. Nếu dùng danh sách địa bàn, phải xác định cách xử lý địa chỉ mới, mã không có trong danh mục và các tuyến chỉ phục vụ một phần địa bàn.

Cần phân biệt ba loại thay đổi:

| Thay đổi | Đối với yêu cầu mới | Đối với hàng đã được nhận |
| --- | --- | --- |
| Mở rộng hoặc thu hẹp danh mục sản phẩm theo vùng | Đánh giá theo phiên bản hiệu lực tại thời điểm quy định | Không tự sửa cam kết cũ; xác định chính sách chuyển tiếp và trường hợp cần chấp thuận |
| Tạm ngừng một tuyến hoặc điểm | Không nhận lời hẹn trái với hạn chế đang hiệu lực | Kiểm ảnh hưởng thực tế, xác định nơi giữ kiện, thông báo và chọn phương án xử lý |
| Sửa dữ liệu địa chỉ hoặc sửa lỗi ánh xạ | Kiểm lại trên dữ liệu đã xác minh | Lưu lịch sử trước/sau, rà các hồ sơ liên quan; không viết lại rằng quyết định cũ chưa từng xảy ra |

Lưu cam kết cũ không có nghĩa buộc tiếp tục một công đoạn không còn thực hiện được. Khi điều kiện vận hành thay đổi, phải mở một xử lý thay đổi hoặc ngoại lệ có bằng chứng, chứ không sửa lặng lẽ địa chỉ, lịch hoặc trạng thái hàng để làm hồ sơ trông như vẫn đúng.

## 5. Kết quả kiểm vùng cần nói được bước tiếp theo

Các nhãn dưới đây là mô hình nghiệp vụ mẫu, không phải bộ mã tiêu chuẩn bắt buộc:

| Kết quả | Điều kiện | Hành động tiếp theo |
| --- | --- | --- |
| Phù hợp | Địa chỉ đủ xác định, yêu cầu phù hợp cấu hình và không bị hạn chế đang áp dụng | Cho chọn phương án cụ thể; nhận việc vẫn theo quy trình xác nhận |
| Phù hợp có điều kiện | Có phương án nhưng cần đổi lịch, đổi điểm bàn giao hoặc có điều kiện riêng | Trình bày điều kiện để bên có quyền chấp thuận; không tự coi đã đồng ý |
| Không có sản phẩm được yêu cầu | Địa chỉ có thể phục vụ nhưng không có đúng sản phẩm hoặc dịch vụ bổ sung | Đề xuất sản phẩm khác nếu thực sự hợp lệ |
| Ngoài vùng | Điểm đã xác minh không thuộc phạm vi cung cấp của yêu cầu đang xét | Từ chối đúng phạm vi hoặc đề xuất điểm/đối tác có xác nhận |
| Tạm ngừng | Khả năng cơ sở có nhưng hạn chế vận hành đang chặn | Không nhận lời hẹn hiện không thể thực hiện; quản lý hàng đã nhận bằng ngoại lệ |
| Chưa xác định | Dữ liệu thiếu, nguồn kiểm lỗi hoặc quy tắc mâu thuẫn | Giữ chờ, giao người xử lý và nêu dữ kiện cần bổ sung |

Một kết quả nên đi kèm:

- Địa chỉ và phiên bản được đánh giá; công đoạn và sản phẩm đang yêu cầu.
- Đặc tính của đúng kiện hoặc tập kiện; COD và phạm vi giới hạn nếu có.
- Mã quyết định, thời điểm, phiên bản vùng/năng lực/lịch và hạn chế đã xét.
- Lý do cụ thể; phương án nào được phép, điều kiện nào chưa được chấp thuận.
- Thời điểm hoặc sự kiện khiến phải đánh giá lại, chẳng hạn đổi địa chỉ hay hết hiệu lực báo giá.

Tách **kết quả kiểm khả năng**, **xác nhận nhận dịch vụ**, **phân công tuyến** và **sự kiện hàng thực tế**. Kiểm vùng thành công không tạo bằng chứng nhận kiện; in nhãn không chứng minh hàng lên chuyến; tới vùng đích không chứng minh đã giao.

```mermaid
flowchart TD
    A["Nhận địa chỉ và yêu cầu dịch vụ"] --> B["Xác minh điểm lấy hoặc giao"]
    B --> C{"Đủ dữ kiện định vị?"}
    C -->|Không| D["Chờ xác minh, có người xử lý"]
    C -->|Có| E["Kiểm vùng, sản phẩm và điều kiện có hiệu lực"]
    E --> F{"Có hạn chế tạm thời?"}
    F -->|Có| G["Tạm ngừng hoặc lập phương án ngoại lệ"]
    F -->|Không| H{"Có phương án phù hợp?"}
    H -->|Không| I["Nêu đúng lý do ngoài vùng hoặc thiếu sản phẩm"]
    H -->|Có| J["Trình lịch, điểm bàn giao và điều kiện"]
    J --> K["Ghi nhận chấp thuận và căn cứ dịch vụ"]
    K --> L["Tiếp nhận kiện và phân công thực tế"]
    L --> M["Theo dõi bàn giao, kết quả giao và COD riêng"]
```

## 6. Địa chỉ ngoài vùng: phương án thay thế không phải sự đồng ý mặc định

Khi địa chỉ ngoài phạm vi yêu cầu, có thể xem xét các phương án sau nếu doanh nghiệp thực sự cung cấp:

| Phương án | Phải xác minh trước | Điều phải được chấp thuận |
| --- | --- | --- |
| Khách mang hàng đến điểm gửi | Điểm nhận được loại/khối lượng kiện và còn hoạt động | Thay công đoạn lấy tận nơi bằng nhận tại điểm; người thực hiện và lịch |
| Người nhận đến điểm nhận hàng | Điểm có khả năng lưu giữ, xuất đúng người và thu COD nếu cần | Điểm mới, điều kiện nhận, thời hạn lưu và cách xử lý quá hạn |
| Đổi sản phẩm hoặc lịch | Sản phẩm thay thế có thật tại địa bàn và đúng đặc tính hàng | Thời gian, phạm vi công việc, chi phí nếu có và ảnh hưởng dịch vụ bổ sung |
| Giao qua đối tác | Đối tác xác nhận địa bàn, loại hàng, COD và điểm bàn giao giữa hai bên | Phạm vi dịch vụ đã thay đổi, bằng chứng và đầu mối xử lý ngoại lệ |
| Chuyển địa chỉ | Địa chỉ mới đã được xác minh và đánh giá lại | Ai có quyền yêu cầu, hiệu lực thay đổi và xử lý kiện đã đi |
| Không nhận hoặc hoàn theo quy tắc | Lý do không thực hiện được; tình trạng và bên giữ kiện hiện tại | Quyết định của đúng bên có quyền, công đoạn tiếp theo và chi phí nếu có |

Không được tự ghi địa chỉ của bưu cục vào ô địa chỉ người nhận để vượt kiểm vùng. Cách làm đó che giấu thay đổi dịch vụ, có thể khiến khách hiểu nhầm đã được giao tận nơi và làm sai phạm vi POD.

Với hàng đã vào mạng, đánh giá lại không tạo ra quyền tự ý hoàn. Cần xác định kiện ở đâu, ai đang giữ, ai có quyền quyết định và phương án nào đã được chấp thuận. Nếu chỉ một kiện của vận đơn có điều kiện đặc biệt, không kéo trạng thái của mọi kiện theo mà chưa kiểm phạm vi dịch vụ.

## 7. Ví dụ hoàn chỉnh: địa bàn có lịch giao riêng và thay đổi sau khi nhận hàng

### 7.1. Cấu hình dịch vụ và dữ kiện đầu vào

Mạng học tập có ba vùng. Địa chỉ của ví dụ chỉ dùng mã, không đại diện một địa bàn có thật.

| Vùng | Khả năng trong cấu hình `V18` | Điều kiện cần giữ rõ |
| --- | --- | --- |
| `Z1` | Lấy và giao tiêu chuẩn vào các ngày làm việc; có sản phẩm nhanh theo lịch riêng | Có vùng không đồng nghĩa mọi sản phẩm dùng cùng giờ chốt |
| `Z2` | Lấy theo lịch được xác nhận; giao tiêu chuẩn vào thứ Ba và thứ Sáu; COD tối đa 700.000 đồng/vận đơn | Không có sản phẩm nhanh; mỗi kiện tối đa 10 kg và cạnh dài nhất tối đa 80 cm |
| `Z3` | Không có giao tận nơi do mạng này trực tiếp cung cấp | Chỉ có thể xem xét phương án khác khi được xác minh và chấp thuận |

`V18` có hiệu lực từ đầu ngày `D0`, một thứ Hai trong lịch giả định. Các ngày trong ví dụ không có ngày nghỉ khác. Hai kiện được nhận trước 12:00 ngày `D0` tại nguồn đã xác nhận đủ điều kiện nối chuyến để **lập kế hoạch** vào phiên giao `D1` thứ Ba; hoàn tất giao vẫn phụ thuộc thực hiện và bằng chứng.

Đơn `DH-9501` có vận đơn `VD-9501`, hai kiện cùng giao tới địa chỉ `A-28` đã xác minh thuộc `Z2`:

| Kiện | Khối lượng | Cạnh dài nhất | COD phân bổ đã được chủ hàng chấp thuận |
| --- | ---: | ---: | ---: |
| `K-A` | 2 kg | 40 cm | 350.000 đồng |
| `K-B` | 3 kg | 50 cm | 250.000 đồng |
| Tổng | 5 kg | Không cộng cạnh để kiểm giới hạn từng kiện | 600.000 đồng/vận đơn |

Dịch vụ cho phép giao riêng từng kiện và chỉ thu tiền của phần được nhận. Phí vận chuyển được chủ hàng thanh toán riêng, không nằm trong COD. Một lần giao được ghi khi có lượt thực hiện giao theo quy trình; hủy tuyến hoặc kiện chưa được đưa đi giao không tự tính là khách vắng hoặc từ chối.

### 7.2. Quyết định nhận dịch vụ

Khách ban đầu yêu cầu sản phẩm nhanh. Hồ sơ kiểm khả năng `DEC-01` phải trả lời **không có sản phẩm nhanh tại Z2**, không trả lời “địa chỉ không tồn tại” hoặc “không có bất kỳ dịch vụ nào”. Nhân viên đưa phương án tiêu chuẩn với lịch Z2, COD 600.000 và các điều kiện đã nêu. Chủ hàng chấp thuận; hệ thống ghi `DEC-02`, sản phẩm tiêu chuẩn và phiên bản `V18` cùng địa chỉ được xác minh.

Điểm lấy nhận đúng hai kiện trước giờ chốt, có xác nhận bàn giao. Khi đó mới ghi đã nhận hàng; hai kết quả `DEC-01` và `DEC-02` không tự phát sinh hai vận đơn hoặc hai khoản phải thu.

### 7.3. Diễn biến sau khi nhận hàng

| Mốc | Dữ kiện và bằng chứng | Kết quả đúng phạm vi |
| --- | --- | --- |
| `D0`, thứ Hai | Chấp thuận tiêu chuẩn; nguồn xác nhận nhận đủ K-A, K-B | Hai kiện đã vào mạng; phiên giao dự kiến D1 |
| `D1`, thứ Ba | Điều hành ban hành tạm ngừng tuyến tới A-28 cho cả ngày; điểm phát xác nhận đang giữ hai kiện | Mở ngoại lệ tuyến; không ghi khách vắng, không có lần giao hoàn tất và chưa thu COD |
| `D1` | Điều hành xác nhận phương án phiên D4, thứ Sáu; chủ hàng chấp thuận lịch sửa đổi | Lưu mốc hẹn mới và lý do; không xóa kế hoạch D1 hay ghi rằng D1 vốn không có tuyến |
| `D2`, thứ Tư | Cấu hình V19 hạ giới hạn COD Z2 xuống 500.000 đồng/vận đơn cho yêu cầu mới | Theo chính sách chuyển tiếp của ví dụ, VD-9501 giữ điều kiện đã nhận; yêu cầu mới 600.000 không tự được nhận |
| `D4`, thứ Sáu | Hạn chế đã kết thúc. K-A được giao trong LG-A-01, có POD-A, khách trả 350.000 đồng | K-A đã giao; thực thu 350.000. Chưa được đóng toàn vận đơn |
| `D4` | Kiểm xuất phát phát hiện K-B bị để tại khu chờ sai tuyến; chưa ra giao | K-B còn do điểm phát giữ; mở ngoại lệ nội bộ, không ghi một lần giao thất bại cho khách |
| Sau D4 | Xác nhận kế hoạch phiên tiếp theo D8, thứ Ba; chủ hàng chấp thuận cho K-B | Theo dõi riêng K-B; POD-A và lịch sử K-A giữ nguyên |
| `D8`, thứ Ba | LG-B-01 giao đúng K-B, có POD-B; khách trả 250.000 đồng | Hai kiện đã giao; tổng thực thu khách 600.000 đồng |
| `D8` | Bảng kê tiền của hai khoản thu xác nhận mới nộp tổng 590.000 đồng | Chênh lệch cần xử lý 10.000 đồng; không giảm nghĩa vụ thu của địa chỉ Z2 để làm cân |
| `D9` | Phiếu nộp bổ sung 10.000 đồng được bên nhận tiền xác nhận | Tổng nộp khớp 600.000; việc chuyển trả cho chủ hàng được theo dõi riêng |

Chính sách chuyển tiếp V18–V19 trong ví dụ đã được phê duyệt và chỉ áp dụng cho giới hạn của yêu cầu mới. Đây không phải kết luận rằng mọi thay đổi vùng đều phải giữ nguyên cách phục vụ cũ. Nếu V19 phản ánh một hạn chế làm chuyến hiện tại không thể thực hiện, phải đánh giá ảnh hưởng và xử lý ngoại lệ thực tế, không viện dẫn bản chụp V18 để bỏ qua hạn chế.

### 7.4. Sản phẩm đầu ra: hồ sơ quyết định và bảng kết quả

Hồ sơ tối thiểu cho `VD-9501` gồm:

| Nhóm | Dữ kiện đã đủ để truy lại |
| --- | --- |
| Địa chỉ | A-28, kết quả xác minh thuộc Z2, phiên bản địa chỉ và nguồn xác minh |
| Khả năng | DEC-01 từ chối riêng sản phẩm nhanh; DEC-02 chấp nhận tiêu chuẩn theo V18 |
| Chấp thuận | Điều kiện COD/giao tách, lịch dự kiến và hai lần đổi kế hoạch có căn cứ |
| Hàng | K-A giao D4 theo POD-A; K-B giao D8 theo POD-B; từng nơi giữ trước giao |
| Ngoại lệ | Tạm ngừng tuyến D1; K-B chưa được xuất D4; mỗi hồ sơ có người xử lý |
| Tiền | Hai khoản thu 350.000 và 250.000; bảng kê 590.000; phiếu bổ sung 10.000; chưa tự kết luận đã chuyển chủ hàng |

Bốn điểm phân tích quan trọng:

1. **Tách địa bàn khỏi sản phẩm:** Z2 không có nhanh nhưng có tiêu chuẩn, nên một lời từ chối chính xác vẫn cho phép chọn phương án hợp lệ.
2. **Giữ quyết định nhận và khả năng thực hiện riêng:** V18 giải thích vì sao đã nhận; thông báo D1 giải thích vì sao chưa thể giao. Không dùng cái này xóa cái kia.
3. **Không lấy lịch tuyến làm kết quả kiện:** D4 có tuyến không chứng minh K-B lên xe; D8 có lịch không thay được POD-B.
4. **Tách cấu hình COD khỏi thu/nộp thực tế:** V19 không sửa giao dịch cũ; 10.000 đồng là chênh lệch thu–nộp trong tình huống, không phải phụ phí vùng được tự tạo.

Nhánh ngoại lệ: thiết bị gửi lại sự kiện POD-A do mất kết nối, rồi gửi một bản quét “đến điểm phát” của K-A xảy ra trước lần giao nhưng đến máy chủ sau. Hệ thống nhận đúng định danh sự kiện và phạm vi kiện, không tạo khoản thu 350.000 lần thứ hai; bản quét cũ bổ sung lịch sử, không kéo K-A về trạng thái đang chờ giao. Nếu mã hoặc bằng chứng mâu thuẫn, mở xác minh thay vì tự chọn sự kiện đến sau làm kết luận cuối.

## 8. Bộ tiêu chí nghiệm thu cho quy tắc vùng

| Mã | Tình huống kiểm | Điều kiện đạt |
| --- | --- | --- |
| AC-01 | Địa chỉ rõ, tiêu chuẩn có nhưng nhanh không có | Chặn đúng sản phẩm nhanh; giữ khả năng chọn tiêu chuẩn và lý do |
| AC-02 | Chưa tìm được điểm giao duy nhất | Chờ xác minh, không tự ghi ngoài vùng hoặc cho nhận dịch vụ |
| AC-03 | Điểm nằm sát ranh giới, bằng chứng vị trí chưa đủ | Chỉ kết luận theo quy tắc ranh giới đã phê duyệt hoặc chuyển xử lý thủ công |
| AC-04 | Có lấy hàng nhưng không có giao trong cùng vùng | Đánh giá theo công đoạn, không dùng lại kết quả lấy cho giao |
| AC-05 | Chỉ một kiện vượt giới hạn sản phẩm | Chặn phương án có kiện đó; không âm thầm đổi kích thước, tách vận đơn hoặc dịch vụ |
| AC-06 | Đã có báo giá nhưng đến lúc nhận có hạn chế mới | Đánh giá lại đúng thời điểm; giữ báo giá và căn cứ thay đổi, không coi báo giá là đã nhận kiện |
| AC-07 | Vùng yêu cầu khách đến điểm nhận thay vì tận nơi | Chỉ xác nhận phương án sau khi đúng bên có quyền đồng ý; POD thể hiện đúng điểm thực nhận |
| AC-08 | Tuyến tạm ngừng, hàng đang được lưu giữ | Có danh sách kiện bị ảnh hưởng, bên giữ, phương án và người xử lý; không tạo kết quả giao giả |
| AC-09 | Thay địa chỉ sau khi một kiện của vận đơn đã giao | Xác định phạm vi kiện còn mở; kiểm lại địa chỉ và dịch vụ, không đổi lịch sử POD đã có |
| AC-10 | Máy cầm tay dùng cấu hình vùng lưu tạm đã cũ | Ghi phiên bản đã dùng; không tự chốt thêm cam kết trái giới hạn hiện tại; chuyển đồng bộ/xác minh theo quy trình |
| AC-11 | Đối tác nói phục vụ toàn địa bàn nhưng chưa xác nhận COD | Không nhận một yêu cầu bắt buộc COD chỉ dựa trên khả năng giao hàng |
| AC-12 | Sự kiện gửi lại hoặc bản quét cũ đến muộn | Không nhân số lần giao/thu tiền; giữ lịch sử và xử lý hiệu lực theo bằng chứng |

Các tiêu chí phải được kiểm trên cả kết quả hiển thị cho khách, hồ sơ điều hành và nhật ký hàng/tiền liên quan. Một thông báo trên màn hình đúng nhưng bảng kê hoặc trạng thái kiện vẫn sai chưa phải nghiệm thu đạt.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Gộp “địa chỉ đúng” và “có dịch vụ” | Nhận hàng tới nơi không có tuyến hoặc từ chối địa chỉ chỉ vì dữ liệu tra cứu thiếu | Tách xác minh điểm và quyết định khả năng; lưu lý do từng bước |
| Dùng một cờ có phục vụ cho cả lấy/giao/hoàn | Nhân viên hoặc khách bị điều tới điểm không có đúng công đoạn | Ma trận theo chiều, công đoạn và sản phẩm |
| Mọi địa chỉ cùng tên địa bàn dùng chung cam kết | Vùng chỉ phục vụ một phần bị bán quá phạm vi hoặc áp lịch sai | Quản lý phạm vi chi tiết và quy tắc xác định thành viên; chờ xác minh nếu chưa đủ |
| Tự gán điểm bưu cục khi địa chỉ ngoài vùng | Khách không biết phải tự đi nhận; bằng chứng giao sai phạm vi | Ghi phương án thay thế, xác nhận chức năng điểm và xin đúng chấp thuận |
| Cứ có phụ phí là nhận được | Thu thêm tiền cho phương án mạng vẫn không thực hiện được | Kiểm khả năng trước; cước và chấp thuận dịch vụ là hai điều kiện riêng |
| Thay cấu hình hiện tại rồi dùng nó giải thích mọi quá khứ | Không biết vì sao từng nhận hoặc từ chối; cam kết bị sửa ngầm | Lưu phiên bản và snapshot quyết định; áp chính sách chuyển tiếp có căn cứ |
| Hủy tuyến được tính là giao thất bại do khách | Báo sai số lần giao, tính phí hoặc hoàn sai | Phân biệt ngoại lệ tuyến, không xuất kiện và lượt thực hiện giao |
| Đổi vùng làm tự đóng hàng và tiền | Kiện còn lưu giữ mất người xử lý; COD được ghi thu dù chưa nhận | Theo dõi bằng chứng từng kiện và khoản thu/nộp; quyết định vùng không thay sự kiện thực tế |

## Bài thực hành

Bốn tình huống dưới đây độc lập với ví dụ `VD-9501` và độc lập với nhau. Không cộng số tiền hoặc diễn biến giữa các tình huống.

### Bài 1. Đúng địa chỉ nhưng sai phương án dịch vụ

Địa chỉ `B-12` đã xác minh thuộc vùng `B`. Vùng này có lấy tiêu chuẩn vào thứ Hai và thứ Tư, giao tiêu chuẩn vào thứ Ba và thứ Sáu; không có sản phẩm nhanh. COD được phép tối đa 400.000 đồng/vận đơn. Khách yêu cầu nhanh, lấy thứ Ba, COD 450.000 đồng cho một kiện đáp ứng điều kiện hàng. Không có ngoại lệ đã được duyệt.

Hãy lập bảng nêu từng điều kiện không phù hợp, kết quả được trả cho khách và dữ kiện cần chốt nếu muốn đổi phương án. Không được tự hạ COD hoặc giả định khách đồng ý đổi ngày.

### Bài 2. Tọa độ và địa chỉ cho hai kết quả khác nhau

Điểm khách ghim nằm tại cổng một khu sản xuất trong vùng lấy hàng `C1`; cửa kho cần lấy ở cuối khu, có dữ liệu dẫn tới hai vị trí khả dĩ, một thuộc `C1`, một ngoài vùng. Chưa có xác nhận cửa nhận từ khách. Sản phẩm yêu cầu là lấy tận cửa kho; không có quy tắc cho phép coi giao/nhận tại cổng là tương đương.

Hãy đưa ra trạng thái xử lý hiện tại, bằng chứng phải bổ sung và điều kiện để một phương án lấy tại cổng có thể được chấp thuận. Nêu vì sao không thể tự dùng kết quả “trong C1” của cổng cho cửa kho.

### Bài 3. Thay địa chỉ và xử lý dữ liệu đến muộn

Vận đơn `VD-T3` có `K-1` và `K-2`, COD lần lượt 200.000 và 300.000 đồng. Dịch vụ đã nhận cho phép giao riêng từng kiện. `K-1` đã giao tại địa chỉ cũ, có `POD-1` và khoản thu 200.000 đồng. `K-2` vẫn do điểm phát giữ, chưa giao và chưa thu. Chủ hàng có quyền đổi địa chỉ cho kiện chưa giao, nay yêu cầu chuyển riêng `K-2` sang địa chỉ đã xác minh thuộc vùng ngoài dịch vụ tận nơi. Một điểm nhận có hỗ trợ loại kiện và COD 300.000 ở gần đó nhưng khách chưa chấp thuận đến nhận. Sau đó thiết bị gửi lại đúng sự kiện của `POD-1` do mất mạng.

Hãy lập kết quả từng kiện, quyết định với yêu cầu đổi địa chỉ, phần tiền đã/chưa phát sinh và việc cần làm với bản tin gửi lại. Phân biệt phương án đang đề xuất với một dịch vụ đã được chấp thuận.

### Bài 4. Thiết kế quyết định khi cấu hình lưu tạm đã cũ

Tình huống dùng lịch giả định và không có ngày nghỉ khác. Ngày D0, vận đơn `VD-T4` được nhận theo cấu hình `V30`: giao tận nơi tại vùng `ZR`, cho phép giao riêng từng kiện, `K-R1` COD 120.000 đồng và `K-R2` COD 180.000 đồng. Cả hai kiện đã được điểm phát `H-R` xác nhận nhận giữ; chưa có lần giao và chưa thu tiền.

Từ D1 08:00 đến hết D2 18:00, thông báo `V31` tạm ngừng **giao tận nơi** tại ZR, nhưng lấy hàng tại ZR vẫn hoạt động. Hàng đã nhận phải được mở ngoại lệ và giữ có người xử lý; không tự hoàn. Điểm nhận `PR` có chức năng lưu giữ, xuất đúng người và COD tối đa 400.000 đồng/vận đơn. Đổi sang PR phải có chấp thuận của chủ hàng và người nhận. Phí thay đổi bằng 0 trong bài này.

Máy cầm tay còn lưu V30 và lúc D1 10:00 đề nghị cho giao cả hai kiện vì kết quả cũ là “có phục vụ”. D1 11:00, chủ hàng và người nhận chấp thuận chuyển **riêng K-R2** đến PR; K-R1 tiếp tục do H-R giữ, chờ hết tạm ngừng hoặc chỉ dẫn khác được duyệt. D1 15:00, PR xác nhận nhận giữ K-R2, khách chưa đến nhận và chưa thanh toán. Cùng lúc, bản kết quả kiểm khả năng theo V30 phát sinh D0 mới được tải lên. Không có bằng chứng hay chấp thuận nào khác.

Hãy lập: (a) bảng quyết định tại D1 15:00 cho từng kiện, gồm nơi giữ, phương án đã được duyệt, kết quả giao và COD; (b) ít nhất bốn quy tắc nghiệm thu cho cấu hình cũ, phân biệt lấy/giao, chấp thuận riêng kiện và bản tin muộn; (c) danh sách căn cứ phải lưu để giải thích quyết định mà không sửa lại lịch sử D0. Không suy rằng V31 cấm lấy hàng hoặc rằng PR nhận giữ là khách đã nhận.

<details>
<summary>Đáp án gợi ý bốn bài thực hành</summary>

1. **Bài 1:** Yêu cầu hiện tại không đủ điều kiện nhận, nhưng địa chỉ không nằm ngoài mọi dịch vụ.

   | Điều kiện đang yêu cầu | Kết quả kiểm | Nội dung trả cho khách và cần chốt |
   | --- | --- | --- |
   | Sản phẩm nhanh | Không có tại vùng B | Có thể đề xuất tiêu chuẩn, chưa coi khách đã đồng ý đổi sản phẩm |
   | Lấy thứ Ba | Không thuộc lịch lấy thứ Hai/thứ Tư | Chọn lại ngày lấy trong lịch và xác nhận quy tắc nối chuyến trước khi hứa ngày giao |
   | COD 450.000 đồng/vận đơn | Vượt giới hạn 400.000 đồng | Cần phương án có khả năng COD tương ứng hoặc ngoại lệ được duyệt; hiện chưa có, nên không nhận theo yêu cầu này |

   Không hạ COD trong hồ sơ, tự tách vận đơn hoặc mặc định khách đồng ý để lách điều kiện. Chỉ khi sản phẩm, lịch và phương án COD hợp lệ đều được chốt mới xét xác nhận nhận dịch vụ; lịch giao thứ Ba/thứ Sáu tự nó không bảo đảm một kiện đã được xếp vào phiên nào.

2. **Bài 2:** Chuyển chờ xác minh điểm lấy vì cửa kho chưa được xác định duy nhất. Cần khách xác nhận cửa, hướng tiếp cận và bằng chứng vị trí đủ theo quy tắc vùng. Cổng và cửa kho là hai điểm bàn giao khác nhau trong yêu cầu hiện tại. Lấy tại cổng chỉ là phương án mới sau khi kiểm khả năng thực hiện và bên có quyền chấp thuận thay đổi phạm vi; điểm ghim ở cổng không tự xác nhận cửa kho nằm trong C1.
3. **Bài 3:** K-1 giữ kết quả đã giao và khoản thực thu 200.000; chưa có căn cứ kết luận khoản đó đã nộp hoặc chuyển chủ hàng. K-2 giữ trạng thái chưa giao, COD 300.000 chưa thu, đang do điểm phát giữ. Yêu cầu địa chỉ mới không phù hợp giao tận nơi; điểm nhận là phương án đề xuất cần chấp thuận, chưa phải đã đổi điểm và càng chưa phải đã giao. Lưu yêu cầu thay đổi và phạm vi K-2, giao người xử lý trong khi chờ; không đổi lịch sử POD-1. Bản gửi lại có cùng định danh sự kiện được nhận diện là trùng, không sinh lần giao hoặc khoản thu 200.000 thứ hai.

4. **Bài 4:** Quyết định phải theo phạm vi hiện tại và căn cứ chuyển tiếp, không lấy một bản trả lời cũ làm giấy phép giao lúc đang tạm ngừng.

   | Kiện | Nơi giữ được xác nhận tại D1 15:00 | Phương án có hiệu lực | Kết quả giao cuối | COD |
   | --- | --- | --- | --- | --- |
   | K-R1 | H-R | Chờ hết hạn chế hoặc chỉ dẫn mới được duyệt; chưa đổi sang PR | Chưa giao, chưa có lần giao thực hiện | 120.000 đồng chưa thu |
   | K-R2 | PR, theo xác nhận tiếp nhận D1 15:00 | Nhận tại PR, có chấp thuận riêng kiện D1 11:00 | Mới nhận giữ tại điểm; khách chưa nhận | 180.000 đồng chưa thu |

   Bốn quy tắc nghiệm thu: **(i)** Khi thiết bị dùng V30 trong khoảng hạn chế V31, chặn xác nhận mới trái hạn chế và lưu phiên bản đã dùng để xác minh; không dùng thao tác quét để tạo kết quả giao. **(ii)** Kiểm lấy và giao riêng: vùng vẫn có lấy hàng không chứng minh giao tận nơi hoạt động. **(iii)** Chấp thuận PR chỉ áp dụng K-R2; không tự đổi địa chỉ K-R1 hoặc toàn vận đơn. **(iv)** Kết quả kiểm V30 đến muộn được nối lịch sử D0, không ghi đè quyết định hiện tại, không sinh lần giao hoặc khoản thu. Giới hạn 400.000 tại PR đủ cho yêu cầu 300.000 của vận đơn và phần K-R2 được chuyển, nhưng đáp ứng giới hạn chỉ là một điều kiện, không phải chấp thuận tự động.

   Hồ sơ giữ V30 và quyết định nhận D0, phạm vi/thời gian hạn chế V31, phiên bản và dấu thời gian kiểm trên thiết bị, hai chấp thuận D1 11:00, xác nhận bàn giao K-R2 đến PR, ngoại lệ cùng người xử lý của K-R1 và nhật ký tiếp nhận bản tin muộn. Vì chưa có khoản thực thu nào, tổng COD chưa thu vẫn 300.000; không lập chênh lệch thu–nộp 300.000 từ tiền chưa từng thu, cũng không suy đã chuyển tiền cho chủ hàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một địa chỉ đã chuẩn hóa và có mã bưu chính vẫn có thể chưa đủ điều kiện nhận sản phẩm giao hẹn giờ?
2. Khi nguồn tra cứu vùng không trả kết quả, điều gì phân biệt “chưa xác định” với “ngoài vùng” đã có căn cứ?
3. Một quyết định “phù hợp có điều kiện” còn thiếu điều gì trước khi trở thành phương án dịch vụ đã được chấp thuận?
4. Vì sao phải giữ cả phiên bản cấu hình lúc nhận hàng và hạn chế đang có hiệu lực, thay vì chỉ giữ một trong hai?
5. Điểm nhận có chức năng COD có cho phép đánh dấu kiện đã giao ngay khi quét nhập điểm không? Bằng chứng nào còn thiếu?
6. Nếu một kiện đã giao, vì sao thay đổi vùng hoặc địa chỉ của kiện còn lại không được làm lại kết quả giao và khoản thu của kiện trước?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Chuẩn hóa và mã bưu chính hỗ trợ biểu diễn hoặc tra cứu địa chỉ, không xác nhận rằng đúng sản phẩm có lịch, khả năng tiếp cận, đặc tính hàng phù hợp và dịch vụ bổ sung tại điểm đó. Cần đánh giá công đoạn và sản phẩm hẹn giờ theo cấu hình có hiệu lực, không suy từ tên địa bàn.
2. “Chưa xác định” là thiếu dữ kiện, nguồn lỗi hoặc quy tắc còn mâu thuẫn; cần nêu lý do và người xác minh. “Ngoài vùng” cần điểm đã được xác minh cùng quy tắc đủ để kết luận điểm không thuộc phạm vi của yêu cầu đang xét. Không có kết quả tìm kiếm không phải bằng chứng phủ định.
3. Cần đúng bên có quyền chấp thuận các thay đổi như lịch, điểm nhận, chi phí hoặc phạm vi dịch vụ, và ghi được căn cứ, thời điểm cùng điều kiện cụ thể. Một đề xuất hay báo giá không chứng minh khách đã đồng ý và cũng không chứng minh mạng đã nhận kiện.
4. Bản lúc nhận giải thích vì sao yêu cầu đã được chấp nhận; hạn chế hiện tại quyết định công đoạn nào còn thực hiện được. Giữ cả hai mới xử lý được thay đổi và chính sách chuyển tiếp có căn cứ, không sửa ngầm cam kết cũ và cũng không bỏ qua gián đoạn thực tế.
5. Không. Quét nhập chỉ có thể xác nhận nhận giữ theo quy trình của điểm; còn thiếu việc xuất đúng người và bằng chứng bàn giao cuối cho đúng kiện, cùng giao dịch thanh toán nếu dịch vụ yêu cầu. Quyền thu COD không phải chứng từ cho thấy tiền đã thu, nộp hoặc chuyển chủ hàng.
6. Kết quả trước gắn với kiện, lần giao, POD và giao dịch cụ thể đã xảy ra. Thay đổi phải giới hạn ở phần hàng còn mở và có chấp thuận phù hợp; nếu kéo theo cả vận đơn sẽ làm mất dấu vết hoặc phát sinh khoản thu trùng. Chỉ sửa kết quả cũ theo quy trình điều chỉnh có bằng chứng riêng, không vì đổi vùng đơn thuần.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được điểm yêu cầu gốc, kết quả xác minh và phiên bản địa chỉ đã được chấp thuận.
- [ ] Quyết định vùng ghi rõ công đoạn lấy, giao hoặc hoàn; không dùng khả năng của một công đoạn cho mọi công đoạn.
- [ ] Kiểm đúng sản phẩm, đặc tính từng kiện, phạm vi giới hạn COD và chức năng điểm nhận hoặc đối tác.
- [ ] Phân biệt thiếu dữ kiện, ngoài vùng, thiếu sản phẩm và tạm ngừng bằng lý do có căn cứ kiểm chứng.
- [ ] Hồ sơ quyết định lưu thời điểm, phiên bản vùng/lịch, hạn chế đã xét và người xử lý khi còn điều kiện mở.
- [ ] Thay lịch, đổi địa chỉ hoặc chuyển sang điểm nhận có chấp thuận đúng quyền và đúng tập kiện.
- [ ] Hàng đã nhận có nơi giữ, hồ sơ ngoại lệ và phương án tiếp theo; không tự hoàn hay đóng do đổi vùng.
- [ ] Lịch tuyến, kiểm khả năng và xác nhận nhận giữ không bị dùng làm bằng chứng giao cuối hoặc số lần giao.
- [ ] Kết quả từng kiện chỉ đổi theo bằng chứng đúng phạm vi; bản tin trùng hoặc đến muộn không nhân kết quả, không xóa lịch sử.
- [ ] COD hỗ trợ theo cấu hình, tiền thực thu, tiền nộp và tiền chuyển chủ hàng được đối chiếu riêng bằng giao dịch, bảng kê tương ứng.

## 9. Ghi nhớ khi chốt yêu cầu vùng dịch vụ

Một kết quả kiểm vùng có giá trị khi trả lời đủ: **điểm nào, công đoạn nào, sản phẩm nào, loại kiện và điều kiện gì, ai thực hiện, thời điểm/phiên bản nào, bằng chứng và chấp thuận nào**. “Trong vùng” không phải lời hẹn vô điều kiện; “ngoài vùng” cũng không phải lý do để xóa quyền lợi, trách nhiệm nhận giữ hoặc lịch sử của hàng đã nhận.

Hãy giữ ba trục tách biệt nhưng liên kết: quyết định dịch vụ, thực tế di chuyển/giao nhận từng kiện và dòng tiền thu hộ. Chính những ranh giới đó giúp mô hình tiếp tục giải thích được tình huống giao một phần, đổi địa chỉ, tuyến tạm ngừng, quét trùng hoặc dữ liệu đến sai thứ tự.

## Tài liệu tham khảo

- [UPU — Addressing Solutions](https://www.upu.int/en/postal-solutions/programmes-services/addressing-solutions): tham khảo cách tiếp cận thành phần và mẫu biểu diễn địa chỉ của S42. Chuẩn địa chỉ không phải cam kết vùng phục vụ của ví dụ.
- [DHL Express — Surcharges](https://www.dhl.com/us-en/home/express/products-and-solutions/products-and-services-overview/surcharges.html): đối chiếu ví dụ hãng phân biệt dịch vụ lấy/giao tới địa điểm xa với cấu hình và khoản phụ thu riêng. Trang thuộc thị trường Hoa Kỳ; không dùng để suy giá, vùng hoặc điều kiện tại Việt Nam.
- [DHL — Reliable Shipping for Small Businesses, Vietnam](https://www.dhl.com/vn-en/home/dhl-for-your-business/why-partner-with-us/parcel-and-document-business-shipping-options.html): tham khảo việc danh mục dịch vụ có những lựa chọn bổ sung như giao thứ Bảy hoặc giao vùng xa; không coi chúng là khả năng mặc định cho mọi địa chỉ hoặc mọi sản phẩm.
