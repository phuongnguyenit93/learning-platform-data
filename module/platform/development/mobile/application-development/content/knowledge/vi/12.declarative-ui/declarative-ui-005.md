# Xây dựng view và bố cục bằng SwiftUI

Trong ứng dụng iOS, giao diện hiển thị danh sách phiếu kiểm kê, biểu mẫu nhập dữ liệu, ảnh hiện trường, cảnh báo lỗi và trạng thái đồng bộ. Với cách viết giao diện khai báo, lập trình viên mô tả **giao diện cần trông như thế nào ứng với trạng thái hiện tại**, thay vì tự điều khiển từng bước tạo, chèn, ẩn và cập nhật một cây view thủ công. **SwiftUI** là framework giao diện khai báo của Apple giúp phát triển ứng dụng trên các nền tảng trong hệ sinh thái Apple bằng Swift.

Ví dụ, khi một phiếu chuyển từ trạng thái “Chờ đồng bộ” sang “Đã đồng bộ”, giao diện SwiftUI thường được cập nhật bằng cách thay đổi dữ liệu trạng thái mà View đang quan sát. Framework tính toán lại phần giao diện cần thiết. Tuy vậy, khai báo không có nghĩa là “không cần suy nghĩ về state, vòng đời hay kích thước”: mã giao diện vẫn phải có **identity ổn định, nguồn dữ liệu rõ ràng, bố cục thích ứng và đường xử lý lỗi**.

Bài học thuộc chương **Giao diện khai báo** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module hướng tới thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá lựa chọn đa nền tảng. Trọng tâm bài này là **xây dựng view và bố cục SwiftUI**, dùng một ứng dụng phiếu hiện trường làm ví dụ xuyên suốt; các chủ đề lưu trữ và chạy nền xuất hiện để làm rõ ranh giới giữa giao diện với nghiệp vụ.

> **Lưu ý phiên bản:** các ví dụ nền tảng dùng các API SwiftUI phổ biến trên những bản iOS hiện đại; **NavigationStack, Grid, AnyLayout và ViewThatFits** yêu cầu mức API tương ứng từ iOS 16. Cơ chế **@Observable** dùng hệ thống Observation từ iOS 17; bài giải thích thêm cách dùng **ObservableObject/@StateObject** để hiểu codebase hỗ trợ OS cũ hơn. Cần đối chiếu deployment target, phiên bản Swift/Xcode, SDK và API availability của dự án trước khi sao chép một đoạn ví dụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách **View**, **body**, kết quả khai báo, identity và state phối hợp để tạo giao diện SwiftUI.
2. Tạo thành phần UI tái sử dụng, truyền dữ liệu qua initializer và callback, dùng modifier đúng thứ tự.
3. Chọn **VStack, HStack, ZStack, Spacer, frame, padding, overlay** và alignment phù hợp với nội dung.
4. Tạo giao diện cuộn bằng **ScrollView, LazyVStack, List, Grid/LazyVGrid** và hiểu vấn đề identity của các hàng.
5. Xây bố cục thích ứng với iPhone/iPad, cửa sổ thay đổi kích thước, Dynamic Type, bàn phím và vùng an toàn.
6. Sử dụng **@State, @Binding, @StateObject/@ObservedObject, @Environment** để quản lý state theo đúng chủ sở hữu.
7. Xây dựng biểu mẫu, điều hướng, sheet, alert, trạng thái tải/rỗng/lỗi mà không thực thi side effect khi View dựng lại.
8. Kiểm tra accessibility, localization, trải nghiệm ngoại tuyến, vòng đời và hiệu năng của bố cục.
9. Hoàn thành một màn hình phiếu kiểm kê có bố cục thích ứng và tiêu chí kiểm thử cụ thể.

## 2. Tư duy khai báo: UI là hàm của state

Một mô hình cơ bản:

~~~text
Dữ liệu / state hiện tại
          |
          v
     SwiftUI View
          |
          v
    body mô tả UI
          |
          v
Framework cập nhật biểu diễn giao diện
          |
          v
Người dùng tương tác -> action -> state mới -> UI mới
~~~

Về mặt trực giác, có thể viết **UI = render(state)**. Khi state đổi, SwiftUI quyết định những phần nào cần đánh giá và cập nhật. Không nên hiểu đây là lời hứa framework “vẽ lại mọi pixel” hoặc “mỗi lần state đổi sẽ gọi đúng một lần body”: hệ thống có quyền đánh giá lại View vào những thời điểm khác nhau.

### 2.1. So sánh cách nghĩ

Trong phong cách mệnh lệnh, một luồng có thể gồm:

~~~text
Tạo nhãn "Chờ đồng bộ"
Chèn nhãn vào vùng thông tin
Khi server xác nhận:
  tìm nhãn cũ
  đổi text thành "Đã đồng bộ"
  đổi màu
  ẩn nút Retry
~~~

Với SwiftUI, ta diễn đạt theo trạng thái:

~~~swift
import SwiftUI

enum SyncStatus {
    case pending
    case synced
}

struct SyncStatusView: View {
    let status: SyncStatus

    var body: some View {
        switch status {
        case .pending:
            Label("Chờ đồng bộ", systemImage: "clock")
                .foregroundStyle(.orange)
        case .synced:
            Label("Đã đồng bộ", systemImage: "checkmark.circle")
                .foregroundStyle(.green)
        }
    }
}
~~~

Nơi khác chịu trách nhiệm xác định **status** có thật sự chuyển sang synced hay chưa. View chỉ diễn giải trạng thái đã được cấp. Một UI đẹp không tự chứng minh server đã nhận dữ liệu.

### 2.2. Giá trị View không phải đối tượng sống mãi

Các View SwiftUI thường là **struct** tuân theo protocol **View**. Framework có thể tạo và đánh giá nhiều giá trị View để mô tả giao diện. Đừng gắn dữ liệu nghiệp vụ cần tồn tại lâu dài vào giả định một instance View struct sẽ được giữ mãi.

**body** là phần mô tả, không phải nơi thích hợp để thực hiện một request tạo bản ghi, ghi file hoặc upload ảnh. Việc body được đánh giá lại có thể xảy ra vì state, parent view hoặc environment thay đổi. Side effect quan trọng cần thuộc action, state holder, repository hoặc luồng bất đồng bộ có quản lý lifecycle.

## 3. View đầu tiên: struct, body và composition

Một View SwiftUI tối giản:

~~~swift
import SwiftUI

struct WelcomeView: View {
    var body: some View {
        VStack(spacing: 12) {
            Image(systemName: "doc.text")
                .font(.largeTitle)

            Text("Phiếu hiện trường")
                .font(.title2)
                .fontWeight(.semibold)

            Text("Lưu công việc trên thiết bị và đồng bộ khi có mạng.")
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
        }
        .padding(24)
    }
}
~~~

Các thành phần:

- **struct WelcomeView: View**: định nghĩa một loại View tái sử dụng.
- **var body: some View**: khai báo cây UI do View cung cấp; từ khóa **some** biểu diễn opaque return type.
- **VStack**: xếp phần tử con theo chiều dọc.
- **Image(systemName:)**: dùng SF Symbol theo tên hợp lệ mà hệ thống hỗ trợ.
- **Text**: hiển thị văn bản có thể áp dụng typography, màu và căn dòng.
- **Modifier**: chuỗi lệnh tạo biến thể view bằng những phương thức như font, padding, foregroundStyle.

### 3.1. View nhỏ có tên rõ ràng dễ thay đổi hơn

Thay vì nhét danh sách, header, trạng thái đồng bộ và biểu mẫu vào một body dài hàng trăm dòng, chia thành những thành phần có trách nhiệm:

~~~text
InspectionListScreen
  + SearchHeader
  + SyncSummary
  + InspectionList
      + InspectionRow
          + SyncStatusView
  + CreateInspectionButton
~~~

Một thành phần nên có tên thể hiện **ý nghĩa UI/ nghiệp vụ**, chẳng hạn **InspectionRow**, thay vì tên chỉ mô tả vài pixel như **BlueCardAtTop**. Cách tách này giúp tái sử dụng, preview, viết test và điều chỉnh bố cục trên màn hình rộng.

### 3.2. Truyền dữ liệu từ cha xuống con

~~~swift
import SwiftUI

struct InspectionSummary: Identifiable {
    let id: UUID
    let title: String
    let location: String
    let pendingSync: Bool
}

struct InspectionRow: View {
    let item: InspectionSummary

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: "checklist")
                .font(.title3)
                .foregroundStyle(.tint)

            VStack(alignment: .leading, spacing: 4) {
                Text(item.title)
                    .font(.headline)

                Text(item.location)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)

                if item.pendingSync {
                    Label("Chờ đồng bộ", systemImage: "clock")
                        .font(.caption)
                        .foregroundStyle(.orange)
                }
            }

            Spacer(minLength: 0)
        }
        .padding(.vertical, 6)
    }
}
~~~

Đây là **View trình bày (presentational view)**: nó nhận item và render, không tự tạo repository, không gọi camera và không quyết định kết quả đồng bộ. Nếu dữ liệu của item thay đổi từ bên ngoài, cha cung cấp item mới và UI cập nhật.

### 3.3. @ViewBuilder và nhánh điều kiện

SwiftUI cho phép diễn tả giao diện theo điều kiện bằng **if/switch** trong ViewBuilder:

~~~swift
struct EmptyOrLoadedView: View {
    let hasItems: Bool

    var body: some View {
        if hasItems {
            Label("Đã có phiếu", systemImage: "checkmark.circle")
        } else {
            ContentUnavailableView(
                "Chưa có phiếu",
                systemImage: "tray"
            )
        }
    }
}
~~~

**ContentUnavailableView** là API từ iOS 17. Nếu deployment target cần iOS 16, phải cung cấp giao diện fallback hoặc dùng thành phần tự xây. Điều kiện trong body phải dựa trên state; không đặt thao tác “nếu không có phiếu thì gọi server tạo phiếu” trong nhánh hiển thị.

## 4. Modifier và thứ tự áp dụng

Modifier không đơn giản là thuộc tính được gán trực tiếp vào một View. Về mô hình, nó thường **trả về một View mới** bao bọc hoặc điều chỉnh View trước đó. Thứ tự modifier có thể làm thay đổi vùng nền, vùng chạm, bố cục và accessibility.

### 4.1. Padding trước hay sau background?

~~~swift
Text("Chờ đồng bộ")
    .padding(12)
    .background(.yellow)
~~~

Vùng nền bao gồm phần padding 12 điểm. Trong khi:

~~~swift
Text("Chờ đồng bộ")
    .background(.yellow)
    .padding(12)
~~~

Phần padding nằm ngoài vùng nền màu vàng. Nếu không hiểu thứ tự này, các chip, card và nút có thể trông sai kích thước dù cùng bộ modifier.

### 4.2. Bố cục một nút thao tác

~~~swift
Button(action: saveDraft) {
    Label("Lưu trên thiết bị", systemImage: "square.and.arrow.down")
        .frame(maxWidth: .infinity)
        .padding(.vertical, 12)
}
.buttonStyle(.borderedProminent)
~~~

Giả sử **saveDraft** là closure do parent truyền vào, không phải lời gọi mạng trong body. **frame(maxWidth: .infinity)** đề nghị nội dung sử dụng chiều rộng khả dụng do parent cấp; nó không tự “lấy bằng chiều rộng toàn màn hình” khi parent giới hạn vùng layout.

### 4.3. Trình tự xây một card

~~~swift
struct InspectionCard: View {
    let title: String
    let subtitle: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title)
                .font(.headline)

            Text(subtitle)
                .foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(16)
        .background(
            .regularMaterial,
            in: RoundedRectangle(cornerRadius: 16)
        )
    }
}
~~~

Thứ tự có ý nghĩa: nội dung → mở rộng theo parent → thêm khoảng cách → vẽ nền theo shape. Một View modifier có thể tác động tới cách parent đo vùng hoặc nhận tương tác, do đó nên xây UI từ ít modifier nhất rồi tăng dần theo nhu cầu.

### 4.4. Tránh lạm dụng AnyView

Nếu hai nhánh trong body có kiểu View khác nhau, **@ViewBuilder**, if hoặc switch thường đã xử lý được. **AnyView** có tình huống dùng hợp lệ khi cần xóa kiểu động, nhưng không nên mặc định bọc mọi nhánh vào AnyView để “SwiftUI hiểu”; điều này làm mất một phần thông tin kiểu và có thể khiến việc quản lý identity/hiệu năng khó phân tích hơn.

## 5. Mô hình bố cục: đề xuất kích thước, nhận kích thước và đặt vị trí

Một mô hình suy nghĩ hữu ích của SwiftUI layout:

1. **Parent đề xuất** kích thước mà child có thể sử dụng.
2. **Child quyết định** kích thước phù hợp với đề xuất và nội dung của nó.
3. **Parent đặt** child vào vị trí dựa trên alignment, spacing và policy của container.

Đó là mô hình khái niệm; từng container và modifier có thuật toán đo riêng. **Một View không tự biết toàn bộ màn hình rộng bao nhiêu** nếu nó chỉ được đặt trong một panel hẹp.

### 5.1. Các công cụ thường dùng

| Thành phần/modifier | Mục đích | Dễ nhầm |
|---|---|---|
| **VStack** | Xếp theo chiều dọc | Không phải mọi child luôn có chiều cao bằng nhau |
| **HStack** | Xếp theo chiều ngang | Nội dung chữ dài có thể cần wrap hoặc ưu tiên layout |
| **ZStack** | Xếp chồng các lớp | Không thay thế overlay và quản lý hit testing khi cần |
| **Spacer** | Chiếm không gian linh hoạt trong stack | Không đồng nghĩa fixed padding |
| **padding** | Tạo khoảng cách bên ngoài nội dung theo thứ tự modifier | Thứ tự với background/clip ảnh hưởng kết quả |
| **frame** | Đề xuất/giới hạn kích thước và căn chỉnh | maxWidth infinity còn phụ thuộc parent |
| **alignment** | Quyết định cách sắp vị trí các child | Khác với căn chữ bằng multilineTextAlignment |
| **overlay/background** | Thêm lớp tương đối theo kích thước của View nền | Có thể ảnh hưởng tương tác và safe area |
| **layoutPriority** | Điều chỉnh mức ưu tiên khi thiếu không gian | Không chữa được mọi lỗi text cắt |
| **fixedSize** | Cho phép View dùng kích thước lý tưởng theo trục được chọn | Có thể gây tràn nếu dùng không phù hợp |

### 5.2. Một hàng có chữ dài

~~~swift
struct SummaryHeader: View {
    let title: String
    let count: Int

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(title)
                .font(.title2.weight(.semibold))
                .lineLimit(2)
                .layoutPriority(1)

            Spacer(minLength: 4)

            Text("\(count) phiếu")
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
~~~

**layoutPriority(1)** giúp title được ưu tiên khi parent phân bổ không gian, nhưng không bảo đảm mọi ngôn ngữ sẽ đẹp. Nếu kích cỡ chữ rất lớn, đôi khi cần chuyển bố cục thành VStack hoặc cho nút/nhãn xuống dòng. Nên test với tiếng Việt có chuỗi dài và Dynamic Type.

### 5.3. Tránh đặt kích thước cố định vô cớ

Một lỗi phổ biến:

~~~swift
Text("Mô tả công việc cần hoàn thành")
    .frame(width: 220, height: 30)
~~~

Đặt kích thước như vậy có thể gây cắt hoặc chồng chữ khi người dùng bật Dynamic Type lớn, ngôn ngữ dịch dài hoặc màn hình hẹp. Thường nên để text được giãn theo nội dung, chỉ giới hạn chiều rộng hợp lý và dùng scroll.

Với thành phần cần kích thước cố định như icon hoặc thumbnail, vẫn phải xem ảnh hưởng tới bố cục cha, vùng chạm và accessibility.

## 6. VStack, HStack và ZStack cho bố cục cơ bản

### 6.1. VStack: trình bày thông tin theo thứ tự đọc

~~~swift
struct OfflineNotice: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Label("Chưa có kết nối", systemImage: "wifi.slash")
                .font(.headline)

            Text("Phiếu đã lưu sẽ được gửi khi có mạng.")
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(16)
        .background(.orange.opacity(0.12))
        .clipShape(RoundedRectangle(cornerRadius: 12))
    }
}
~~~

VStack thích hợp với màn hình đọc theo chiều dọc. **alignment: .leading** căn các phần tử con theo mép bắt đầu dòng, tốt hơn mặc định dùng một khoảng trắng cố định để canh lề.

### 6.2. HStack: nhóm nhãn, biểu tượng và hành động

~~~swift
HStack(spacing: 8) {
    Image(systemName: "location")
        .foregroundStyle(.secondary)

    Text("Khu vực A")
        .font(.subheadline)

    Spacer(minLength: 0)

    Button("Chi tiết") {
        // Gửi action lên state holder hoặc điều hướng.
    }
}
~~~

Nếu nội dung dài, đừng giả định HStack luôn chứa vừa tất cả. Có thể dùng lineLimit, ưu tiên layout hoặc thay đổi bố cục theo chiều rộng.

### 6.3. ZStack: nội dung nhiều lớp

~~~swift
ZStack(alignment: .bottomLeading) {
    RoundedRectangle(cornerRadius: 16)
        .fill(.blue.gradient)

    VStack(alignment: .leading) {
        Text("8 phiếu chờ đồng bộ")
            .font(.headline)
            .foregroundStyle(.white)
        Text("Có thể tiếp tục làm việc ngoại tuyến")
            .font(.caption)
            .foregroundStyle(.white.opacity(0.9))
    }
    .padding(16)
}
.frame(height: 120)
~~~

Trong ví dụ này, lớp màu là phần trang trí dưới nội dung. Nếu dùng ZStack cho một overlay tương tác, cần quản lý thứ tự chạm, vùng chạm và VoiceOver để tránh một lớp che người dùng thao tác lớp khác.

### 6.4. Chọn overlay và background khi quan hệ phụ thuộc kích thước

~~~swift
Text("Chờ đồng bộ")
    .padding(10)
    .background(
        RoundedRectangle(cornerRadius: 10)
            .fill(.orange.opacity(0.15))
    )
    .overlay(
        RoundedRectangle(cornerRadius: 10)
            .stroke(.orange, lineWidth: 1)
    )
~~~

**background** và **overlay** tiện khi lớp phụ nên theo kích thước của nội dung chính. **ZStack** thường phù hợp hơn khi các lớp có quan hệ bố cục độc lập và cần cùng tham gia một tổ hợp nhiều thành phần.

## 7. ScrollView, List và các bố cục lười (lazy)

Một màn hình phiếu thực tế có thể có vài chục đến hàng nghìn bản ghi. Không nên dùng một VStack rất lớn cho tất cả nếu dữ liệu dài và mỗi hàng tốn công tạo. SwiftUI cung cấp container cuộn và cơ chế tạo row phù hợp.

### 7.1. ScrollView + LazyVStack

~~~swift
import SwiftUI

struct InspectionScrollScreen: View {
    let items: [InspectionSummary]

    var body: some View {
        ScrollView {
            LazyVStack(spacing: 12) {
                ForEach(items) { item in
                    InspectionRow(item: item)
                        .padding(12)
                        .background(
                            .quaternary,
                            in: RoundedRectangle(cornerRadius: 12)
                        )
                }
            }
            .padding(16)
        }
    }
}
~~~

**ScrollView** cung cấp vùng cuộn. **LazyVStack** chỉ tạo/tính toán các phần tử theo chiến lược lazy khi phù hợp, hữu ích với danh sách dài và UI tùy biến. Tuy nhiên, lazy không có nghĩa mọi dữ liệu đều tự được phân trang hoặc bộ nhớ luôn thấp: nguồn data vẫn có thể đang giữ toàn bộ danh sách.

### 7.2. List khi dữ liệu mang tính danh sách bản địa

~~~swift
struct InspectionListView: View {
    let items: [InspectionSummary]

    var body: some View {
        List(items) { item in
            InspectionRow(item: item)
        }
        .listStyle(.plain)
    }
}
~~~

**List** cung cấp hành vi danh sách quen thuộc của iOS như cuộn, một số interaction và accessibility; có thể phối hợp swipe actions, selection, navigation, tùy API. Nên dùng List khi sản phẩm chủ yếu là danh sách dữ liệu có cấu trúc; dùng ScrollView/LazyVStack khi cần bố cục card hoặc nhiều khu vực tùy biến rõ rệt.

### 7.3. Identity ổn định của ForEach

Một điểm rất quan trọng: **ForEach cần định danh ổn định**. Với model **Identifiable**, mỗi bản ghi có **id** bền vững. Không tạo ID ngẫu nhiên ngay mỗi lần body chạy:

~~~swift
// Không nên: mỗi lần render có thể tạo identity mới.
ForEach(items.indices, id: \.self) { index in
    Text(items[index].title)
}
~~~

Dùng index làm identity có thể gây vấn đề khi mảng thay đổi thứ tự, chèn/xóa item và state con được gắn với vị trí thay vì bản ghi. Mẫu phù hợp khi có ID nghiệp vụ:

~~~swift
ForEach(items) { item in
    InspectionRow(item: item)
}
~~~

Có trường hợp dùng index hợp lệ cho danh sách cố định và không thay đổi; nhưng với phiếu nghiệp vụ có thể lọc, sắp xếp hoặc đồng bộ, **ID ổn định theo bản ghi** là lựa chọn an toàn hơn.

### 7.4. LazyVGrid cho thẻ và thumbnail

~~~swift
struct InspectionGridView: View {
    let items: [InspectionSummary]

    private let columns = [
        GridItem(
            .adaptive(minimum: 160, maximum: 280),
            spacing: 12
        )
    ]

    var body: some View {
        ScrollView {
            LazyVGrid(columns: columns, spacing: 12) {
                ForEach(items) { item in
                    InspectionCard(
                        title: item.title,
                        subtitle: item.location
                    )
                }
            }
            .padding(16)
        }
    }
}
~~~

GridItem.adaptive cho container tính số cột theo chiều rộng khả dụng và giới hạn mà bạn cung cấp. Con số 160/280 là ví dụ, phải kiểm tra thực tế với cỡ chữ, ngôn ngữ và loại dữ liệu.

### 7.5. Grid và LazyVGrid khác nhau

**Grid** (iOS 16+) thuận tiện khi các hàng/cột có quan hệ trình bày bảng tương đối nhỏ, còn **LazyVGrid** thích hợp cho dữ liệu nhiều thẻ có cơ chế lazy. Ví dụ bảng tổng quan nhỏ:

~~~swift
Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 8) {
    GridRow {
        Text("Chờ đồng bộ")
        Text("8")
            .bold()
    }
    GridRow {
        Text("Đã đồng bộ")
        Text("24")
            .bold()
    }
}
~~~

Không dùng Grid cứng hàng trăm cột để thay thế giải pháp dữ liệu/bảng có yêu cầu phân trang phức tạp. Chọn container theo **ngữ nghĩa và quy mô dữ liệu**.

## 8. Bố cục thích ứng: iPhone, iPad và cửa sổ có thể đổi kích thước

Thiết kế native cần hỗ trợ nhiều kích thước và ngữ cảnh: iPhone nhỏ, iPhone ngang, iPad toàn màn hình, iPad Split View/Stage Manager và các cửa sổ macOS khi ứng dụng phù hợp. **Kích thước hiện có của view** thường quan trọng hơn tên thiết bị.

### 8.1. Ba lựa chọn phổ biến

| Công cụ | Khi nên dùng | Giới hạn |
|---|---|---|
| **ViewThatFits** | Thử một bố cục rồi tự chọn biến thể khác khi không vừa kích thước đề xuất | Cần đảm bảo từng candidate có kích thước mong muốn, tránh nội dung bị cắt âm thầm |
| **AnyLayout + HStackLayout/VStackLayout** | Chuyển trục bố cục mà vẫn giữ identity của subviews khi phù hợp | Quyết định điều kiện chuyển phải theo ngữ cảnh giao diện |
| **GeometryReader** | Đọc kích thước một vùng container khi thực sự cần tính toán | Chiếm không gian được parent đề xuất, dễ tạo vòng phụ thuộc layout nếu dùng tùy tiện |
| **horizontalSizeClass** | Quyết định theo loại size class môi trường | Không phải giá trị pixel hay bề rộng chính xác của thành phần |
| **NavigationSplitView** | Điều hướng hai/ba cột theo ngữ cảnh iPad/cửa sổ rộng | Cần thiết kế selection, detail và trạng thái thu gọn |

### 8.2. ViewThatFits: ưu tiên hàng ngang, fallback dọc

~~~swift
struct InspectionActions: View {
    let onSave: () -> Void
    let onShare: () -> Void

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack {
                Button("Lưu trên thiết bị", action: onSave)
                    .buttonStyle(.borderedProminent)

                Button("Chia sẻ", action: onShare)
                    .buttonStyle(.bordered)
            }

            VStack(alignment: .leading) {
                Button("Lưu trên thiết bị", action: onSave)
                    .buttonStyle(.borderedProminent)

                Button("Chia sẻ", action: onShare)
                    .buttonStyle(.bordered)
            }
        }
    }
}
~~~

Khi không đủ không gian ngang cho HStack theo đo lường, ViewThatFits có thể chọn VStack. **Hãy kiểm tra với nội dung dịch dài và Dynamic Type lớn**; một candidate chứa view được cấu hình giãn/tự cắt có thể vẫn được xem là “vừa” trong cách đo, nên lựa chọn candidate và constraints cần có chủ đích.

### 8.3. AnyLayout chuyển chiều xếp

~~~swift
import SwiftUI

struct SummaryAndActions: View {
    let compact: Bool

    var body: some View {
        let layout = compact
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 12))
            : AnyLayout(HStackLayout(alignment: .center, spacing: 20))

        layout {
            Label("Phiếu kiểm kê", systemImage: "checklist")
                .font(.headline)

            Spacer(minLength: 0)

            Button("Tạo phiếu") {
                // Gửi action tạo phiếu lên state holder.
            }
        }
    }
}
~~~

Code minh họa cách thay bố cục; **compact** phải được tính từ không gian hoặc environment thích hợp. Lưu ý dùng **Spacer** trong VStack có thể tạo khoảng hở theo chiều dọc không mong muốn; phiên bản thực cần điều chỉnh nội dung theo từng trục thay vì sao chép y nguyên mà không test.

### 8.4. Đọc width từ GeometryReader đúng phạm vi

~~~swift
struct AdaptiveSummary: View {
    var body: some View {
        GeometryReader { proxy in
            let wide = proxy.size.width >= 600

            if wide {
                HStack(spacing: 16) {
                    OfflineNotice()
                    InspectionCard(
                        title: "Phiếu mới nhất",
                        subtitle: "Đã lưu cục bộ"
                    )
                }
            } else {
                VStack(spacing: 12) {
                    OfflineNotice()
                    InspectionCard(
                        title: "Phiếu mới nhất",
                        subtitle: "Đã lưu cục bộ"
                    )
                }
            }
        }
    }
}
~~~

**GeometryReader** đo vùng được parent đề xuất và thường chiếm không gian ấy. Khi nhúng ví dụ này trong ScrollView, phải xem xét chiều cao/chiều rộng được đề xuất; nếu dùng không cẩn thận, có thể gây bố cục cao quá, thấp quá hoặc khó cuộn. Nếu chỉ cần hai bố cục đơn giản, ViewThatFits hoặc layout container thích ứng có thể rõ ràng hơn.

### 8.5. Đừng hardcode “iPad = hai cột”

Một iPad ở cửa sổ hẹp có thể phù hợp một cột; một iPhone lớn xoay ngang có thể có chiều rộng lớn nhưng chiều cao thấp. Dùng ngưỡng bố cục khi **nội dung thật có thể đọc và tương tác đúng**. Với giao diện nhiều vùng, nên xem xét NavigationSplitView hoặc adaptive layout thay vì dựa vào kiểm tra model thiết bị.

## 9. Typography, hình ảnh, màu và vùng an toàn

### 9.1. Text có semantic typography

Thay vì dùng cỡ chữ cố định cho mọi chỗ:

~~~swift
VStack(alignment: .leading, spacing: 8) {
    Text("Biên bản kiểm tra")
        .font(.title2)
        .fontWeight(.semibold)

    Text("Tình trạng: Chờ đồng bộ")
        .font(.subheadline)
        .foregroundStyle(.secondary)

    Text("Mô tả dài có thể xuống nhiều dòng trên màn hình hẹp.")
        .font(.body)
}
~~~

Các **text styles** như .body, .headline, .title2 phối hợp tốt hơn với Dynamic Type. Với kích cỡ icon hoặc khoảng cách cần scale theo cỡ chữ, có thể xem xét **@ScaledMetric** thay vì dùng số cố định cho mọi cỡ chữ.

**lineLimit(1)** không phải thuốc chữa cho chuỗi dài; nó có thể ẩn thông tin quan trọng của người dùng. Ưu tiên bố cục cho xuống dòng hoặc thêm đường xem đầy đủ nội dung khi cần.

### 9.2. SF Symbols và ảnh nghiệp vụ

SF Symbols phù hợp icon hệ thống được hỗ trợ:

~~~swift
Image(systemName: "camera")
    .font(.title2)
    .accessibilityHidden(true)
~~~

Nếu icon chỉ trang trí cạnh nhãn chữ, có thể ẩn riêng icon khỏi VoiceOver vì văn bản đã thể hiện ý nghĩa. Nếu icon là nút độc lập, phải cung cấp accessible label.

Ảnh tải từ asset hoặc tệp:

~~~swift
Image("inspection_placeholder")
    .resizable()
    .scaledToFill()
    .frame(width: 128, height: 96)
    .clipped()
    .clipShape(RoundedRectangle(cornerRadius: 10))
~~~

Ví dụ giả định asset **inspection_placeholder** có tồn tại trong Asset Catalog. **scaledToFill** có thể cắt một phần ảnh; với ảnh chứng từ cần đọc đủ nội dung, **scaledToFit** hoặc chức năng xem ảnh chi tiết có thể phù hợp hơn. Không nên dùng thumbnail bị crop để khiến người dùng tin đã xem đầy đủ tài liệu gốc.

### 9.3. AsyncImage và giới hạn của nó

~~~swift
AsyncImage(url: imageURL) { phase in
    switch phase {
    case .empty:
        ProgressView()
    case .success(let image):
        image
            .resizable()
            .scaledToFit()
    case .failure:
        Label("Không tải được ảnh", systemImage: "photo")
    @unknown default:
        EmptyView()
    }
}
.frame(maxWidth: .infinity)
~~~

Đoạn này giả định **imageURL** là URL tùy chọn được cấp từ parent. AsyncImage thuận tiện cho tình huống tải ảnh đơn giản, nhưng với sản phẩm cần cache có kiểm soát, authentication, ảnh lớn, tối ưu bộ nhớ hoặc offline-first, nên thiết kế image pipeline/repository phù hợp; không mặc định AsyncImage giải quyết mọi chiến lược cache.

### 9.4. Safe area và thanh thao tác

Trên iPhone, vùng có notch, Dynamic Island, thanh home indicator và bàn phím cần được cân nhắc. Một cách đặt hành động ở cuối màn hình mà không che nội dung:

~~~swift
ScrollView {
    VStack(alignment: .leading, spacing: 16) {
        Text("Chi tiết phiếu")
            .font(.title2)
        Text("Nội dung dài có thể cuộn.")
    }
    .frame(maxWidth: .infinity, alignment: .leading)
    .padding()
}
.safeAreaInset(edge: .bottom, spacing: 0) {
    Button("Lưu trên thiết bị") {
        // Action lưu có chủ đích.
    }
    .buttonStyle(.borderedProminent)
    .frame(maxWidth: .infinity)
    .padding()
    .background(.regularMaterial)
}
~~~

**safeAreaInset** để nội dung cuộn biết có phần thao tác nằm trong vùng an toàn, thay vì che nội dung bằng một overlay không có bù trừ. **ignoresSafeArea()** phù hợp một số background trang trí, nhưng không nên áp vô điều kiện cho form hoặc nút chạm vì có thể đặt nội dung dưới vùng hệ thống.

### 9.5. Dark mode, màu tương phản và theme

Ưu tiên **Color.primary**, **Color.secondary**, các role của system UI và màu token có kiểm thử ở sáng/tối. Không hardcode nền trắng + chữ đen ở mọi nơi. Nếu ứng dụng có thương hiệu, xây theme tập trung, sử dụng assets có biến thể phù hợp và kiểm tra contrast khi có trạng thái disabled, warning hoặc error.

## 10. State trong SwiftUI: ai sở hữu, ai nhận Binding?

SwiftUI tự cập nhật UI tốt khi nguồn state đúng. Nhưng nếu mọi child tự tạo một bản sao state, các màn hình sẽ nhanh chóng không đồng bộ.

### 10.1. @State cho state UI do View sở hữu

~~~swift
struct FilterToggle: View {
    @State private var showPendingOnly = false

    var body: some View {
        Toggle(
            "Chỉ hiện phiếu chờ đồng bộ",
            isOn: $showPendingOnly
        )
    }
}
~~~

Dấu **$showPendingOnly** tạo Binding để Toggle có thể đọc và cập nhật state. Giá trị này thuộc View; khi View identity bị loại hoặc process chết, **@State không phải kho lưu vĩnh viễn**.

### 10.2. @Binding cho child được phép sửa state của parent

~~~swift
struct FilterControl: View {
    @Binding var showPendingOnly: Bool

    var body: some View {
        Toggle(
            "Chỉ hiện phiếu chờ đồng bộ",
            isOn: $showPendingOnly
        )
    }
}

struct InspectionFilterScreen: View {
    @State private var pendingOnly = false

    var body: some View {
        FilterControl(showPendingOnly: $pendingOnly)
    }
}
~~~

Trong ví dụ này, **parent là chủ sở hữu state**, child chỉ có Binding đến một giá trị đã được truyền. Nếu child cần phát thao tác phức tạp hoặc xác thực nghiệp vụ, truyền **callback** có thể tốt hơn việc để child sửa trực tiếp nhiều thuộc tính của một model.

### 10.3. @StateObject và @ObservedObject với ObservableObject

Ở những codebase sử dụng mô hình **ObservableObject**:

- **@StateObject** được dùng khi View sở hữu vòng đời của object quan sát.
- **@ObservedObject** được dùng khi View nhận object do bên khác sở hữu.
- **@EnvironmentObject** đưa object tới cây View qua environment; cần đảm bảo đã inject đúng vì thiếu object có thể dẫn tới lỗi runtime.
- **@Published** thông báo thay đổi thuộc tính trong ObservableObject theo cơ chế Combine/SwiftUI.

Ví dụ:

~~~swift
import SwiftUI
import Combine

@MainActor
final class InspectionFormModel: ObservableObject {
    @Published var title = ""
    @Published var isSaving = false

    func clear() {
        title = ""
    }
}

struct InspectionFormScreen: View {
    @StateObject private var model = InspectionFormModel()

    var body: some View {
        VStack(spacing: 12) {
            TextField("Tiêu đề", text: $model.title)

            Button("Nhập lại") {
                model.clear()
            }
            .disabled(model.isSaving)
        }
        .padding()
    }
}
~~~

Ví dụ trình bày ownership; **isSaving** không đồng nghĩa có thao tác repository thật. Khi một màn hình nhận model từ parent, dùng @ObservedObject hoặc cơ chế Observation phù hợp thay vì tạo object mới trong mỗi lần body được tính.

### 10.4. Observation với @Observable

Trên nền tảng hỗ trợ hệ thống Observation (iOS 17+), có thể dùng **@Observable** cho model:

~~~swift
import Observation

@Observable
final class InspectionEditorState {
    var title = ""
    var selectedTab = 0
}
~~~

Cách quản lý object trong SwiftUI có thể dùng **@State** khi View sở hữu model kiểu @Observable, và **@Bindable** ở nơi cần Binding tới thuộc tính. Đây là mô hình khác với ObservableObject/@Published; không chỉ thay tên annotation mà bỏ qua vấn đề ownership, injection, thread safety và deployment target.

**Nguyên tắc chung:** UI state nhỏ có thể ở View; screen state phức tạp thường ở state holder; dữ liệu đã lưu và kết quả đồng bộ thuộc repository/server. Không lưu cả kho dữ liệu nghiệp vụ trong một @StateObject chỉ vì nó vẫn hiện đúng sau vài lần render.

### 10.5. @Environment để nhận ngữ cảnh

~~~swift
struct ThemeAwareLabel: View {
    @Environment(\.colorScheme) private var colorScheme

    var body: some View {
        Text(
            colorScheme == .dark
                ? "Chế độ tối"
                : "Chế độ sáng"
        )
    }
}
~~~

Environment còn cung cấp locale, layoutDirection, dynamicTypeSize và những dependency/cấu hình phù hợp. Chọn dữ liệu environment theo ý nghĩa, tránh đưa toàn bộ business logic vào mọi View chỉ để giảm số tham số initializer.

## 11. Biểu mẫu, nhập liệu, FocusState và validation

Màn hình phiếu kiểm kê thường có tiêu đề, mô tả, số lượng, ngày kiểm tra và ảnh. SwiftUI có **Form**, TextField, TextEditor, Picker, Toggle, DatePicker và các control khác.

### 11.1. Một form thực tế

~~~swift
import SwiftUI

struct DraftForm: View {
    @State private var title = ""
    @State private var notes = ""
    @State private var isUrgent = false
    @State private var date = Date()

    @FocusState private var titleFocused: Bool

    private var canSave: Bool {
        !title.trimmingCharacters(
            in: .whitespacesAndNewlines
        ).isEmpty
    }

    var body: some View {
        Form {
            Section("Thông tin phiếu") {
                TextField("Tiêu đề", text: $title)
                    .textInputAutocapitalization(.sentences)
                    .focused($titleFocused)

                DatePicker(
                    "Ngày kiểm tra",
                    selection: $date,
                    displayedComponents: .date
                )

                Toggle("Cần ưu tiên xử lý", isOn: $isUrgent)
            }

            Section("Ghi chú") {
                TextEditor(text: $notes)
                    .frame(minHeight: 120)
            }

            Section {
                Button("Lưu trên thiết bị") {
                    // Gửi title, notes, date, isUrgent
                    // tới state holder/repository, không báo thành công sớm.
                }
                .disabled(!canSave)
            }
        }
        .navigationTitle("Tạo phiếu")
        .toolbar {
            ToolbarItemGroup(placement: .keyboard) {
                Spacer()
                Button("Xong") {
                    titleFocused = false
                }
            }
        }
    }
}
~~~

Đây là ví dụ state trong View để minh họa control và Binding. Với phiếu cần khôi phục sau process death, nội dung phải được đưa vào state holder/autosave hoặc repository theo chính sách. Một biểu mẫu “đang hiển thị đúng” sau đổi tab không chứng minh đã được lưu bền vững.

### 11.2. Validation không chỉ nằm ở .disabled

**.disabled(!canSave)** là tín hiệu UI hữu ích nhưng không phải bảo vệ nghiệp vụ. Trước khi ghi dữ liệu hoặc gửi API, state holder/repository phải kiểm tra lại input. Ví dụ quy tắc “tiêu đề không rỗng, tối đa 120 ký tự” cần được áp dụng nhất quán cho đường import, deep link, dữ liệu phục hồi và API, không chỉ nút trên màn hình.

Hiển thị lỗi có ý nghĩa:

- Nêu rõ trường nào không hợp lệ và cách sửa.
- Không xóa các trường người dùng đã nhập khi lưu thất bại.
- Đưa focus tới trường cần xử lý khi phù hợp.
- Với lỗi quyền/dung lượng/mạng, tách khỏi lỗi nhập liệu.
- Đối với lưu cục bộ, chỉ hiển thị **Đã lưu trên thiết bị** sau khi commit thành công.

### 11.3. Keyboard và nội dung bị che

Khi bàn phím xuất hiện, vùng hiển thị thay đổi. Form/ScrollView thường hỗ trợ tốt hơn một VStack cố định, nhưng vẫn cần test nút cuối, focus, safe area và cỡ chữ lớn. **@FocusState** giúp điều khiển focus có chủ đích; không nên tự bật/tắt bàn phím trong body mỗi lần View được đánh giá.

## 12. Điều hướng và trình bày modal

Điều hướng là một phần của giao diện khai báo. SwiftUI có **NavigationStack**, **NavigationLink**, **navigationDestination**, **sheet**, **fullScreenCover**, **alert** và các cơ chế khác.

### 12.1. NavigationStack với ID nghiệp vụ

~~~swift
import SwiftUI

struct InspectionNavigationScreen: View {
    let items: [InspectionSummary]

    var body: some View {
        NavigationStack {
            List(items) { item in
                NavigationLink(value: item.id) {
                    InspectionRow(item: item)
                }
            }
            .navigationTitle("Phiếu kiểm kê")
            .navigationDestination(for: UUID.self) { id in
                InspectionDetailPlaceholder(inspectionID: id)
            }
        }
    }
}

struct InspectionDetailPlaceholder: View {
    let inspectionID: UUID

    var body: some View {
        Text("Chi tiết phiếu: \(inspectionID.uuidString)")
            .padding()
    }
}
~~~

Ở ứng dụng thật, detail view nên dùng **inspectionID** để đọc dữ liệu từ repository và kiểm tra quyền, không dùng một bản sao model không cập nhật. Nếu phiếu bị xóa hoặc thuộc tài khoản khác, cần có trạng thái lỗi/fallback thay vì crash.

### 12.2. NavigationPath và khôi phục route

NavigationStack có thể điều khiển bằng path khi cần điều hướng programmatic. Mỗi route nên có identity rõ và dữ liệu nhỏ, có thể tuần tự hóa khi sản phẩm cần khôi phục. Không đặt toàn bộ bitmap, token hoặc hàng trăm model vào navigation path. Khi process chết, UI mới phải có đường dựng lại từ route/ID và kho bền vững; path trong RAM không phải dữ liệu đã lưu.

### 12.3. Sheet với state rõ ràng

~~~swift
struct NewInspectionButton: View {
    @State private var showingForm = false

    var body: some View {
        Button("Tạo phiếu") {
            showingForm = true
        }
        .sheet(isPresented: $showingForm) {
            NavigationStack {
                DraftForm()
            }
        }
    }
}
~~~

Trong luồng thật, sheet được đóng sau khi action lưu thành công hoặc người dùng chủ động bỏ; nên xử lý nháp chưa lưu trước khi dismiss. Không hiển thị một sheet mới liên tục từ body do state cũ không được reset đúng.

### 12.4. Alert khác trạng thái lỗi lâu dài

Một alert phù hợp thông báo ngắn, hành động nguy hiểm hoặc xác nhận; lỗi mạng kéo dài có thể tốt hơn khi hiển thị inline cùng nút Retry. Không để một chuỗi toast “Đã đồng bộ” xuất hiện khi server chưa xác nhận chỉ vì nút gửi đã được nhấn.

## 13. Xử lý bất đồng bộ: tải, rỗng, lỗi và hủy

UI khai báo không tự quản lý tải mạng hoặc database. View nên render các **trạng thái rõ ràng** do state holder/repository cấp, tránh lẫn lộn loading, empty, failed và offline.

### 13.1. Mô hình trạng thái màn hình

~~~swift
enum InspectionLoadState {
    case idle
    case loading
    case loaded([InspectionSummary])
    case failed(message: String)
}
~~~

Một View render:

~~~swift
struct InspectionContent: View {
    let state: InspectionLoadState
    let onRetry: () -> Void

    var body: some View {
        switch state {
        case .idle, .loading:
            ProgressView("Đang tải phiếu")

        case .loaded(let items):
            if items.isEmpty {
                VStack(spacing: 8) {
                    Image(systemName: "tray")
                        .font(.largeTitle)
                    Text("Chưa có phiếu nào")
                        .font(.headline)
                    Text("Tạo phiếu mới để bắt đầu.")
                        .foregroundStyle(.secondary)
                }
            } else {
                InspectionListView(items: items)
            }

        case .failed(let message):
            VStack(spacing: 12) {
                Text(message)
                    .foregroundStyle(.secondary)

                Button("Thử lại", action: onRetry)
                    .buttonStyle(.bordered)
            }
        }
    }
}
~~~

Trạng thái **loaded([])** khác với **failed**. Khi offline, ứng dụng có thể vẫn có dữ liệu cục bộ hợp lệ; thiết kế tốt nên thể hiện “đang xem dữ liệu đã lưu” thay vì coi mọi lỗi mạng là “không có phiếu”.

### 13.2. .task dùng đúng nơi

SwiftUI hỗ trợ modifier **.task** để chạy công việc bất đồng bộ gắn với vòng đời View. Ví dụ:

~~~swift
struct InspectionDataScreen: View {
    @State private var state: InspectionLoadState = .idle

    var body: some View {
        InspectionContent(
            state: state,
            onRetry: { Task { await load() } }
        )
        .task {
            await load()
        }
    }

    @MainActor
    private func load() async {
        state = .loading
        // Ví dụ minh họa: thay bằng repository thật.
        state = .loaded([])
    }
}
~~~

Trong sản phẩm thực, cần tránh cùng lúc chạy nhiều request trùng khi View xuất hiện lại, người dùng nhấn Retry hoặc scene active. Có thể đặt logic dedupe/cache trong state holder/repository. **.task có cơ chế hủy theo lifecycle**, nhưng coroutine tác vụ mạng/database cần hợp tác với cancellation và vẫn phải xử lý kết quả đến muộn phù hợp.

### 13.3. .task(id:) và điều kiện thay đổi

Khi dữ liệu cần tải phụ thuộc một ID, **.task(id: id)** có thể gắn việc tải với identity đầu vào. Khi ID đổi, task cũ có thể bị hủy và task mới bắt đầu. Tuy nhiên, không được tạo bản ghi mới hoặc upload chỉ vì ID/route đổi; chỉ dùng cho hành vi **đọc/refresh có thể lặp an toàn**. Với side effect như Save/Delete, sử dụng action explicit và cơ chế idempotency.

### 13.4. Tránh side effect bên trong body

Anti-pattern:

~~~swift
var body: some View {
    // Không đặt lệnh có tác dụng nghiệp vụ ở đây:
    // repository.createInspection()
    Text("Danh sách phiếu")
}
~~~

Body có thể được đánh giá nhiều lần. Điều gì diễn ra một lần theo **ý định của người dùng** phải được nối với callback Button, state holder hoặc use case, không gắn với việc SwiftUI cần render lại.

## 14. Ranh giới UI, vòng đời và lưu trữ ngoại tuyến

Với ứng dụng di động thực tế, layout không thể tách hoàn toàn khỏi lifecycle. Khi người dùng chuyển app, xoay cửa sổ hoặc iOS thu hồi process, mã UI có thể được tạo lại. Bố cục phải có đường phục hồi đúng.

### 14.1. Chia trách nhiệm

~~~mermaid
flowchart LR
    A["SwiftUI View: render + action"] --> B["State holder / ViewModel"]
    B --> C["Repository"]
    C --> D["Kho bền vững: draft, outbox, tệp"]
    C --> E["API / server"]
    D --> B
    E --> C
    B --> A
~~~

Đây là mô hình tham khảo, không buộc mọi dự án phải có tên class ViewModel. Với màn hình nhỏ, View có thể sở hữu state UI đơn giản; với nghiệp vụ lưu phiếu, cần một tầng dữ liệu đáng tin cậy.

### 14.2. Trạng thái hiển thị của phiếu

~~~text
CHƯA LƯU             : Dữ liệu mới chỉ ở UI / nháp chưa commit.
ĐANG LƯU CỤC BỘ      : Repository đang ghi.
ĐÃ LƯU TRÊN THIẾT BỊ : Commit bền vững thành công.
CHỜ ĐỒNG BỘ          : Có outbox pending.
ĐANG ĐỒNG BỘ         : Công việc đang được xử lý, có thể bị gián đoạn.
ĐÃ ĐỒNG BỘ           : Server đã xác nhận theo hợp đồng.
CẦN XỬ LÝ            : Lỗi không thể tự retry hoặc có conflict.
~~~

UI không được tự suy rằng “đã đồng bộ” khi thấy mạng trở lại. Phải dựa vào trạng thái từ repository và xác nhận đáng tin cậy của server.

### 14.3. State nhỏ và dữ liệu bền vững

- **@State/@Binding**: ví dụ chip đang chọn, menu tạm thời, focus.
- **@SceneStorage**: có thể giữ route/ID/tab nhỏ theo scene theo cơ chế khôi phục best-effort.
- **@AppStorage/UserDefaults**: cài đặt nhỏ, không nhạy cảm.
- **Repository + DB/file**: bản nháp/ảnh/outbox đã xác nhận.
- **Keychain**: credential, token và dữ liệu bí mật phù hợp.
- **Background URLSession/BGTaskScheduler**: xử lý những công việc nền được OS cho phép, không phải nơi lưu state giao diện.

Không nên dồn toàn bộ dữ liệu vào @StateObject để “sống qua xoay màn hình”. Object trong RAM không bảo đảm tồn tại sau process death; dữ liệu đã lưu cần nằm ở kho bền vững và có đường nhập/đọc lại.

### 14.4. Chuỗi sự kiện an toàn khi nhấn Lưu

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant V as SwiftUI View
    participant M as State holder
    participant R as Repository
    participant DB as Database
    U->>V: Nhấn "Lưu trên thiết bị"
    V->>M: saveDraft(input)
    M->>V: isSaving = true
    M->>R: commit(draft + outbox)
    R->>DB: Giao dịch bền vững
    DB-->>R: Commit thành công
    R-->>M: savedLocally
    M-->>V: UI state = "Chờ đồng bộ"
    V-->>U: Hiển thị đã lưu cục bộ
    Note over V: UI có thể được dựng lại sau đó
    V->>M: Quan sát state từ repository
~~~

Nếu DB báo hết dung lượng hoặc lỗi permission, UI phải báo **không lưu được** và giữ dữ liệu nhập thích hợp. Không gọi tác vụ save lại chỉ vì SwiftUI render thêm một lần. Khi sync retry, dùng ID thao tác ổn định và giải pháp idempotent để tránh tạo phiếu trùng.

## 15. Accessibility, localization và tính dễ dùng

Bố cục thích ứng không chỉ là “vừa màn hình”. Cần kiểm tra người dùng sử dụng VoiceOver, Dynamic Type, ngôn ngữ khác, điều hướng bằng bàn phím/switch và trạng thái hệ thống sáng/tối.

### 15.1. Accessibility semantics

~~~swift
Button {
    // Mở camera theo action hợp lệ.
} label: {
    Image(systemName: "camera")
        .font(.title2)
        .frame(minWidth: 44, minHeight: 44)
}
.accessibilityLabel("Chụp ảnh biên bản")
.accessibilityHint("Mở máy ảnh để thêm ảnh hiện trường")
~~~

Khi một biểu tượng có chức năng độc lập, label cần diễn tả hành động. Với biểu tượng chỉ mang tính trang trí cạnh chữ tương đương, có thể ẩn khỏi accessibility để tránh VoiceOver đọc lặp.

Mốc vùng chạm **khoảng 44 × 44 điểm** là nguyên tắc thiết kế thường dùng trong hệ sinh thái Apple; cần xem ngữ cảnh và hướng dẫn giao diện hiện hành. Một hình vẽ lớn không đảm bảo vùng chạm lớn nếu contentShape/interaction không được cấu hình tương ứng.

### 15.2. Gom thông tin của một card đúng cách

Một hàng có tiêu đề, địa điểm, trạng thái đồng bộ có thể được VoiceOver đọc thành các phần tử rời hoặc một nhóm tùy thiết kế. Nếu cần gộp:

~~~swift
InspectionRow(item: item)
    .accessibilityElement(children: .combine)
~~~

Cần đánh giá khả năng tương tác của từng button trong row: gộp toàn bộ có thể khiến hành động con khó truy cập. Không áp một modifier accessibility cho cả danh sách mà không thử điều hướng thật.

### 15.3. Localization thay đổi kích thước layout

Với dự án đa ngôn ngữ, dùng tài nguyên bản địa hóa:

~~~swift
Text("inspection_list_title")
    .font(.title2)
~~~

Ví dụ này giả định key **inspection_list_title** được định nghĩa trong tài nguyên bản địa hóa (String Catalog hoặc Localizable.strings phù hợp). Không viết toàn bộ text thành chuỗi hardcode nếu ứng dụng phải dịch. Khi dùng **Text(verbatim:)**, text được xem là nội dung đúng nguyên văn, không phải key dịch; chỉ dùng khi thực sự mong muốn.

Khi dịch, hãy kiểm tra:

- Chuỗi tiếng Việt/tiếng Anh có độ dài khác nhau.
- Ngôn ngữ RTL có hướng bố cục và icon phù hợp.
- Định dạng ngày/số/đơn vị theo locale, không chỉ dịch nhãn.
- Cỡ chữ Dynamic Type lớn có thể tạo nhiều dòng hơn.
- Các UI state như lỗi, rỗng, đang tải, quyền bị từ chối đều có bản dịch.

### 15.4. Dynamic Type, màu và giảm chuyển động

- Dùng text style semantic và cho nội dung xuống dòng phù hợp.
- Không chỉ dựa vào **màu** để diễn đạt trạng thái (nên có text/icon).
- Kiểm tra độ tương phản trên light/dark và Increase Contrast.
- Tôn trọng Reduce Motion đối với animation không cần thiết.
- Với VoiceOver, thông báo đồng bộ không nên đọc liên tục mỗi khi UI render lại; thông báo accessibility cần có chủ đích và tránh gây phiền.

## 16. Hiệu năng và khả năng bảo trì của cây View

SwiftUI có thể cập nhật giao diện hiệu quả khi cây View có state và identity hợp lý, nhưng không có nghĩa mọi layout tùy tiện đều rẻ.

### 16.1. Tách View theo trách nhiệm, không tách máy móc

Một body lớn có nhiều nhánh có thể khó đọc. Tách các thành phần có tên phản ánh nghiệp vụ giúp kiểm soát dependency. Nhưng cũng không cần tạo một struct riêng cho mọi Text hoặc Spacer. Quy tắc thực dụng:

- Tách thành phần được lặp lại hoặc có hợp đồng đầu vào/đầu ra rõ.
- Tách vùng UI có thể preview/test riêng.
- Giữ View chỉ biết dữ liệu cần trình bày, không kéo cả repository xuống mỗi row.
- Với state phức tạp, có một state holder chịu trách nhiệm thống nhất.
- Tránh một View con tự gọi mạng vì không biết dữ liệu đã có ở parent.

### 16.2. Những nguyên nhân gây UI giật hoặc sai

| Dấu hiệu | Nguyên nhân khả dĩ | Cách điều tra |
|---|---|---|
| Danh sách nhảy vị trí khi cập nhật | ID item không ổn định, sắp xếp lại không kiểm soát | Kiểm tra Identifiable/ForEach, data diff |
| Cuộn danh sách dài bị lag | Row tốn CPU, ảnh nguyên độ phân giải, hiệu ứng phức tạp | Lazy container, thumbnail, Instruments |
| Nhấn Save tạo hai bản ghi | Side effect gắn với body/.task hoặc nhiều nút active | Trace action ID, repository idempotency |
| Text bị cắt ở cỡ lớn | Frame cố định, lineLimit quá chặt | Test Dynamic Type, cho wrap/scroll |
| Layout tràn khi iPad thu nhỏ cửa sổ | Quyết định theo loại thiết bị thay vì width khả dụng | Kiểm tra size class/GeometryReader/adaptive |
| Modal lặp khi quay lại màn hình | State hiển thị chưa reset, sự kiện cũ phát lại | Tách one-off event và screen state |
| Hình ảnh tải lại liên tục | URL/identity không ổn định, cache không có chiến lược | Kiểm tra image pipeline và vòng đời View |
| Màu trạng thái không rõ dark mode | Hardcode foreground/background | Theme tokens, kiểm tra contrast |

### 16.3. Tránh xử lý nặng trong body

Không giải mã ảnh lớn, truy vấn DB đồng bộ, làm phép lọc hàng chục nghìn record không cache hoặc gọi format phức tạp trong mỗi row nếu điều đó gây chậm. Hãy tạo dữ liệu trình bày trong state holder phù hợp hoặc dùng cơ chế memoization hợp lý, đồng thời **đo trước và sau bằng Instruments/Profiler** chứ không tối ưu theo cảm giác.

Với tác vụ bất đồng bộ, cần đảm bảo thay đổi UI state đúng ngữ cảnh concurrency, đặc biệt khi dùng Swift Concurrency và các loại model thuộc MainActor. Tránh cập nhật state UI từ background thread một cách không có chủ đích.

### 16.4. View identity là một phần của đúng đắn

Nếu dùng **.id(UUID())** mỗi lần body được đánh giá để “ép SwiftUI refresh”, có thể làm mất state con, tạo lại task và gây animation lạ. Chỉ dùng **.id(...)** khi bạn thật sự muốn thay đổi identity của một phần UI theo một khóa có ý nghĩa và đã đánh giá hệ quả.

## 17. Preview, kiểm thử và chẩn đoán bố cục

### 17.1. Preview hỗ trợ phát triển nhanh

Có thể preview các View nhỏ với dữ liệu giả định. Dùng **PreviewProvider** là một cách rộng rãi:

~~~swift
struct InspectionRow_Previews: PreviewProvider {
    static var previews: some View {
        InspectionRow(
            item: InspectionSummary(
                id: UUID(uuidString: "11111111-1111-1111-1111-111111111111")
                    ?? UUID(),
                title: "Kiểm tra đồng hồ điện",
                location: "Khu A",
                pendingSync: true
            )
        )
        .padding()
    }
}
~~~

Trong ví dụ preview này, UUID literal đã định dạng hợp lệ để dữ liệu mẫu có identity ổn định; nhánh dự phòng tránh force unwrap khi chuỗi thay đổi sai định dạng. Với Xcode hiện đại, macro **#Preview** là lựa chọn khác; hỗ trợ macro/compiler tùy phiên bản công cụ, không mặc định mọi dự án đều dùng được.

Preview hữu ích nhưng không thay kiểm thử trên simulator/thiết bị. Một View có thể trông đẹp trong preview mà lỗi khi bàn phím xuất hiện, Dynamic Type lớn hoặc window thay đổi.

### 17.2. Ma trận kiểm thử giao diện

| Cấu hình | Nội dung test | Kỳ vọng |
|---|---|---|
| iPhone vùng hẹp, light mode | Danh sách, tạo phiếu, nút Lưu | Không tràn ngang, vùng chạm phù hợp |
| iPhone chữ lớn | Form nhập tiêu đề dài, lỗi validation | Nội dung xuống dòng/cuộn được; nút không bị che |
| iPhone landscape | Detail nhiều text, keyboard | Không phụ thuộc chiều cao cố định |
| iPad cửa sổ rộng | Danh sách/chi tiết song song nếu thiết kế | Khoảng cách và chọn phiếu hợp lý |
| iPad thu nhỏ cửa sổ | Chuyển từ layout rộng sang hẹp | Không mất state/route hoặc cắt nội dung |
| Tiếng Việt/tiếng Anh | Chuỗi dài, số đếm, trạng thái đồng bộ | Nhãn dịch đúng, không bị cắt |
| Dark mode/Increase Contrast | Card, text, icon, lỗi | Đủ tương phản; không dựa độc nhất vào màu |
| VoiceOver | Điều hướng row, nút Save, camera | Label/hint đủ nghĩa, thứ tự focus hợp lý |
| Mạng offline | Lưu nháp, xem dữ liệu cache | Phân biệt lưu cục bộ và đồng bộ |
| Scene/process khôi phục | Đang nhập rồi app bị gián đoạn | UI dựng lại từ state/persistence theo cam kết |
| Camera/quyền bị từ chối | Thêm ảnh nhưng không cấp quyền | Có đường giải thích, không mất nội dung |
| Ảnh dung lượng lớn | Danh sách thumbnail/chi tiết | Không decode tất cả ảnh gốc vào row |

### 17.3. Kiểm thử luồng nghiệp vụ thay vì chỉ snapshot

Một ảnh chụp màn hình chỉ chứng minh giao diện tại một thời điểm. Với nút **Lưu trên thiết bị**:

~~~text
Given: Biểu mẫu hợp lệ, chưa có Internet.
When: Người dùng nhấn Lưu.
Then: Repository ghi phiếu thành công.
 And: UI hiển thị "Đã lưu trên thiết bị" hoặc "Chờ đồng bộ".
 And: Khởi động lại app vẫn đọc được phiếu.
 And: Không có server confirmation thì không hiển thị "Đã đồng bộ".
~~~

Khi repository báo lỗi hết dung lượng, UI phải phản hồi lỗi thay vì vẫn báo thành công. Test nên đối chiếu dữ liệu thực hoặc fake repository ghi lại transaction, không chỉ tìm text ở màn hình.

### 17.4. Công cụ đo và chẩn đoán

- **Xcode Previews:** kiểm tra nhanh nhiều state và kích thước.
- **Simulator và thiết bị thật:** đo bố cục thực, bàn phím, VoiceOver, chuyển light/dark, rotation và scene lifecycle.
- **Accessibility Inspector:** kiểm tra nhãn, trait, thứ tự điều hướng và vấn đề truy cập.
- **Instruments:** điều tra hiệu năng, memory, time profiler và chi phí ảnh theo khả năng công cụ.
- **XCTest/XCUITest:** test logic, UI action, navigation và hành vi theo workflow.
- **Logs và telemetry phù hợp:** ghi trạng thái kỹ thuật cần thiết, tránh đưa nội dung phiếu hoặc token nhạy cảm vào log.

Không coi preview render thành công là bằng chứng code hỗ trợ mọi OS/deployment target. Cần build và chạy những đường có điều kiện API trên các phiên bản sản phẩm cam kết hỗ trợ.

## 18. Bài tập thực hành: xây màn hình phiếu kiểm kê bằng SwiftUI

### 18.1. Đề bài

Xây ứng dụng mẫu **FieldNotes** cho kỹ thuật viên kiểm tra thiết bị. Người dùng có thể:

- Xem danh sách phiếu gồm **tiêu đề**, **địa điểm** và **trạng thái đồng bộ**.
- Tìm phiếu theo tiêu đề.
- Tạo phiếu mới qua một form đơn giản.
- Lưu trên thiết bị khi ngoại tuyến; UI phải phân biệt **Đã lưu cục bộ** và **Đã đồng bộ**.
- Xem màn hình trống khi chưa có phiếu, trạng thái đang tải và lỗi nếu repository thất bại.
- Sử dụng ứng dụng trên iPhone hẹp và iPad/cửa sổ rộng.
- Tăng cỡ chữ và dùng VoiceOver.

**Giả định bài tập:** iOS deployment target là iOS 16 trở lên; trường tiêu đề bắt buộc và tối đa 120 ký tự; số lượng phiếu demo là bốn; ứng dụng hiển thị song song danh sách và chi tiết khi container đủ rộng theo ngưỡng thiết kế do nhóm chọn. Đây là dữ kiện thực hành, không phải hướng dẫn chọn phiên bản iOS hiện hành khi phát hành.

### 18.2. Dữ liệu mẫu

~~~text
ID 1: "Kiểm tra đồng hồ điện" | "Khu A" | pending
ID 2: "Khảo sát hệ thống nước" | "Khu B" | synced
ID 3: "Thay bộ lọc" | "Khu C" | pending
ID 4: "Ghi nhận nhiệt độ" | "Khu D" | synced
~~~

Có thể dùng UUID cố định hoặc ID từ repository; mỗi phiếu phải có **identity ổn định** kể cả khi danh sách được lọc hoặc sắp xếp.

### 18.3. Yêu cầu thực hiện

1. Viết **InspectionSummary** và **InspectionRow** tái sử dụng, có trạng thái đồng bộ được trình bày bằng cả text và icon/màu.
2. Xây danh sách bằng **List** hoặc **ScrollView + LazyVStack** và giải thích lý do chọn.
3. Tạo tìm kiếm bằng **@State** trong màn hình hoặc state holder, lọc dữ liệu theo tiêu đề nhưng không làm mất identity.
4. Tạo **DraftForm** với TextField, TextEditor, nút Lưu và validation.
5. Thiết kế biến thể bố cục khi container hẹp/rộng; ưu tiên cách đo theo vùng đang có hơn là chỉ kiểm tra model iPad.
6. Tạo UI cho **loading**, **empty**, **loaded**, **error**, **offline pending**.
7. Chỉ cho phép hiển thị **Đã lưu** sau commit repository; thêm xử lý lỗi ghi.
8. Bổ sung accessibility label cho nút chỉ có icon và kiểm thử Dynamic Type lớn.
9. Lập ma trận ít nhất sáu test bao phủ layout, locale, offline và state restoration.
10. Viết giải thích ngắn: phần nào thuộc View, phần nào thuộc state holder, phần nào phải nằm trong kho dữ liệu bền vững?

### 18.4. Một bộ khung tối giản

~~~swift
import SwiftUI

struct FieldNotesListScreen: View {
    let items: [InspectionSummary]
    let onCreate: () -> Void

    @State private var searchText = ""

    private var filteredItems: [InspectionSummary] {
        if searchText.isEmpty { return items }

        return items.filter {
            $0.title.localizedStandardContains(searchText)
        }
    }

    var body: some View {
        NavigationStack {
            Group {
                if filteredItems.isEmpty {
                    VStack(spacing: 12) {
                        Image(systemName: "tray")
                            .font(.largeTitle)

                        Text(searchText.isEmpty
                             ? "Chưa có phiếu"
                             : "Không tìm thấy phiếu")
                    }
                    .frame(
                        maxWidth: .infinity,
                        maxHeight: .infinity
                    )
                } else {
                    List(filteredItems) { item in
                        InspectionRow(item: item)
                    }
                    .listStyle(.plain)
                }
            }
            .navigationTitle("Phiếu hiện trường")
            .searchable(text: $searchText)
            .toolbar {
                Button(action: onCreate) {
                    Image(systemName: "plus")
                }
                .accessibilityLabel("Tạo phiếu mới")
            }
        }
    }
}
~~~

Bộ khung tập trung vào **layout + tìm kiếm + danh sách**, chưa kết nối database hoặc trạng thái tải/lỗi; người học phải bổ sung những lớp đó. Với app thực tế, danh sách được cung cấp qua repository/state holder và route điều hướng có ID.

### 18.5. Hướng tự đối chiếu

**Phân chia trách nhiệm:**

| Thành phần | Trách nhiệm |
|---|---|
| InspectionRow | Render một bản ghi, không tự quyết định server đã sync |
| ListScreen | Tổ chức tìm kiếm, danh sách, nút tạo và điều hướng |
| DraftForm | Nhập và hiển thị validation, gửi action lưu |
| State holder | Quản lý loading/error, thực thi action, chuẩn bị UI state |
| Repository | Lưu database, quản lý outbox, đọc dữ liệu và xử lý lỗi |
| Background/sync layer | Gửi dữ liệu khi iOS cho phép, cập nhật kết quả xác nhận |
| Server | Xác định kết quả đồng bộ và kiểm soát idempotency |

**Kiểm thử quan trọng:**

- Kéo cửa sổ iPad từ rộng sang hẹp không làm mất phiếu đang chọn.
- Đổi tiếng Việt/Anh và tăng Dynamic Type không che nút Lưu.
- Khi offline, bấm Lưu thành công trong DB hiển thị **Chờ đồng bộ**.
- Khi lưu thất bại, không báo thành công và giữ được input.
- Khi app/process bị kết thúc, phiếu đã commit vẫn đọc lại được.
- Hai lần render View không tự tạo hai phiếu mới.
- VoiceOver đọc đúng tiêu đề, địa điểm và trạng thái, không chỉ báo màu.

### 18.6. Nâng độ khó

Nếu muốn mở rộng, hãy thêm:

- **NavigationSplitView** cho layout danh sách–chi tiết khi phù hợp với iPad/cửa sổ rộng.
- **PhotosPicker** hoặc luồng camera có kiểm tra quyền và lưu ảnh cục bộ an toàn.
- State restoration theo draftID, nhưng không đặt nội dung ảnh trong SceneStorage.
- Pull-to-refresh bằng .refreshable với logic tránh request trùng.
- Công cụ đo thời gian render danh sách dài và thumbnail cache.
- Test khi một phiếu đang được chỉnh sửa ở cửa sổ khác để phát hiện xung đột.

## 19. Checklist áp dụng SwiftUI trong dự án thật

### 19.1. Cấu trúc View và bố cục

- [ ] Mỗi View có nhiệm vụ rõ, dữ liệu vào và callback ra phù hợp.
- [ ] Body mô tả giao diện, không tự tạo bản ghi hoặc upload khi được đánh giá lại.
- [ ] Thứ tự padding/background/overlay/frame được kiểm tra bằng preview.
- [ ] Chọn VStack/HStack/ZStack theo ngữ nghĩa; không cố định kích thước khiến text bị cắt.
- [ ] Dùng List/ScrollView/LazyVStack/Grid phù hợp số lượng dữ liệu.
- [ ] ForEach có identity ổn định; không tạo UUID mới trong mỗi body.
- [ ] Layout dựa trên không gian có sẵn, hỗ trợ màn hình hẹp/rộng và window resizing.
- [ ] Safe area, keyboard và vùng thao tác ở cuối màn hình không che nội dung.

### 19.2. State và hành vi

- [ ] Xác định rõ @State/@Binding/ObservableObject hoặc Observation thuộc owner nào.
- [ ] Với iOS target thấp, API View và hệ thống state đã được kiểm tra availability.
- [ ] UI có các trạng thái loading, empty, error, content và offline phù hợp.
- [ ] One-off action không bị thực hiện lại chỉ vì View tái tạo hoặc .task chạy lại.
- [ ] Tác vụ async có cơ chế hủy/đối chiếu kết quả khi route thay đổi.
- [ ] Dữ liệu nghiệp vụ đã xác nhận lưu nằm trong repository bền vững.
- [ ] Nhãn “Đã đồng bộ” chỉ dựa trên xác nhận server và trạng thái dữ liệu.
- [ ] Điều hướng dùng ID/route nhỏ, kiểm tra quyền khi khôi phục dữ liệu.

### 19.3. Khả năng sử dụng và kiểm thử

- [ ] Text styles hỗ trợ Dynamic Type và nội dung dịch dài.
- [ ] Trạng thái không chỉ dựa vào màu; dark mode có độ tương phản phù hợp.
- [ ] Nút biểu tượng có accessibility label/hint khi cần.
- [ ] VoiceOver và thứ tự focus được kiểm thử trên luồng quan trọng.
- [ ] Preview bao gồm loading, empty, error, nhiều dữ liệu và cỡ chữ lớn.
- [ ] Simulator/thiết bị thật được kiểm tra với keyboard, rotation, cửa sổ và locale.
- [ ] Test Save ở offline/error và sau process termination, không chỉ snapshot UI.
- [ ] Đã đánh giá hiệu năng của ảnh, danh sách dài, state và layout.
- [ ] Không ghi dữ liệu nhạy cảm của người dùng vào preview/screenshot/log kiểm thử.

**Ghi nhớ:** SwiftUI giúp mô tả giao diện qua **View + state + modifier + layout container**, nhưng trải nghiệm đúng chỉ xuất hiện khi identity ổn định, state có chủ sở hữu, bố cục thích ứng với không gian thực và side effect được đặt ngoài thân View. Một màn hình declarative tốt **đọc được, kiểm thử được, có thể dựng lại được**, đồng thời thể hiện trung thực dữ liệu đã lưu và trạng thái đồng bộ mà tầng nghiệp vụ cung cấp.
