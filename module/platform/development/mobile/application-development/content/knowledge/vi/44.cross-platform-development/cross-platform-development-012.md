# Đánh giá .NET MAUI qua một màn hình dùng XAML, liên kết dữ liệu và tính năng cần mã riêng từng nền tảng

Một danh sách ba dòng đủ nhỏ để đọc hết code, nhưng vẫn có thể làm lộ những vấn đề quyết định chất lượng ứng dụng đa nền tảng: binding có cập nhật đúng không, hai dòng cùng tên có bị chọn nhầm không, xoay thiết bị có làm mất state không và thao tác mở giao diện hệ thống có làm hỏng màn hình phía sau không. Đó là phạm vi của thử nghiệm .NET MAUI trong bài này.

Bài thuộc chương **Giải pháp đa nền tảng** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Đề bài trực tiếp là **“Đánh giá .NET MAUI qua một màn hình dùng XAML, liên kết dữ liệu và tính năng cần mã riêng từng nền tảng”**.

Mục tiêu không phải lập bảng xếp hạng framework. Người học sẽ xây một màn hình đủ cụ thể để đo công sức và quan sát ranh giới giữa XAML dùng chung, mô hình trạng thái, dịch vụ thiết bị và phần phải thích nghi với Android/iOS. Các quyết định trong bài chỉ có giá trị trong phạm vi màn hình đã thử.

Mã tình huống là **`thu-nghiem-maui`**. Dữ kiện N01/N02/N03 và yêu cầu thao tác được giữ nguyên. Phần body ghi chú, tên namespace, cấu trúc lớp, mã test và các tình huống mở rộng dưới đây là fixture học tập bổ sung. Không có app MAUI, thiết bị hoặc build thật nào được chạy khi soạn tài liệu; mọi số đo thực tế phải được người học điền sau khi thực thi. Không có ràng buộc bổ sung trong SPECIAL_NOTE.

## 1. Đề thực hành và điều cần chứng minh

### 1.1. Dữ kiện bắt buộc

Dựng bằng XAML một danh sách có ba ghi chú:

| Mã | Tiêu đề |
| --- | --- |
| N01 | Kế hoạch tuần |
| N02 | Họp nhóm |
| N03 | Họp nhóm |

Dùng liên kết dữ liệu cho ô tìm kiếm, danh sách và lệnh mở ghi chú. Thêm một thao tác chia sẻ qua dịch vụ của thiết bị.

Các bước bắt buộc:

1. Nhập **“họp”**: danh sách còn đúng hai hàng N02 và N03.
2. Chọn **N03**, xoay thiết bị và kiểm tra **mã được chọn**, không chỉ tên hiển thị.
3. Mở bảng chia sẻ rồi hủy: lựa chọn N03 và từ khóa “họp” giữ nguyên.
4. Khi thiết bị hoặc cấu hình không hỗ trợ chia sẻ, hiển thị một lựa chọn thay thế.
5. Chạy cùng thao tác trên Android và iOS.
6. Đánh dấu phần XAML, mô hình trạng thái, lớp giao tiếp thiết bị và đoạn viết riêng nếu có.
7. Nộp bảng thời gian triển khai, lỗi từng nền tảng và thay đổi cần làm để thêm hành động mới.
8. Nêu điều kiện chọn MAUI từ kết quả màn hình và phần chưa đủ dữ liệu để kết luận.

### 1.2. Kết quả quan sát được

Không dùng câu “màn hình vẫn đúng” làm assertion. Kết quả cần đọc được thành dữ liệu:

```text
Query raw: họp
Visible IDs: [N02, N03]
Visible count: 2
Selected ID: N03
Selected title: Họp nhóm
Share request note ID: N03
After dismissing share:
  Query raw: họp
  Selected ID: N03
```

N02 và N03 cố tình cùng tên. Nếu test chỉ nhìn chữ “Họp nhóm”, một lỗi chọn nhầm vẫn có thể được báo PASS. ID phải xuất hiện trong state, command parameter, payload kiểm thử và evidence.

### 1.3. Phạm vi của lát cắt

Màn hình có tìm kiếm local, chọn/mở phần chi tiết ngay trong trang, chia sẻ text và fallback sao chép hoặc chọn text thủ công. “Mở ghi chú” trong implementation chính nghĩa là mở nội dung chi tiết của ghi chú được chọn trên cùng trang; đây là quyết định UX của lab, không thêm một navigation stack chưa được yêu cầu.

Không triển khai backend, tài khoản, database ghi chú, đồng bộ offline, upload file hoặc thông báo nền. Fixture nằm local nên thử nghiệm vẫn hoạt động không mạng; điều đó không chứng minh một hệ thống offline-first đầy đủ. Không dùng màn hình này để suy ra camera, Bluetooth hay tác vụ nền đã đạt.

## 2. Bốn lớp cần phân biệt khi đọc một app MAUI

### 2.1. XAML là mô tả giao diện

XAML khai báo control tree, layout, style và binding expression. Nó không phải HTML chạy trong WebView. Một thuộc tính như `Text="{Binding Query}"` mô tả quan hệ dữ liệu; giá trị thật đến từ BindingContext lúc runtime.

MAUI dùng control abstraction và handler để nối sang nền tảng. Vì thế một file XAML dùng chung có thể tạo ra khác biệt về keyboard, focus, kích thước control hoặc system UI trên Android/iOS. Viết một lần không loại bỏ việc kiểm tra từng target.

### 2.2. ViewModel giữ state và ý định thao tác

ViewModel giữ Query, tập kết quả, SelectedId, nội dung chi tiết, trạng thái chia sẻ và các command. Nó không giữ Activity, UIViewController, Button hoặc tham chiếu tới trang đã bị hủy.

Model dữ liệu giữ danh tính/nội dung ghi chú. Row view-model có thể thêm state trình bày như IsSelected và một command. Phân chia này giúp thấy lỗi thuộc domain identity hay control selection, thay vì trộn mọi giá trị vào code-behind.

### 2.3. Dịch vụ thiết bị là ranh giới hành vi

ViewModel yêu cầu “chia sẻ snapshot của N03”. Adapter quyết định gọi API MAUI, chuyển sang main thread, xử lý unsupported và cung cấp ngữ cảnh trình bày hệ thống.

Một interface C# chung không làm cho hệ điều hành có cùng khả năng. Điều quan trọng là contract trả về không nói quá điều API thật có thể biết. Ví dụ, việc một lời gọi mở bảng chia sẻ hoàn tất không phải receipt chứng minh ứng dụng đích đã nhận hoặc gửi dữ liệu thành công.

### 2.4. Mã riêng có nhiều hình thức

| Hình thức | Ví dụ trong thử nghiệm | Có phải code native tự viết? |
| --- | --- | --- |
| XAML/C# không phân nhánh | Filter, command mở theo ID | Không |
| API chung có implementation native trong MAUI | Share.Default, Clipboard.Default | Framework chứa phần platform |
| C# có điều kiện theo OS/idiom | iPad cần presentation anchor | Có logic thích nghi trong app |
| File riêng trong Platforms/Android hoặc Platforms/iOS | Native adapter khi API chung thiếu contract | Có phần riêng do app sở hữu |
| Cấu hình build/manifest theo target | Supported orientations, bundle identity | Cấu hình riêng dù ít code |

Trong bản text-share tối thiểu, có thể **không cần tự viết Kotlin/Swift hay native share controller**. Kết quả đó hợp lệ nếu ghi rõ MAUI cung cấp wrapper và vẫn test system UI thật. Không tạo file riêng vô nghĩa chỉ để chứng minh có phần riêng.

## 3. Khóa môi trường trước khi đo

### 3.1. Không gọi mọi lỗi build là lỗi màn hình

MAUI phụ thuộc .NET SDK, workloads, Android SDK/JDK và bộ công cụ iOS tương thích. Trước khi đo thời gian làm màn hình, build một app mẫu rỗng trên từng target để tách lỗi môi trường khỏi lỗi binding hoặc adapter.

Các nguồn kỹ thuật trong bài dùng tài liệu có version selector **.NET MAUI 10.0** làm mốc ví dụ. Đây không phải khẳng định đó là bản mới nhất tại thời điểm người học làm lab. Chọn version được dự án hỗ trợ, pin nó và ghi nguyên phiên bản thật; không trộn snippet từ các version mà không kiểm API.

### 3.2. Environment record

```text
EXPERIMENT: thu-nghiem-maui
SOURCE COMMIT:
DOTNET SDK:
MAUI WORKLOAD / PACKAGE VERSIONS:
COMMUNITYTOOLKIT.MVVM VERSION:
TARGET FRAMEWORKS:
ANDROID SDK / JDK / DEVICE / API:
IOS SDK / XCODE / DEVICE / OS:
BUILD HOST AND REMOTE MAC IF USED:
BUILD CONFIGURATION:
SUPPORTED ORIENTATIONS:
LOCALE / FONT SCALE / SCREEN READER:
SHARE TARGET APPS AVAILABLE:
```

Không cần đưa serial thiết bị, tài khoản cá nhân hoặc signing secret vào báo cáo. Mô tả model/OS và cấu hình đủ tái lập. Thiết bị không có ứng dụng nhận share text và fake gateway trả Unsupported là hai loại evidence khác nhau.

### 3.3. Điều kiện build iOS

Tách môi trường soạn code khỏi môi trường build/cài iOS. Quy trình iOS cần toolchain Apple phù hợp; nếu dùng máy Windows với remote Mac thì ghi cả hai đầu. Nếu chưa có môi trường iOS, kết quả là BLOCKED, không phải iOS PASS nhờ Android chạy được.

Không sửa signing/provisioning bằng cách đưa chứng chỉ hoặc mật khẩu vào source. Lab này chỉ cần artifact thử nghiệm được cài hợp lệ theo quy trình của nhóm, không yêu cầu phát hành store.

### 3.4. Nhóm package và generated code

Ví dụ dùng **CommunityToolkit.Mvvm** cho `ObservableObject`, `RelayCommand` và `AsyncRelayCommand`. Đây là dependency của mô hình state/command, khác với .NET MAUI Community Toolkit cho các control khác. Pin package được chọn và khôi phục dependency trước khi đọc lỗi XAML.

Bài dùng property viết rõ thay vì source generator cho ViewModel chính để người học thấy notification và state transition. Không có yêu cầu thêm package UI chỉ để làm ba dòng danh sách.

## 4. Thiết kế state trước khi viết XAML

### 4.1. State inventory

| Giá trị | Owner | Có khôi phục sau xoay? | Ghi chú |
| --- | --- | --- | --- |
| Danh sách Note fixture | Catalog | Có, nạp lại cùng ID | Nội dung không đổi trong lab |
| Query raw | NotesViewModel | Có | Giữ đúng text người dùng nhập |
| Visible rows | Projection từ Query + catalog | Tính lại | Không cần persist riêng |
| SelectedId | NotesViewModel | Có | Stable ID, không phải title/index |
| IsSelected từng row | Projection từ SelectedId | Tính lại | Không là nguồn chuẩn thứ hai |
| Selected detail | Projection từ SelectedId | Tính lại | Lookup theo catalog |
| IsSharing | Runtime action | Không restore thành đang chạy | Không lưu Task/controller |
| Fallback text | Snapshot của action lỗi | Theo policy phiên chạy | Không thay Query/SelectedId |
| Layout width/orientation | View/platform | Đo lại | Không phải danh tính ghi chú |

### 4.2. Một nguồn chuẩn cho lựa chọn

Nguồn chuẩn là chuỗi SelectedId. Các hàng cùng tên, object được tạo lại hoặc vị trí sau filter thay đổi vẫn phải tìm đúng ghi chú bằng ID.

Lab chọn policy **lựa chọn độc lập với bộ lọc**: nếu người dùng đã mở N03 rồi tìm “kế”, chi tiết N03 vẫn còn, nhưng UI nói lựa chọn đang nằm ngoài kết quả tìm kiếm. Xóa query làm N03 hiện lại với trạng thái đã chọn. Policy này giữ ý định ổn định, đồng thời không giả vờ một hàng ngoài danh sách đang được highlight.

Có thể chọn policy khác cho sản phẩm, nhưng phải công bố và test. Trong yêu cầu bắt buộc, query “họp” vẫn chứa N03 nên không có sự nhập nhằng này.

### 4.3. Khóa identity

```csharp
namespace MauiNotes.Models;

public sealed record Note(
    string Id,
    string Title,
    string Body);

public static class NoteFixture
{
    public static IReadOnlyList<Note> Create() =>
    [
        new("N01", "Kế hoạch tuần", "Chuẩn bị nội dung cho tuần mới."),
        new("N02", "Họp nhóm", "Trao đổi tiến độ công việc."),
        new("N03", "Họp nhóm", "Tổng hợp các quyết định sau cuộc họp.")
    ];
}
```

Body là dữ liệu tổng hợp để nhìn thấy chia sẻ đúng N03. Fixture giữ thứ tự N01, N02, N03. Không dùng title làm key và không dùng index 2 để nhận diện N03 sau khi filter còn hai hàng.

### 4.4. Search policy tiếng Việt

Lab tìm không phân biệt hoa/thường và bỏ khoảng trắng ở hai đầu cho mục đích match; **không xóa dấu tiếng Việt**. Vì vậy “họp”, “HỌP” và “ họp ” tìm được N02/N03; “hop” không được mặc định coi tương đương “họp”. Query raw vẫn giữ nguyên để màn hình không tự sửa text đang nhập.

```csharp
using System.Text;
using MauiNotes.Models;

public static class NoteSearch
{
    public static bool Matches(Note note, string rawQuery)
    {
        var query = (rawQuery ?? string.Empty)
            .Trim()
            .Normalize(NormalizationForm.FormC);
        var title = note.Title.Normalize(NormalizationForm.FormC);
        return title.Contains(query, StringComparison.OrdinalIgnoreCase);
    }
}
```

Unicode normalization Form C giúp các chuỗi cùng ký tự có biểu diễn tổ hợp tương đương được so sánh nhất quán trong fixture. Đây là policy search của lab, không phải full-text search hoặc collation production cho mọi ngôn ngữ.

### 4.5. Invariants của màn hình

1. ID trong catalog duy nhất; hai title trùng là hợp lệ.
2. Visible rows được suy ra từ Query, không có một query ngầm khác trong View.
3. Open command nhận ID, validate nó rồi thay SelectedId.
4. Rotation không tự gọi Open command hoặc thay SelectedId.
5. Share nhận snapshot tại lúc người dùng bấm.
6. Dismiss/cancel share không reset Query hoặc SelectedId.
7. Unsupported tạo fallback nhìn thấy và thao tác được.
8. Completion của share không được thông báo “đã gửi thành công” khi contract không xác nhận điều đó.

## 5. ViewModel: từ state tới binding có thể kiểm tra

### 5.1. Row view-model giữ projection, không giữ bản chọn riêng

```csharp
using CommunityToolkit.Mvvm.ComponentModel;
using System.Windows.Input;
using MauiNotes.Models;

namespace MauiNotes.ViewModels;

public sealed class NoteRowViewModel : ObservableObject
{
    private bool _isSelected;

    public NoteRowViewModel(Note note, ICommand openCommand)
    {
        Note = note;
        OpenCommand = openCommand;
    }

    public Note Note { get; }
    public string Id => Note.Id;
    public string Title => Note.Title;
    public string DisplayTitle => $"{Id} · {Title}";
    public string AccessibleName => $"Mở ghi chú {Id}, {Title}";
    public ICommand OpenCommand { get; }

    public bool IsSelected
    {
        get => _isSelected;
        internal set => SetProperty(ref _isSelected, value);
    }
}
```

Mỗi row nhận cùng OpenCommand của ViewModel cha nhưng truyền Id riêng qua CommandParameter. Cách này tránh phải đổi binding source trong DataTemplate chỉ để tìm command ở ancestor. Nếu dùng RelativeSource hoặc x:Reference, phải xác định source type và compiled-binding support đúng version; đó không phải yêu cầu cần thêm cho ba hàng này.

IsSelected chỉ được ViewModel cha cập nhật từ SelectedId. Nếu mỗi row tự toggle một boolean khi bấm, app có thể có hai hàng cùng selected hoặc mất ID chuẩn sau khi dựng lại list.

### 5.2. Snapshot khôi phục nhỏ

```csharp
namespace MauiNotes.State;

public sealed record NotesScreenState(
    int Version,
    string Query,
    string? SelectedId);

public interface INotesScreenStateStore
{
    NotesScreenState? Load();
    void Save(NotesScreenState state);
}

public sealed class MemoryNotesScreenStateStore : INotesScreenStateStore
{
    private NotesScreenState? _state;
    public NotesScreenState? Load() => _state;
    public void Save(NotesScreenState state) => _state = state;
}
```

Store memory giúp kiểm page recreation trong cùng app lifetime. Nó không đủ cho cold process restart. Phần sau trình bày Preferences adapter cho state nhỏ và giới hạn của nó. Không lưu `NoteRowViewModel`, ICommand hoặc service instance vào snapshot.

### 5.3. ViewModel chính: khai báo và khởi tạo

```csharp
using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using MauiNotes.Models;
using MauiNotes.Services;
using MauiNotes.State;

namespace MauiNotes.ViewModels;

public sealed class NotesViewModel : ObservableObject
{
    private readonly IReadOnlyList<NoteRowViewModel> _allRows;
    private readonly Dictionary<string, Note> _notesById;
    private readonly INoteShareGateway _shareGateway;
    private readonly ITextCopyGateway _copyGateway;
    private readonly INotesScreenStateStore _stateStore;

    private string _query = string.Empty;
    private string? _selectedId;
    private bool _isSharing;
    private bool _showFallback;
    private string _fallbackText = string.Empty;
    private string _statusMessage = "Chọn một ghi chú để xem nội dung.";

    public NotesViewModel(
        INoteShareGateway shareGateway,
        ITextCopyGateway copyGateway,
        INotesScreenStateStore stateStore)
    {
        _shareGateway = shareGateway;
        _copyGateway = copyGateway;
        _stateStore = stateStore;

        var notes = NoteFixture.Create();
        _notesById = notes.ToDictionary(x => x.Id, StringComparer.Ordinal);
        OpenNoteCommand = new RelayCommand<string>(OpenNote);
        ShareCommand = new AsyncRelayCommand(ShareSelectedAsync, CanShare);
        CopyFallbackCommand = new AsyncRelayCommand(CopyFallbackAsync);
        DismissFallbackCommand = new RelayCommand(() => ShowFallback = false);

        _allRows = notes
            .Select(x => new NoteRowViewModel(x, OpenNoteCommand))
            .ToArray();

        var saved = _stateStore.Load();
        if (saved is { Version: 1 })
        {
            _query = saved.Query ?? string.Empty;
            _selectedId = saved.SelectedId is { } id && _notesById.ContainsKey(id)
                ? id
                : null;
        }
        RebuildVisibleRows();
        RefreshSelectionProjection();
    }
```

Đây là phần đầu của cùng một lớp, các đoạn tiếp theo hoàn thiện lớp đó. Constructor nạp catalog trước khi resolve ID. Snapshot chứa N03 nhưng catalog không có N03 phải trở thành lựa chọn rỗng có giải thích phù hợp, không tự chọn N02 vì cùng title.

Dictionary tạo bằng ID cũng làm fixture sai có ID trùng bị phát hiện sớm. Không bắt mọi exception rồi bỏ qua duplicate ID trong catalog, vì điều đó che một invariant của màn hình.

### 5.4. Properties và command

```csharp
    public ObservableCollection<NoteRowViewModel> VisibleNotes { get; } = new();
    public IRelayCommand<string> OpenNoteCommand { get; }
    public IAsyncRelayCommand ShareCommand { get; }
    public IAsyncRelayCommand CopyFallbackCommand { get; }
    public IRelayCommand DismissFallbackCommand { get; }

    public string Query
    {
        get => _query;
        set
        {
            if (!SetProperty(ref _query, value ?? string.Empty)) return;
            RebuildVisibleRows();
            SaveScreenState();
        }
    }

    public string? SelectedId => _selectedId;
    public Note? SelectedNote => _selectedId is { } id
        ? _notesById.GetValueOrDefault(id)
        : null;
    public string SelectionText => SelectedNote is { } note
        ? $"Đang chọn {note.Id}: {note.Title}"
        : "Chưa chọn ghi chú";
    public string SelectedBody => SelectedNote?.Body ?? string.Empty;
    public string VisibleCountText => $"{VisibleNotes.Count} ghi chú";
    public string SelectionVisibilityText => SelectedId is null
        ? string.Empty
        : VisibleNotes.Any(x => x.Id == SelectedId)
            ? "Lựa chọn có trong kết quả tìm kiếm."
            : "Lựa chọn hiện nằm ngoài kết quả tìm kiếm.";

    public bool IsSharing
    {
        get => _isSharing;
        private set
        {
            if (SetProperty(ref _isSharing, value))
                ShareCommand.NotifyCanExecuteChanged();
        }
    }

    public bool ShowFallback
    {
        get => _showFallback;
        private set => SetProperty(ref _showFallback, value);
    }

    public string FallbackText
    {
        get => _fallbackText;
        private set => SetProperty(ref _fallbackText, value);
    }

    public string StatusMessage
    {
        get => _statusMessage;
        private set => SetProperty(ref _statusMessage, value);
    }
```

Properties phụ thuộc như SelectionText hoặc VisibleCountText không tự phát notification chỉ vì getter tính toán. Những method thay đổi dependency phải gọi OnPropertyChanged tương ứng. Đây là nguồn lỗi thường gặp: giá trị trong debugger đúng nhưng label trên màn hình vẫn cũ.

### 5.5. Filter và mở theo ID

```csharp
    private void RebuildVisibleRows()
    {
        var matches = _allRows.Where(x => NoteSearch.Matches(x.Note, Query));
        VisibleNotes.Clear();
        foreach (var row in matches)
            VisibleNotes.Add(row);

        OnPropertyChanged(nameof(VisibleCountText));
        OnPropertyChanged(nameof(SelectionVisibilityText));
    }

    private void OpenNote(string? id)
    {
        if (id is null || !_notesById.ContainsKey(id)) return;
        _selectedId = id;
        RefreshSelectionProjection();
        SaveScreenState();
        StatusMessage = $"Đã mở ghi chú {id}.";
    }

    private void RefreshSelectionProjection()
    {
        foreach (var row in _allRows)
            row.IsSelected = row.Id == _selectedId;

        OnPropertyChanged(nameof(SelectedId));
        OnPropertyChanged(nameof(SelectedNote));
        OnPropertyChanged(nameof(SelectionText));
        OnPropertyChanged(nameof(SelectedBody));
        OnPropertyChanged(nameof(SelectionVisibilityText));
        ShareCommand.NotifyCanExecuteChanged();
    }

    private void SaveScreenState() => _stateStore.Save(
        new NotesScreenState(1, Query, SelectedId));

    private bool CanShare() => SelectedNote is not null && !IsSharing;
```

Với ba rows, Clear/Add dễ đọc và đủ cho câu hỏi lab. Nó không phải lựa chọn mặc định cho hàng chục nghìn rows vì có thể tạo nhiều collection notifications và làm mất scroll anchor. Nếu mở rộng dataset, đo và đổi projection/update strategy, giữ nguyên identity contract.

Lab không dùng CollectionView.SelectedItem làm nguồn chuẩn. CollectionView có cơ chế Single selection và SelectedItem binding TwoWay, nhưng thay ItemsSource hoặc restore selection còn cần điều phối notification. Ta dùng command của từng row để mở theo ID và chiếu highlight từ SelectedId. [Microsoft Learn — CollectionView selection](https://learn.microsoft.com/en-us/dotnet/maui/user-interface/controls/collectionview/selection?view=net-maui-10.0).

### 5.6. Share command giữ state phía sau system UI

```csharp
    private async Task ShareSelectedAsync()
    {
        if (!CanShare() || SelectedNote is not { } note) return;

        var payload = new NoteSharePayload(
            note.Id,
            note.Title,
            $"{note.Id} · {note.Title}\n{note.Body}");

        IsSharing = true;
        ShowFallback = false;
        try
        {
            var outcome = await _shareGateway.RequestAsync(payload);
            switch (outcome)
            {
                case ShareOutcome.ReturnedWithoutError:
                    StatusMessage = "Đã quay lại từ thao tác chia sẻ.";
                    break;
                case ShareOutcome.Unsupported:
                    FallbackText = payload.Text;
                    ShowFallback = true;
                    StatusMessage = "Không mở được chia sẻ trên cấu hình này.";
                    break;
                case ShareOutcome.Failed:
                    FallbackText = payload.Text;
                    ShowFallback = true;
                    StatusMessage = "Chia sẻ gặp lỗi. Bạn có thể dùng cách thay thế.";
                    break;
            }
        }
        finally
        {
            IsSharing = false;
        }
    }

    private async Task CopyFallbackAsync()
    {
        var copied = await _copyGateway.TryCopyAsync(FallbackText);
        StatusMessage = copied
            ? "Đã sao chép nội dung thay thế."
            : "Không sao chép tự động được; hãy chọn văn bản bên dưới để sao chép.";
    }
}
```

Lớp kết thúc ở đây. Không có dòng `Query = ""`, `SelectedId = null` hoặc nạp lại catalog sau share. Payload là snapshot của note đã chọn tại thời điểm bấm; adapter không tìm lại note bằng title sau khi hệ thống trả về.

Contract của gateway yêu cầu chuyển lỗi có thể phục hồi thành ShareOutcome; lỗi lập trình không được âm thầm gọi là Unsupported. Nếu gateway có thể throw ngoài contract, app cần error boundary/logging của nó; không để một async command thất bại mà UI vẫn quay spinner mãi.

### 5.7. Lưu state thất bại là một đường riêng

Code core minh họa giả định store.Load/Save hoạt động trong fixture. Với Preferences hoặc store trên đĩa, triển khai thật phải định nghĩa lỗi load/save: báo không lưu được state, giữ state memory còn hợp lệ và không khẳng định relaunch chắc chắn khôi phục được.

Không để một failure khi lưu query làm share gửi nhầm note. State đang hiển thị vẫn có owner rõ; lỗi persistence là trạng thái cần báo và test, không là lý do đổi SelectedId sang một ID ngẫu nhiên để tiếp tục.

## 6. XAML: binding trực tiếp vào đúng context

### 6.1. Trang chính

```xml
<?xml version="1.0" encoding="utf-8" ?>
<ContentPage
    xmlns="http://schemas.microsoft.com/dotnet/2021/maui"
    xmlns:x="http://schemas.microsoft.com/winfx/2009/xaml"
    xmlns:vm="clr-namespace:MauiNotes.ViewModels"
    x:Class="MauiNotes.Views.NotesPage"
    x:DataType="vm:NotesViewModel"
    Title="Ghi chú MAUI">

    <Grid Padding="16" RowSpacing="10"
          RowDefinitions="Auto,Auto,*,Auto,Auto,Auto,Auto">
        <SearchBar
            Grid.Row="0"
            AutomationId="note-query"
            Placeholder="Tìm ghi chú"
            Text="{Binding Query, Mode=TwoWay}"
            SemanticProperties.Description="Tìm ghi chú theo tiêu đề" />

        <Label Grid.Row="1"
               AutomationId="visible-count"
               Text="{Binding VisibleCountText}" />

        <CollectionView
            Grid.Row="2"
            AutomationId="note-list"
            ItemsSource="{Binding VisibleNotes}"
            SelectionMode="None">
            <CollectionView.EmptyView>
                <Label Text="Không có ghi chú phù hợp."
                       HorizontalTextAlignment="Center" />
            </CollectionView.EmptyView>
            <CollectionView.ItemTemplate>
                <DataTemplate x:DataType="vm:NoteRowViewModel">
                    <Border Padding="8" Margin="0,3" Stroke="Gray">
                        <Border.Triggers>
                            <DataTrigger TargetType="Border"
                                         Binding="{Binding IsSelected}"
                                         Value="True">
                                <Setter Property="StrokeThickness" Value="3" />
                            </DataTrigger>
                        </Border.Triggers>
                        <Button
                            Text="{Binding DisplayTitle}"
                            Command="{Binding OpenCommand}"
                            CommandParameter="{Binding Id}"
                            SemanticProperties.Description="{Binding AccessibleName}" />
                    </Border>
                </DataTemplate>
            </CollectionView.ItemTemplate>
        </CollectionView>

        <VerticalStackLayout Grid.Row="3" Spacing="4">
            <Label AutomationId="selected-note"
                   Text="{Binding SelectionText}"
                   FontAttributes="Bold" />
            <Label Text="{Binding SelectedBody}" />
            <Label Text="{Binding SelectionVisibilityText}" />
        </VerticalStackLayout>

        <Grid Grid.Row="4" ColumnDefinitions="*,Auto" ColumnSpacing="8">
            <Button AutomationId="share-note"
                    Text="Chia sẻ ghi chú đang chọn"
                    Command="{Binding ShareCommand}" />
            <ActivityIndicator Grid.Column="1"
                               IsRunning="{Binding IsSharing}"
                               IsVisible="{Binding IsSharing}" />
        </Grid>

        <Label Grid.Row="5"
               AutomationId="action-status"
               Text="{Binding StatusMessage}" />

        <VerticalStackLayout Grid.Row="6" Spacing="6"
                             IsVisible="{Binding ShowFallback}">
            <Label Text="Cách thay thế: sao chép nội dung sau." />
            <Editor Text="{Binding FallbackText, Mode=OneWay}"
                    IsReadOnly="True"
                    AutoSize="TextChanges"
                    AutomationId="share-fallback-text" />
            <Button Text="Sao chép nội dung"
                    Command="{Binding CopyFallbackCommand}" />
            <Button Text="Đóng cách thay thế"
                    Command="{Binding DismissFallbackCommand}" />
        </VerticalStackLayout>
    </Grid>
</ContentPage>
```

Mã XAML này là bố cục khởi đầu cho điện thoại trong fixture. Khi font lớn hoặc landscape làm nhiều vùng Auto chiếm hết chiều cao, cần adaptive layout/scroll cho phần chi tiết; không coi việc file compile là bằng chứng mọi control còn nhìn thấy. Phần kiểm thử bố cục bên dưới yêu cầu đo và sửa trường hợp đó.

### 6.2. BindingContext không được tạo hai lần

```csharp
using MauiNotes.ViewModels;

namespace MauiNotes.Views;

public partial class NotesPage : ContentPage
{
    public NotesPage(NotesViewModel viewModel)
    {
        InitializeComponent();
        BindingContext = viewModel;
    }
}
```

Code-behind chỉ nối View với ViewModel. Không đồng thời đặt `<ContentPage.BindingContext><vm:NotesViewModel/></...>` trong XAML nếu constructor đã inject instance. Hai instance làm query, selected ID và share command thuộc hai state khác nhau, rất khó đọc bằng screenshot.

### 6.3. x:DataType cung cấp kiểu, không cấp object

`x:DataType="vm:NotesViewModel"` cho XAML compiler biết binding path nào hợp lệ. Nó không tự khởi tạo ViewModel và không thay BindingContext. DataTemplate đổi context sang row nên phải khai báo kiểu row riêng.

Compiled bindings hỗ trợ phát hiện sai property khi build và tránh một số lookup runtime; vẫn phải kiểm notifications và behavior thật. [Microsoft Learn — Compiled bindings](https://learn.microsoft.com/en-us/dotnet/maui/fundamentals/data-binding/compiled-bindings?view=net-maui-10.0).

### 6.4. Vì sao SelectionMode=None vẫn đáp ứng bài?

Người dùng chọn/mở bằng Button của row. SelectedId là state ứng dụng, IsSelected tạo dấu hiệu nhìn thấy và detail panel hiển thị ID. CollectionView chỉ hiển thị tập rows, không đồng thời quản lý một selected object khác.

Đây là một thiết kế tường minh cho lab có identity trùng title. Nếu sản phẩm cần selection native, keyboard multi-select hoặc selection accessibility semantics riêng, có thể dùng SelectionMode=Single và bind SelectedItem. Khi đó adapter giữa selected object và SelectedId phải giữ cùng invariant, không chỉ đổi tên property.

### 6.5. Tránh bọc CollectionView trong ScrollView

CollectionView cần vùng layout có chiều cao đo được để cuộn/virtualize phù hợp. Bọc cả list trong ScrollView có thể làm việc đo kích thước khó hơn và đánh mất mục đích của control danh sách.

Với màn hình nhỏ, ưu tiên list ở vùng `*`, chi tiết có chiều cao/scroll độc lập hoặc mở detail page. Nếu chuyển sang detail page, thêm navigation contract và test quay lại giữ Query/SelectedId; không thay đổi đó giữa benchmark mà quên ghi scope mới.

## 7. Adapter chia sẻ: dùng API chung mà giữ đúng semantics

### 7.1. Contract không hứa quá mức

```csharp
namespace MauiNotes.Services;

public sealed record NoteSharePayload(
    string NoteId,
    string Title,
    string Text);

public enum ShareOutcome
{
    ReturnedWithoutError,
    Unsupported,
    Failed
}

public interface INoteShareGateway
{
    Task<ShareOutcome> RequestAsync(NoteSharePayload payload);
}

public interface ITextCopyGateway
{
    Task<bool> TryCopyAsync(string text);
}
```

Không có `Delivered` hoặc `UserCancelled` trong enum baseline. API chung không cung cấp một receipt đồng nhất cho mọi hành động của ứng dụng nhận. Test hủy share sheet là thao tác do test runner/người kiểm thực hiện và quan sát state khi quay lại; không cần bịa một callback cancel để giữ state.

`ReturnedWithoutError` cũng không hứa chính xác Task hoàn tất lúc sheet đóng trên mọi platform/version. Nó mô tả giới hạn có thể khẳng định từ lời gọi. Evidence device ghi thêm thời điểm sheet xuất hiện, thời điểm hủy/quay lại và state sau đó.

### 7.2. Dùng IShare thay vì gọi static khắp ViewModel

MAUI cung cấp `IShare` và implementation qua `Share.Default`, dùng `ShareTextRequest` cho text/link. Adapter của app giới hạn cách gọi và mapping lỗi để phần state có thể test bằng fake. [Microsoft Learn — Share](https://learn.microsoft.com/en-us/dotnet/maui/platform-integration/data/share?view=net-maui-10.0).

```csharp
using Microsoft.Maui.ApplicationModel;
using Microsoft.Maui.ApplicationModel.DataTransfer;
using Microsoft.Extensions.Logging;

namespace MauiNotes.Services;

public sealed class MauiNoteShareGateway : INoteShareGateway
{
    private readonly IShare _share;
    private readonly ISharePresentationContext _presentation;
    private readonly ILogger<MauiNoteShareGateway> _logger;

    public MauiNoteShareGateway(
        IShare share,
        ISharePresentationContext presentation,
        ILogger<MauiNoteShareGateway> logger)
    {
        _share = share;
        _presentation = presentation;
        _logger = logger;
    }

    public Task<ShareOutcome> RequestAsync(NoteSharePayload payload) =>
        MainThread.InvokeOnMainThreadAsync(async () =>
        {
            try
            {
                var request = new ShareTextRequest
                {
                    Title = $"Chia sẻ ghi chú {payload.NoteId}",
                    Text = payload.Text
                };

                if (_presentation.TryGetPopoverBounds() is { } bounds)
                    request.PresentationSourceBounds = bounds;

                await _share.RequestAsync(request);
                return ShareOutcome.ReturnedWithoutError;
            }
            catch (FeatureNotSupportedException)
            {
                return ShareOutcome.Unsupported;
            }
            catch (Exception error)
            {
                _logger.LogWarning(
                    "Share invocation failed with {ErrorType}",
                    error.GetType().Name);
                return ShareOutcome.Failed;
            }
        });
}
```

Try/catch bao quanh lời gọi hệ thống. Lỗi không biết trước được ghi phân loại và trả Failed, không gọi Unsupported để che lỗi. Trong dự án thực, error boundary phải theo policy xử lý lỗi nghiêm trọng của app; không thêm catch rộng ở mọi tầng chỉ để demo không crash.

`NoteId` nằm trong payload hỗ trợ kiểm tra N03. Nội dung thật gửi ra ngoài cần theo hành động người dùng và policy riêng của sản phẩm. Không tự mở một ứng dụng nhận hoặc tự gửi dữ liệu mà người dùng chưa chọn.

### 7.3. Context trình bày và iPad

System share là giao diện được trình bày trên native window/controller. iPad có yêu cầu vị trí popover; không nên nhét Button hoặc UIViewController vào NoteSharePayload chỉ để giải quyết presentation.

Lab dùng interface infrastructure trả geometry tạm thời:

```csharp
using Microsoft.Maui.Graphics;

namespace MauiNotes.Services;

public interface ISharePresentationContext
{
    Rect? TryGetPopoverBounds();
}
```

Một implementation cho **lab chỉ có một Window** có thể lấy tâm vùng page đã layout:

```csharp
using Microsoft.Maui.Devices;
using Microsoft.Maui.Graphics;

namespace MauiNotes.Services;

public sealed class SingleWindowSharePresentation : ISharePresentationContext
{
    public Rect? TryGetPopoverBounds()
    {
        if (DeviceInfo.Current.Platform != DevicePlatform.iOS ||
            DeviceInfo.Current.Idiom != DeviceIdiom.Tablet)
            return null;

        var windows = Application.Current?.Windows;
        if (windows is null || windows.Count != 1)
            throw new InvalidOperationException("Expected one active lab window.");

        var page = windows[0].Page;
        if (page is null || page.Width <= 0 || page.Height <= 0)
            throw new InvalidOperationException("Page has not been laid out.");

        return new Rect(page.Width / 2, page.Height / 2, 1, 1);
    }
}
```

Đây là **platform-aware C#**, không phải một native controller tự viết. Geometry tâm page là lựa chọn đơn giản của lab, cần kiểm popover trên iPad/safe area/orientation thật. Sản phẩm thường muốn anchor vào control đã bấm, khi đó view/presentation service phải chuyển bounds đúng hệ tọa độ của presenter hiện tại.

Không dùng `Windows[0]` như một thiết kế đa cửa sổ tổng quát. Trong lab, ta kiểm số window trước khi lấy. Khi hỗ trợ multi-window, truyền một presentation scope ngắn hạn từ window đang tương tác và không lưu native view lâu dài trong singleton.

### 7.4. Geometry cũ sau xoay

Không tính Rect một lần trong constructor rồi giữ mãi. Sau rotation, page bounds và vị trí nút có thể đổi. Adapter lấy geometry ngay trước request, trên UI thread, sau layout hợp lệ.

Nếu đang không có presenter active, action nên đợi một điều kiện UI hợp lệ hoặc trả lỗi phục hồi được; không cố present trên controller cũ. Trong skeleton, lỗi context được gateway ghi phân loại rồi trả Failed để UI có fallback, không để command giữ spinner vô hạn. Khi chạy lab, diagnostic phải phân biệt context chưa hợp lệ với capability không hỗ trợ; không đổi mọi lỗi presenter thành Unsupported.

### 7.5. Clipboard fallback và đường thủ công

```csharp
using Microsoft.Maui.ApplicationModel;
using Microsoft.Maui.ApplicationModel.DataTransfer;
using Microsoft.Extensions.Logging;

namespace MauiNotes.Services;

public sealed class MauiTextCopyGateway : ITextCopyGateway
{
    private readonly IClipboard _clipboard;
    private readonly ILogger<MauiTextCopyGateway> _logger;

    public MauiTextCopyGateway(
        IClipboard clipboard,
        ILogger<MauiTextCopyGateway> logger)
    {
        _clipboard = clipboard;
        _logger = logger;
    }

    public Task<bool> TryCopyAsync(string text) =>
        MainThread.InvokeOnMainThreadAsync(async () =>
        {
            try
            {
                await _clipboard.SetTextAsync(text);
                return true;
            }
            catch (Exception error)
            {
                _logger.LogWarning(
                    "Clipboard invocation failed with {ErrorType}",
                    error.GetType().Name);
                return false;
            }
        });
}
```

Fallback xuất hiện trong chính trang, chứa text snapshot và nút sao chép. Editor read-only cho phép xem/chọn text theo khả năng control; cần test selection/copy trên từng OS. Nếu Clipboard không hoạt động, app nói rõ thay vì báo thành công giả.

Sao chép ra clipboard cũng là chuyển dữ liệu ra vùng chia sẻ của thiết bị; không thực hiện tự động ngay khi share không hỗ trợ. Người dùng bấm lựa chọn thay thế thì adapter mới copy. Lab dùng dữ liệu tổng hợp, sản phẩm thật cần cân nhắc dữ liệu nhạy cảm và clipboard lifetime.

### 7.6. Unsupported không được suy ra từ tên OS

Android và iOS đều có cơ chế chia sẻ, nhưng môi trường test hoặc chính sách thiết bị có thể làm một lần gọi không sử dụng được. Không viết `if Android then supported=true` rồi bỏ đường lỗi. Đồng thời không giả thiết iOS Simulator không hỗ trợ mọi share chỉ vì một máy thiếu ứng dụng nhận cụ thể.

Đường Unsupported được kiểm bằng fake gateway có kết quả xác định. Device test ghi điều kiện thực đã xảy ra. Kết quả fake chứng minh ViewModel/fallback đúng; nó không chứng minh đã tái hiện sự thiếu capability trên thiết bị.

### 7.7. Giữ state khi share trả về

```text
Before action:
  Query = "họp"
  SelectedId = N03
  Payload = snapshot of N03
During system UI:
  App may deactivate or resize
  No query reset, no list reload for side effect
After user dismisses:
  Query = "họp"
  SelectedId = N03
  Visible IDs = [N02, N03]
```

Không dùng `OnDisappearing` để clear lựa chọn với suy luận “người dùng đã rời màn hình”. System sheet, navigation và app background có các đường lifecycle khác nhau; state nghiệp vụ của màn hình không tự hết hạn khi view tạm mất focus.

## 8. Composition root, lifetime và state restoration

### 8.1. Đăng ký dependencies

```csharp
using MauiNotes.Services;
using MauiNotes.State;
using MauiNotes.ViewModels;
using MauiNotes.Views;
using Microsoft.Maui.ApplicationModel.DataTransfer;
using Microsoft.Extensions.DependencyInjection;

public static class MauiProgram
{
    public static MauiApp CreateMauiApp()
    {
        var builder = MauiApp.CreateBuilder();
        builder.UseMauiApp<App>();

        builder.Services.AddSingleton<IShare>(_ => Share.Default);
        builder.Services.AddSingleton<IClipboard>(_ => Clipboard.Default);
        builder.Services.AddSingleton<ISharePresentationContext,
            SingleWindowSharePresentation>();
        builder.Services.AddSingleton<INoteShareGateway, MauiNoteShareGateway>();
        builder.Services.AddSingleton<ITextCopyGateway, MauiTextCopyGateway>();
        builder.Services.AddSingleton<INotesScreenStateStore,
            MemoryNotesScreenStateStore>();
        builder.Services.AddSingleton<NotesViewModel>();
        builder.Services.AddTransient<NotesPage>();
        return builder.Build();
    }
}
```

Registration nằm ở composition root; ViewModel chỉ phụ thuộc contract. MAUI có DI tích hợp và hỗ trợ constructor injection cho page/view-model/service. [Microsoft Learn — Dependency injection](https://learn.microsoft.com/en-us/dotnet/maui/fundamentals/dependency-injection?view=net-maui-10.0).

`NotesViewModel` singleton là lựa chọn có chủ ý cho lab một cửa sổ, một màn hình, không có account. Không sao chép lifetime đó vào app nhiều tài khoản hoặc nhiều window rồi mong state không trộn. `AddScoped` cũng không tự tạo scope theo page nếu app không tự quản lý phạm vi tương ứng.

### 8.2. Cấp trang từ Window

```csharp
using MauiNotes.Views;
using Microsoft.Extensions.DependencyInjection;

namespace MauiNotes;

public partial class App : Application
{
    private readonly IServiceProvider _services;

    public App(IServiceProvider services)
    {
        InitializeComponent();
        _services = services;
    }

    protected override Window CreateWindow(IActivationState? activationState)
    {
        var page = _services.GetRequiredService<NotesPage>();
        return new Window(page);
    }
}
```

Đây là một app root tối giản không dùng Shell. Nếu template đang dùng Shell, giữ một root nhất quán và route page qua DI theo cấu trúc đó. Không vừa gán một MainPage khác vừa trả một Window có state không liên quan chỉ để copy hai ví dụ.

### 8.3. Rotation không đồng nghĩa process death

Android có thể xử lý configuration trong Activity hiện tại hoặc tái tạo thành phần tùy cấu hình app/framework. iOS rotation có thể cập nhật layout mà không tạo process mới. Người học cần ghi quan sát thật, không mặc định mỗi lần xoay sẽ chạy constructor ViewModel.

Singleton trong cùng app container giữ Query/SelectedId nếu trang được dựng lại với cùng instance. Nếu process mất, singleton cũng mất. Đề bắt buộc kiểm rotation; cold relaunch là nhánh mở rộng cần store bền vững và evidence riêng.

### 8.4. Lifecycle callback dùng để quan sát

MAUI có các Window events như Created, Activated, Deactivated, Stopped và Resumed, cùng cách ánh xạ theo platform. Event hỗ trợ ghi trace và quản lý resource; app không được dựa vào một callback cuối đời chắc chắn chạy để giữ mọi thay đổi. [Microsoft Learn — App lifecycle](https://learn.microsoft.com/en-us/dotnet/maui/fundamentals/app-lifecycle?view=net-maui-10.0).

Trong lab, log một ID instance của ViewModel và trang ở mức diagnostic để biết cái gì được tạo lại. Không dùng `GetHashCode` như stable business identity; ID trace chỉ phục vụ phiên chạy. Mã note N03 vẫn là identity cần kiểm sau rotation.

### 8.5. Preferences adapter cho snapshot nhỏ

Nếu muốn kiểm relaunch, có thể thay store memory bằng adapter lưu một chuỗi JSON versioned. Preferences phù hợp key/value nhỏ và có implementation native khác nhau; nó không phải database cho toàn bộ nội dung ghi chú. [Microsoft Learn — Preferences](https://learn.microsoft.com/en-us/dotnet/maui/platform-integration/storage/preferences?view=net-maui-10.0).

```csharp
using System.Text.Json;
using Microsoft.Maui.Storage;

namespace MauiNotes.State;

public sealed class PreferencesNotesScreenStateStore : INotesScreenStateStore
{
    private const string Key = "notes-screen-state-v1";
    private readonly IPreferences _preferences;

    public PreferencesNotesScreenStateStore(IPreferences preferences) =>
        _preferences = preferences;

    public NotesScreenState? Load()
    {
        var json = _preferences.Get(Key, string.Empty);
        if (string.IsNullOrEmpty(json)) return null;
        try
        {
            var state = JsonSerializer.Deserialize<NotesScreenState>(json);
            return state is { Version: 1 } ? state : null;
        }
        catch (JsonException)
        {
            return null;
        }
    }

    public void Save(NotesScreenState state) =>
        _preferences.Set(Key, JsonSerializer.Serialize(state));
}
```

Một envelope tránh việc hai key Query/SelectedId bị đọc như một cặp không cùng snapshot ở tầng app. Không từ đó suy ra Preferences có transaction/durability guarantee tương đương database cho mọi kiểu crash. Nếu cần cam kết không mất business content, chọn store và protocol phù hợp, rồi test crash boundary thật.

Khi dùng adapter này, đăng ký `IPreferences` bằng `Preferences.Default` và thay registration INotesScreenStateStore. Không để cả hai registration cùng tồn tại rồi không biết implementation nào được resolve. Ghi rõ cold-run dùng memory hay Preferences trong evidence.

### 8.6. Thứ tự restore

1. Tạo catalog theo ID.
2. Đọc snapshot và kiểm schema version.
3. Kiểm SelectedId còn trong catalog.
4. Giữ Query raw; tính lại VisibleNotes bằng search policy hiện tại.
5. Tính IsSelected, detail text và visibility message.
6. Đưa IsSharing về false; không phục hồi một Task đã mất.
7. Render UI từ state đã nhất quán.

Không persist danh sách đã filter rồi restore nó cùng một Query mới theo một policy khác. Derived state phải được tính lại từ nguồn chuẩn. Không mở lại share sheet tự động chỉ vì snapshot cũ ghi rằng người dùng từng bấm Share.

## 9. Khi nào thật sự cần phần riêng Android/iOS?

### 9.1. Lập bản đồ bằng code đã viết

Bảng nộp bài phải phản ánh implementation thực, không gán mọi file C# vào cột “100% shared”:

| Thành phần | Baseline trong bài | Phần phải kiểm riêng |
| --- | --- | --- |
| Note/NoteSearch | C# thuần | Unicode/runtime với fixture mục tiêu |
| NotesViewModel/row state | C# dùng chung | UI thread khi tích hợp, lifetime |
| NotesPage.xaml | XAML dùng chung | Layout/input/accessibility mỗi OS |
| Share gateway | API MAUI dùng chung | Share UI/return behavior/errors |
| Presentation context | C# có nhánh iPad | Native presenter/geometry khi mở rộng |
| State store | Contract chung; adapter Preferences tùy chọn | Backing store/backup/lifecycle |
| Bootstrap | DI chung | Target build/workloads/signing |
| Platform-specific app files | Giữ template, cấu hình theo target | Orientation/support window/app identity |

Tỷ lệ dùng chung nên đi kèm chức năng và công sức. Một file adapter 30 dòng có thể tốn nhiều giờ debug controller lifetime; đếm dòng không làm chi phí đó biến mất.

### 9.2. Đặt ranh giới trước khi mở native API

Nếu API MAUI đáp ứng text share và fallback, giữ gateway hiện tại. Nếu sản phẩm yêu cầu thêm nội dung riêng của share sheet, một callback mà abstraction không expose hoặc khả năng chỉ có ở OS mới, viết một spike nhỏ ở adapter.

MAUI hỗ trợ gọi platform code bằng conditional compilation hoặc partial class/method. Mã dùng Android.* không được compile vào iOS target và ngược lại; source layout/multi-targeting phải được cấu hình đúng. [Microsoft Learn — Invoke platform code](https://learn.microsoft.com/en-us/dotnet/maui/platform-integration/invoke-platform-code?view=net-maui-10.0).

Câu hỏi đúng là “contract nào còn thiếu, trên target/version nào, với chi phí nào?”, không phải “có dùng native API nghĩa là MAUI thất bại”. Một native adapter nhỏ vẫn có thể cho phép state và XAML tiếp tục dùng chung.

### 9.3. Android native concept: Intent và chooser

Đoạn C# dưới đây minh họa boundary khi app tự sở hữu native share trên Android. Nó **không thay thế baseline** và chưa hiện thực toàn bộ error/lifecycle contract:

```csharp
#if ANDROID
using Android.Content;
using Microsoft.Maui.ApplicationModel;

namespace MauiNotes.PlatformExperiments;

public static class AndroidTextShareSpike
{
    public static void PresentOnUiThread(string text)
    {
        var activity = Platform.CurrentActivity
            ?? throw new InvalidOperationException("No current Activity.");
        var send = new Intent(Intent.ActionSend);
        send.SetType("text/plain");
        send.PutExtra(Intent.ExtraText, text);
        var chooser = Intent.CreateChooser(send, null);
        activity.StartActivity(chooser);
    }
}
#endif
```

Ở đây C# gọi Android SDK bindings. Caller phải ở UI thread, dùng Activity hiện tại, xử lý không có Activity/handler và không giữ Activity cũ trong singleton. Không cần viết Java/Kotlin chỉ vì gọi API Android, nhưng vẫn cần hiểu semantics native.

Android Sharesheet sử dụng ACTION_SEND và chooser cho luồng gửi nội dung tới ứng dụng khác. [Android Developers — Send data to other apps](https://developer.android.com/develop/ui/compose/sharing/send). Chooser được mở không chứng minh nội dung đã được ứng dụng đích xử lý thành công; một tín hiệu chọn target nếu có cũng cần đặt tên theo đúng điều nó quan sát.

### 9.4. iOS native concept: activity controller và popover

```csharp
#if IOS
using Foundation;
using UIKit;
using CoreGraphics;

namespace MauiNotes.PlatformExperiments;

public static class IosTextShareSpike
{
    public static UIActivityViewController CreateForPresenter(
        UIViewController presenter,
        UIView anchorView,
        CGRect anchorBounds,
        string text)
    {
        var controller = new UIActivityViewController(
            new NSObject[] { new NSString(text) },
            null);

        if (controller.PopoverPresentationController is { } popover)
        {
            popover.SourceView = anchorView;
            popover.SourceRect = anchorBounds;
        }

        presenter.PresentViewController(controller, true, null);
        return controller;
    }
}
#endif
```

Đây là đoạn tạo/present controller để nhìn thấy phần riêng, không phải một async gateway hoàn chỉnh. Caller phải chọn presenter của window active, bảo đảm anchor đúng hệ tọa độ, quản lý reference/disposal và completion/error. Không lấy một root controller global bất kỳ khi app có nhiều scene.

Nếu mở rộng dùng completion của UIActivityViewController, hãy kiểm tra signature và ý nghĩa trên SDK đang dùng. “Activity completed” vẫn không mặc nhiên là server bên ngoài đã nhận một email hay tin nhắn. Không ép Android có một kết quả tương đương nếu native API không cung cấp cùng guarantee.

### 9.5. Contract khác nhau thì đừng che bằng boolean

Một interface `Task<bool> Share()` mơ hồ: true là sheet mở, target được chọn, người dùng hoàn tất một activity hay dữ liệu đến hệ thống đích? Chỉ một tên boolean không giải thích được bốn mức đó.

Baseline cố ý dùng ReturnedWithoutError. Nếu phải thêm native outcome, tạo type có origin và semantics rõ, chẳng hạn `NativeActivityCompleted` chỉ cho adapter có thể quan sát, còn platform khác là `OutcomeUnknown`. UI cốt lõi vẫn giữ Query/SelectedId dù outcome không biết.

### 9.6. Native handler không phải nơi sửa mọi lỗi

Lỗi binding path, ID dùng title hoặc ViewModel bị tạo hai lần không được sửa bằng handler customization. Trước tiên xác minh state và notification ở shared layer.

Handlers có thể customize native view khi public control API chưa đủ, nhưng mapper changes có phạm vi ảnh hưởng cần hiểu; một customization global có thể tác động mọi control cùng loại. [Microsoft Learn — Customize controls with handlers](https://learn.microsoft.com/en-us/dotnet/maui/user-interface/handlers/customize?view=net-maui-10.0).

Nếu cần sửa riêng search field của màn hình này, tạo control/behavior có scope rõ, quản lý subscription và tháo handler đúng lifecycle. Không ghi một global mapping để giải quyết một bug nhỏ rồi không test các Entry/SearchBar khác trong app.

### 9.7. Những file riêng chưa đồng nghĩa hai app riêng hoàn toàn

Có ba mức cần ghi trong báo cáo: dùng wrapper có sẵn; thêm logic cấu hình/presentation theo platform; tự sở hữu native implementation. Chúng có chi phí và rủi ro khác nhau.

Nếu Android/iOS phải có UX khác, shared ViewModel có thể vẫn dùng được. Nếu cả hành vi người dùng, state machine và UI đều phân nhánh sâu, cần đo lại lợi ích giữ một màn hình chung. Màn hình ba note mới chỉ giúp quan sát dấu hiệu đầu tiên của sự phân nhánh, chưa định lượng được kiến trúc toàn sản phẩm.

## 10. Kịch bản thực thi bắt buộc trên Android và iOS

### 10.1. Reset fixture có chủ đích

Trước mỗi execution, ghi loại store đang dùng, xóa snapshot của riêng experiment nếu cần và mở app với fixture đúng ba note. Không gọi Preferences.Clear toàn app khi chỉ cần reset key của màn hình.

Precondition cần xác nhận:

```text
Query = ""
Visible IDs = [N01, N02, N03]
Selected ID = null
IsSharing = false
Fallback = hidden
Screen size/orientation = recorded
```

Nếu dùng Preferences và mở app đã có N03 selected từ run trước, đừng dùng kết quả đó làm bằng chứng command chọn N03 của run hiện tại đã chạy. Reset hoặc ghi state trước test rõ ràng.

### 10.2. Search “họp”

Nhập bằng bàn phím thật hoặc UI automation vào SearchBar. Đợi UI quiescent, kiểm cả số lượng và IDs:

- VisibleCountText phải là “2 ghi chú”.
- Có N02 và N03.
- Không có N01.
- Query raw là “họp”.
- Không tự chọn hàng đầu chỉ vì filter xong.

Nếu chỉ kiểm `VisibleNotes.Count == 2`, một bug có thể trả N01/N02 nhưng vẫn pass. Nếu chỉ kiểm hai title “Họp nhóm”, vẫn chưa xác minh unique identity.

### 10.3. Mở N03

Bấm row có ID N03 hoặc accessible name “Mở ghi chú N03, Họp nhóm”. Kiểm SelectedId=N03, detail body của N03 và dấu hiệu chọn ở row N03. Không tìm phần tử theo title đơn lẻ nếu test driver trả match đầu tiên.

Ghi command parameter vào trace test bằng ID fixture. Trong sản phẩm thật, không log raw nội dung note chỉ để kiểm dòng đang chọn. Automation locator nên dùng identity rõ, không dùng tọa độ hàng thứ hai làm assumption lâu dài.

### 10.4. Xoay portrait sang landscape

Giữ query “họp” và N03 selected, xoay thiết bị. Ghi sự thay đổi size/orientation thực, số lần tạo Page/ViewModel nếu instrumented và state sau layout.

Expected:

```text
Query raw = "họp"
Visible IDs = [N02, N03]
Selected ID = N03
Selected detail body = body N03
No additional open command caused by rotation
Share remains available for N03
```

Không chỉ so constructor count. Trên một cấu hình, rotation không tái tạo trang; trên cấu hình khác có thể có recreation. Điều cần chứng minh là hành vi yêu cầu vẫn giữ, đồng thời báo đúng loại transition đã quan sát.

### 10.5. Xoay trở lại và lặp

Xoay lại portrait rồi lặp thêm vài lần theo kế hoạch đã ghi. Mục đích là tìm double subscription, selection projection lỗi hoặc bố cục tích lũy sai, không suy ra tỷ lệ ổn định production từ một số lần nhỏ.

Kiểm keyboard nếu nó đang mở: có che nút Share, làm list mất hết chiều cao hoặc mất text nhập không? Lựa chọn có thể đúng trong ViewModel nhưng không còn thao tác được trên UI; hai kết quả này phải được ghi riêng.

### 10.6. Mở Share và hủy

Bấm chia sẻ N03. Xác minh payload fixture có ID N03, title “Họp nhóm” và đúng body N03. Khi system UI xuất hiện, hủy/dismiss bằng hành động phù hợp platform.

Sau khi quay lại app:

- Query raw vẫn “họp”.
- Visible IDs vẫn N02/N03.
- SelectedId vẫn N03.
- Không xuất hiện một detail khác cùng title.
- Không báo “đã gửi thành công” chỉ vì Task trả về.
- Nút Share có thể dùng lại khi action state đã hoàn tất hợp lệ.

Android Back đóng chooser và thao tác đóng activity sheet trên iOS có thể khác. Ghi exact action, không ép hai OS phải có cùng nút Cancel. Nếu mở ứng dụng đích rồi quay lại, đó là một nhánh khác với dismiss sheet ngay tại chỗ.

### 10.7. Unsupported và fallback

Thay gateway thật bằng fake trả Unsupported trong cấu hình test. Chạy lại từ “họp”, N03. Kiểm fallback hiện với đúng text N03, Query/SelectedId không đổi và nút Copy hoạt động qua fake/adapter phù hợp.

Sau đó test adapter thật trong môi trường có limitation nếu có thể tái hiện hợp lệ. Nếu không, ghi **UNSUPPORTED PATH: SIMULATED**. Đừng thay OS version label trong báo cáo để làm như đã gặp lỗi đó trên hardware.

Nếu Copy cũng fail, text vẫn hiện để xem/chọn thủ công. Không kết thúc ở một dialog “không hỗ trợ” chỉ có nút OK, vì yêu cầu là **hiển thị lựa chọn thay thế**, không chỉ giải thích thất bại.

### 10.8. Cùng thao tác không có nghĩa cùng hình thức

Bảng script logic chung:

| Bước | Android | iOS | Assertion chung |
| --- | --- | --- | --- |
| Nhập query | Android keyboard/IME | iOS keyboard | Query và tập IDs đúng |
| Mở N03 | Row command | Row command | Stable ID N03 |
| Xoay | Cấu hình Activity/window thực | Layout/orientation thực | State giữ đúng |
| Mở share | Android Sharesheet | Activity sheet/popover phù hợp | Payload đúng, UI mở được |
| Hủy | Back/dismiss tương ứng | Dismiss/Cancel tương ứng | State phía sau không đổi |
| Unsupported | Fake hoặc limitation có evidence | Fake hoặc limitation có evidence | Fallback dùng được |

Đánh giá parity theo outcome. Hình dáng chooser, ứng dụng nhận, animation và thời điểm native callback có thể khác mà yêu cầu người dùng vẫn được đáp ứng.

## 11. Kiểm thử tự động và fault injection của màn hình

### 11.1. Test logic không cần chạy MAUI UI

NoteSearch và state transitions có thể test bằng .NET test project. Những test này chứng minh filter, identity và action handling; chúng không chứng minh XAML được bind hoặc system share sheet hiện trên thiết bị.

```csharp
[Fact]
public void QueryHopReturnsBothDistinctIds()
{
    var actual = NoteFixture.Create()
        .Where(x => NoteSearch.Matches(x, "họp"))
        .Select(x => x.Id)
        .ToArray();

    Assert.Equal(new[] { "N02", "N03" }, actual);
}

[Fact]
public void DuplicateTitlesDoNotImplyDuplicateIdentity()
{
    var notes = NoteFixture.Create();
    Assert.Equal(notes[1].Title, notes[2].Title);
    Assert.NotEqual(notes[1].Id, notes[2].Id);
}
```

Test thứ hai xác nhận fixture đang có bẫy cần kiểm; assertion quan trọng của app vẫn là Open command chọn N03 đúng. Không viết nhiều test chỉ lặp getter để làm số lượng coverage trông lớn.

### 11.2. Fake share có thể giữ request đang chờ

```csharp
public sealed class ControlledShareGateway : INoteShareGateway
{
    private TaskCompletionSource<ShareOutcome>? _pending;
    public NoteSharePayload? LastPayload { get; private set; }
    public int RequestCount { get; private set; }

    public Task<ShareOutcome> RequestAsync(NoteSharePayload payload)
    {
        LastPayload = payload;
        RequestCount++;
        _pending = new(TaskCreationOptions.RunContinuationsAsynchronously);
        return _pending.Task;
    }

    public void Complete(ShareOutcome outcome) =>
        _pending!.TrySetResult(outcome);
}
```

Helper này cho test kiểm trạng thái trong lúc lời gọi chưa hoàn tất. Nó chỉ hỗ trợ một request pending theo invariant của command. Nếu mở rộng test concurrency ngoài invariant, helper cần từ chối request thứ hai hoặc lưu từng invocation; không dùng `_pending` overwrite để che một bug double invocation.

### 11.3. Test share completion không reset query/selection

```csharp
[Fact]
public async Task ShareReturnPreservesSearchAndSelectedId()
{
    var share = new ControlledShareGateway();
    var copy = new SuccessfulCopyFake();
    var state = new MemoryNotesScreenStateStore();
    var vm = new NotesViewModel(share, copy, state);
    vm.Query = "họp";
    vm.OpenNoteCommand.Execute("N03");

    var task = vm.ShareCommand.ExecuteAsync(null);
    Assert.True(vm.IsSharing);
    Assert.Equal("N03", share.LastPayload!.NoteId);

    share.Complete(ShareOutcome.ReturnedWithoutError);
    await task;

    Assert.Equal("họp", vm.Query);
    Assert.Equal("N03", vm.SelectedId);
    Assert.Equal(new[] { "N02", "N03" },
        vm.VisibleNotes.Select(x => x.Id).ToArray());
    Assert.False(vm.IsSharing);
}
```

`SuccessfulCopyFake` là helper trả true và có thể ghi text đã copy; triển khai vài dòng trong test project. Tên test dùng ShareReturn vì fake không biết người dùng đã cancel native UI. Device case thực hiện cancel riêng mới hoàn thành yêu cầu của tình huống.

### 11.4. Những lỗi phải inject

- Gateway trả Unsupported: fallback hiện và chứa payload N03.
- Gateway trả Failed: trạng thái nói lỗi, không đổi thành delivered.
- Clipboard trả false: text thủ công còn thấy.
- Restore snapshot selected ID không còn tồn tại: không chọn nhầm title trùng.
- Snapshot JSON hỏng: khởi tạo an toàn và có diagnostic thích hợp.
- Page chưa layout hoặc presenter không active: báo lỗi tích hợp có thể chẩn đoán.
- Rebind page vào cùng ViewModel: state giữ đúng, không double event.
- Tạo ViewModel mới với memory store được giữ: restore theo ID, không theo index.

Mỗi lỗi có expected state riêng. Không chỉ assert “không throw”; một app không throw nhưng silently chọn N02 vẫn fail.

## 12. Accessibility, layout và native expectation

### 12.1. AutomationId không thay accessible semantics

`AutomationId` giúp test tìm control trong nhiều harness, nhưng screen reader cần label, role, value, state và thứ tự focus phù hợp. Row N03 có title trùng N02 nên `SemanticProperties.Description` đưa ID vào câu đọc. Người dùng không nên phải đoán hai hàng “Họp nhóm” khác nhau bằng thứ tự xuất hiện.

Kiểm bằng TalkBack và VoiceOver:

- SearchBar nói rõ đang tìm theo tiêu đề và đọc text hiện tại.
- Row nói “Mở ghi chú N03, Họp nhóm”.
- Trạng thái chọn và detail thay đổi được announce ở mức không gây lặp.
- Nút Chia sẻ nói rõ đang chia sẻ ghi chú nào khi có thể.
- Fallback Editor có label, text đọc được và nút Sao chép/Đóng.
- Khi share sheet đóng, focus quay về control hợp lý theo platform.

Một label đẹp trên screenshot không chứng minh semantics. Ghi screen reader, OS, font scale và thao tác đã thực hiện.

### 12.2. Font lớn và text expansion

Fixture tiếng Việt có dấu, body N03 dài hơn N02. Kiểm font scale lớn, landscape, tablet và text expansion. Grid `Auto,Auto,*,Auto...` có thể khiến detail/fallback bị đẩy xuống ngoài vùng nhìn thấy; nếu vậy chọn ScrollView có cấu trúc hợp lý hoặc tách detail page.

Không bọc CollectionView trong ScrollView chỉ để làm toàn trang cuộn. Thử layout trước, đo vùng list và vùng chi tiết, rồi chọn cấu trúc. Nếu fallback mở ra thêm Editor, người dùng phải còn đường đóng và quay lại danh sách.

### 12.3. Keyboard và focus

Khi query “họp” còn đang focus, xoay hoặc mở share không được xóa text. Keyboard có thể tự ẩn khi system sheet mở; đó là hành vi hệ thống, không phải mất Query. Sau khi quay lại, test focus theo UX đã chọn, không ép bàn phím mở lại nếu không có lý do.

Nếu dùng Button trong DataTemplate, kiểm keyboard/remote navigation trên tablet hoặc thiết bị hỗ trợ bàn phím. Không dùng màu viền là dấu hiệu chọn duy nhất; SelectionText và accessibility state phải cho biết N03.

### 12.4. System UI không phải một phần layout chung

Share sheet/chooser có kích thước, animation và vị trí do OS hoặc ứng dụng hệ thống quyết định. Bài kiểm tra payload, khả năng mở/hủy và state sau quay lại; không pixel-compare Android chooser với iOS activity sheet.

Đối với iPad, popover cần anchor hợp lệ. Đối với Android, Sharesheet/chooser hiển thị target do hệ thống quyết định. Nếu không có target hoặc gateway báo Unsupported, fallback của app là nguồn thao tác thay thế.

## 13. Ma trận lỗi và quan sát theo nền tảng

### 13.1. Lỗi có thể xuất hiện trên cả hai

| Vùng | Triệu chứng | Cách chẩn đoán |
| --- | --- | --- |
| Binding | Count/label không đổi | Kiểm property notification, `x:DataType`, BindingContext |
| Identity | Bấm N03 mở N02 | Kiểm CommandParameter/ID, không dùng title/index |
| State lifetime | Query mất sau page recreate | Log instance/lifetime, store policy |
| Async command | Spinner còn chạy | Kiểm finally, cancellation và exception |
| Fallback | Unsupported chỉ hiện thông báo | Kiểm `ShowFallback`, text snapshot, action thay thế |
| Accessibility | Hai hàng không phân biệt | Kiểm semantic description có ID |
| Layout | Nút bị đẩy khỏi viewport | Kiểm font scale/orientation/measure |
| Test | PASS với wrong rows | Assert exact ID set, không chỉ count/title |

### 13.2. Android-specific checks

- Ghi API level/device, Activity/window transition và keyboard/IME.
- Kiểm Back đóng chooser hoặc rời app theo script, rồi state trở lại.
- Kiểm danh sách app nhận share; môi trường không có target là một điều kiện riêng.
- Kiểm process/background nếu chạy cold relaunch extension; MAUI singleton không đủ.
- Kiểm safe area/status bar và font scale trên thiết bị mục tiêu.
- Nếu dùng native spike, `Platform.CurrentActivity` có thể null khi không còn Activity; gateway phải có lỗi chẩn đoán, không giữ reference cũ.

### 13.3. iOS-specific checks

- Ghi iOS version, device/simulator, scene/window state và orientation.
- Kiểm activity sheet cancel/dismiss, presenter active và popover trên iPad.
- Kiểm scene background/foreground và page/view model lifetime theo cấu hình.
- Kiểm Dynamic Type, VoiceOver, safe area và keyboard.
- Nếu mở native controller, kiểm completion/presenter disposal và không giữ UIViewController trong singleton.
- Nếu chưa có macOS/Xcode/device, đánh dấu iOS execution BLOCKED với nguyên nhân cụ thể.

### 13.4. Lỗi “MAUI khác nhau” cần phân loại

Một khác biệt có thể đến từ:

1. OS native behavior (chooser, keyboard, scene).
2. MAUI handler/abstraction.
3. ViewModel/binding của app.
4. Device/OEM/configuration.
5. Test harness hoặc script.

Tạo một repro tối thiểu: cùng fixture, cùng query, bỏ share nếu lỗi filter, hoặc dùng fake gateway nếu lỗi state. Chỉ kết luận framework sau khi loại trừ code/state/harness.

## 14. Bảng thời gian triển khai và effort ledger

Bảng dưới là **kế hoạch ước lượng fixture**, không phải số giờ đã làm thật. Khi nộp, thay cột Observed bằng time log và ghi người thực hiện/toolchain.

| Giai đoạn | Android | iOS | Dùng chung | Deliverable |
| --- | ---: | ---: | ---: | --- |
| Chốt fixture/state contract | 1.0h | 1.0h | 2.0h | IDs, search policy, invariants |
| Tạo model/ViewModel/commands | 1.0h | 1.0h | 4.0h | Shared C# state + tests |
| XAML/layout/bindings | 1.5h | 1.5h | 3.0h | NotesPage.xaml |
| DI + fake gateways | 0.5h | 0.5h | 2.0h | Testable composition root |
| Share/Clipboard integration | 1.5h | 2.0h | 1.5h | Real adapter + fallback |
| Rotation/lifecycle state | 1.0h | 1.0h | 2.0h | Restore policy/evidence |
| Accessibility/layout | 1.5h | 1.5h | 2.0h | TalkBack/VoiceOver runs |
| Automated tests | 2.0h | 2.0h | 3.0h | Unit/UI/fault tests |
| Build/device setup | 1.0h | 2.5h | 1.5h | Environment ledger |
| Report/triage | 1.0h | 1.0h | 2.0h | Findings/decision |
| **Tổng ước lượng** | **12.0h** | **14.0h** | **23.0h** | **49.0h fixture** |

Các con số không dùng để chứng minh MAUI nhanh hơn native. Chúng chỉ giúp phân tách effort shared so với phần target. iOS có thể tốn thêm setup/signing/remote Mac trong môi trường nhóm; Android có thể tốn thêm device/OEM matrix. Hãy ghi khoảng và uncertainty nếu chưa có log.

### 14.1. Time log tối thiểu

```text
RUN / TASK ID:
PERSON / ROLE:
START / END (timezone):
PLATFORM / DEVICE:
TOOLCHAIN / PACKAGE VERSIONS:
INTENDED OUTPUT:
OBSERVED OUTPUT:
BLOCKER / REWORK:
EVIDENCE ID:
```

Không tính thời gian đọc docs thành “implementation speed” nếu các phương án được chuẩn bị khác nhau. Nếu một nền tảng bị BLOCKED vì thiếu máy, ghi thời gian chờ riêng và không đặt nó bằng zero.

## 15. Báo cáo lỗi theo Android và iOS

### 15.1. Mẫu defect

```text
DEFECT ID:
PLATFORM / OS / DEVICE:
APP BUILD / COMMIT:
STATE BEFORE:
EXACT ACTION:
EXPECTED:
OBSERVED:
VISIBLE IDs:
SELECTED ID:
QUERY:
SHARE OUTCOME:
REPRO RATE:
EVIDENCE:
SUSPECTED LAYER: XAML / VM / ADAPTER / OS / HARNESS
WORKAROUND:
STATUS: OPEN / FIXED / NOT_REPRODUCED / BLOCKED
```

Một defect phải có `SELECTED ID` và `VISIBLE IDs` để phân biệt lỗi identity với lỗi hiển thị. Nếu share fail, ghi gateway outcome và điều kiện presenter/target apps; không ghi “không hoạt động” chung chung.

### 15.2. Lỗi ví dụ và cách phân loại

| Tình huống fixture | Android report | iOS report | Lớp nghi ngờ |
| --- | --- | --- | --- |
| Sau “họp” chỉ còn 1 row | N02 hoặc N03 mất | N02 hoặc N03 mất | Filter/notification |
| Bấm N03 mở body N02 | CommandParameter lỗi | CommandParameter lỗi | Shared VM/XAML |
| Xoay mất N03 | Activity/page recreate | Scene/page recreate | State store/lifetime |
| Hủy share đổi query | Back/chooser return | Activity sheet return | Lifecycle/command |
| Không mở share | No target/Activity null | Presenter/popover/permission | Adapter/environment |
| Fallback không copy | Clipboard unavailable | Clipboard unavailable | Platform service |
| Font lớn che nút | Window/measure/OEM | Dynamic Type/safe area | Layout/OS |

Bảng phân loại chỉ là khung triage. Phải lấy log/state/evidence thật trước khi kết luận layer.

### 15.3. Không sửa lỗi bằng reset state mù

Ví dụ, khi bấm N03 mở sai, đặt `SelectedId = null` sau mỗi query sẽ làm lỗi biến mất trên screenshot nhưng phá yêu cầu giữ lựa chọn. Sửa tại identity và binding path, rồi thêm regression test exact ID.

Khi cancel share đổi query, không gọi `Reload()` chung mà không biết nó đọc state nào. Trace payload, Query, SelectedId trước/sau và lifecycle events để tìm callback đang ghi đè.

## 16. Kiểm thử device và test plan 32 ca

Các mã **MAUI-01…MAUI-32** là thiết kế test, mặc định **NOT_RUN**. Chỉ đánh PASS khi đã chạy build/thiết bị/harness cụ thể; không coi code snippet là execution.

| Mã | Ca kiểm thử | Expected |
| --- | --- | --- |
| MAUI-01 | Catalog fixture tạo đúng 3 IDs | N01/N02/N03 duy nhất |
| MAUI-02 | Hai title trùng | N02 ≠ N03 về ID |
| MAUI-03 | Query rỗng | Visible [N01,N02,N03] |
| MAUI-04 | Query “họp” | Visible [N02,N03] |
| MAUI-05 | Query “ HỌP ” | Visible [N02,N03], raw giữ nguyên input |
| MAUI-06 | Query “hop” | Không match mặc định |
| MAUI-07 | Query bỏ dấu/Unicode fixture | Kết quả theo normalization policy |
| MAUI-08 | Command mở N03 | SelectedId=N03, body N03 |
| MAUI-09 | Command unknown ID | Không đổi selection, diagnostic |
| MAUI-10 | Filter sau khi chọn N03 | Theo policy, state N03 giữ |
| MAUI-11 | Xóa filter | N03 hiện lại với selected projection |
| MAUI-12 | Restore selected N03 | N03, không N02 |
| MAUI-13 | Restore unknown ID cùng title | Selection null, không đoán |
| MAUI-14 | Save/load corrupt snapshot | Safe default + diagnostic |
| MAUI-15 | Share payload | NoteId=N03, body đúng |
| MAUI-16 | Share đang pending | Nút/command không double invoke |
| MAUI-17 | Share returned without error | State query/selection giữ |
| MAUI-18 | Share Unsupported fake | Fallback visible, payload đúng |
| MAUI-19 | Share Failed fake | Fallback/error, không delivered giả |
| MAUI-20 | Clipboard success | Status phản ánh copy |
| MAUI-21 | Clipboard failure | Text thủ công còn xem/chọn |
| MAUI-22 | Page chưa layout | Context error rõ, không dùng geometry cũ |
| MAUI-23 | iPad popover bounds | Anchor hợp lệ, không crash |
| MAUI-24 | Android no target app | Unsupported path/alternative |
| MAUI-25 | Rotation query | Query “họp” giữ |
| MAUI-26 | Rotation selected ID | N03 giữ |
| MAUI-27 | Rotation detail | Body N03 giữ |
| MAUI-28 | Dismiss share | Không reset state |
| MAUI-29 | Android Back from chooser | State đúng sau return |
| MAUI-30 | iOS cancel activity sheet | State đúng sau return |
| MAUI-31 | Font scale/landscape | List/detail/action usable |
| MAUI-32 | Screen reader | N02/N03 phân biệt, task hoàn tất |

### 16.1. Device matrix tối thiểu

| Target | Build | Test focus |
| --- | --- | --- |
| Android minimum API emulator | Release-like | XAML/filter/rotation |
| Android physical current API | Release-like | Share chooser, keyboard, lifecycle |
| Android low-memory/OEM nếu support | Release-like | Layout/recreate/resource |
| iOS minimum target simulator/device | Release-like | XAML/state/rotation |
| iOS current physical device | Release-like | Activity sheet, orientation, keyboard |
| iPad nếu support | Release-like | Popover anchor/size |

Nếu chỉ có simulator, gắn BLOCKED cho physical share/lifecycle claims cần hardware. Không biến test plan thành PASS bằng cách đổi support matrix sau khi thiếu thiết bị.

### 16.2. Execution ledger

```text
TEST ID:
PLATFORM / MODEL / OS:
APP BUILD / COMMIT:
START STATE:
ACTION TRACE:
EXPECTED:
OBSERVED:
VISIBLE IDS / SELECTED ID:
QUERY:
SHARE OUTCOME / FALLBACK:
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / NOT_REPRODUCED
EVIDENCE:
REVIEWER:
```

Một dòng ledger cho mỗi platform execution. Nếu Android PASS và iOS BLOCKED, tổng kết phải giữ hai trạng thái riêng.

## 17. Thêm một hành động mới để đo khả năng bảo trì

Đề yêu cầu báo cáo thay đổi cần làm để thêm hành động, vì thế không dừng ở việc đếm shared files. Chọn một yêu cầu nhỏ có thể đi qua cùng boundary và ghi những nơi phải sửa, những test phải chạy lại và phần native còn chưa biết.

### 17.1. Hành động mở rộng: sao chép ghi chú đang chọn

Baseline đã có CopyFallbackCommand cho trường hợp share lỗi. Hành động mới là nút **“Sao chép ghi chú đang chọn”** dùng trực tiếp khi có selection, không cần chờ Unsupported. Nó dùng cùng ITextCopyGateway, nhưng có command, can-execute và status riêng.

Thay đổi cần thiết:

1. Thêm CopySelectedCommand vào ViewModel.
2. CanExecute yêu cầu SelectedNote tồn tại và action policy cho phép.
3. Tạo payload từ snapshot SelectedNote theo ID, dùng cùng text formatter.
4. Gọi copy gateway và đặt status theo kết quả.
5. Thêm Button XAML binding command.
6. Thêm unit test N03 cùng title N02 và clipboard-failure test.
7. Chạy lại layout/screen-reader/device clipboard trên hai OS.

Không phải sửa NoteSearch hay đổi dữ kiện N01/N02/N03. Nếu adapter clipboard đã đáp ứng contract, không viết thêm native code chỉ để có một file mới.

### 17.2. Tách formatter để tránh hai kiểu text khác nhau

```csharp
public static class NoteTextFormatter
{
    public static string Format(Note note) =>
        $"{note.Id} · {note.Title}\n{note.Body}";
}
```

Share command và copy command cùng gọi formatter. Đây là logic dùng chung có giá trị: sửa format một lần và kiểm bằng cùng fixture. Nó không phụ thuộc XAML hoặc API thiết bị.

Nếu product muốn nội dung share khác nội dung copy, tạo hai format có tên/contract riêng; không dùng một boolean không rõ nghĩa rồi đưa cả behavior vào adapter native. Format thuộc quyết định dữ liệu trình bày, không thuộc khả năng của OS.

### 17.3. Command mới và ảnh hưởng notification

```csharp
// Thành viên thêm vào cùng NotesViewModel sau khi áp thay đổi.
public IAsyncRelayCommand CopySelectedCommand { get; }

private async Task CopySelectedAsync()
{
    if (SelectedNote is not { } note) return;
    var text = NoteTextFormatter.Format(note);
    var copied = await _copyGateway.TryCopyAsync(text);
    StatusMessage = copied
        ? $"Đã sao chép ghi chú {note.Id}."
        : "Không sao chép tự động được.";
}
```

Khởi tạo command trong constructor với CanExecute phù hợp và gọi NotifyCanExecuteChanged ở RefreshSelectionProjection. Đoạn này là delta cần ghép vào lớp hiện có, không phải một lớp thứ hai hoàn chỉnh. Nếu action mới có running state, thêm state đó với lifetime đúng và test double invocation.

Nút XAML chỉ cần binding:

```xml
<Button Text="Sao chép ghi chú đang chọn"
        Command="{Binding CopySelectedCommand}"
        AutomationId="copy-selected-note" />
```

Một command thêm được bằng ít dòng chưa đủ chứng minh khả năng bảo trì. Quan sát xem thay đổi có buộc chỉnh native adapter, handler, registration, test harness và accessibility không. Ghi tổng effort đến khi chạy được ở cả hai target.

### 17.4. Khi hành động mới không dùng lại được gateway

Nếu yêu cầu mới là lưu ảnh vào thư viện, chụp camera hoặc tạo calendar event, ITextCopyGateway không phù hợp. Tạo capability interface riêng với permission, cancellation và lifetime theo tác vụ đó; không thêm method tùy ý vào một `IDeviceService` khổng lồ.

Ví dụ “Lưu ảnh” có thể cần quyền, file ownership và kiểu media. Màn hình hiện tại chỉ chứng minh pattern inject service; không chứng minh adapter mới đã có hoặc một API chung giữ được toàn bộ semantics. Mở một thử nghiệm hẹp cho capability mới và ghi ranh giới native cần sở hữu.

### 17.5. Bảng change impact phải nộp

| Vùng | Copy selected | Capability mới có permission |
| --- | --- | --- |
| Model | Thường không đổi | Có thể thêm typed payload |
| ViewModel | Command/status/can-execute | Workflow và permission state |
| XAML | Nút/accessible label/layout | UI lý do/quyền/fallback |
| Service contract | Dùng lại ITextCopyGateway | Interface mới |
| Adapter chung | Dùng lại nếu đủ | Kiểm API MAUI/plugin |
| Native code/config | Có thể 0 dòng mới | Có thể cần Android/iOS riêng |
| Tests | ID/payload/failure/UI | Permission/lifecycle/device matrix |
| Báo cáo | Effort thực, lỗi từng target | Unknown và native owner |

Đây là cách đánh giá mức thay đổi cần làm, không phải lời hứa mọi action đều có cùng chi phí như copy text.

## 18. Bài tập và tự đối chiếu

Các nhánh A–F độc lập, dùng cùng fixture N01/N02/N03 nhưng lỗi không cộng dồn. Hoàn thành đề trước khi đọc phần trả lời để tự kiểm thiết kế.

### 18.1. Đề A — Title làm key

Một implementation lưu `SelectedTitle="Họp nhóm"`. Khi xoay, nó gọi `notes.First(x => x.Title == SelectedTitle)` và mở N02. Hãy thay state và restore algorithm, nêu assertion chứng minh đã sửa đúng.

**Tự đối chiếu:** lưu SelectedId=N03, tạo catalog trước và lookup đúng ID. Sau xoay assert ID N03, body N03 và Query “họp”; kiểm title chưa đủ. Không đổi fixture thành title khác nhau vì điều đó loại bỏ bẫy mà đề cần kiểm.

### 18.2. Đề B — Notification thiếu

Query trong debugger đã là “họp”; VisibleNotes còn hai row, nhưng label vẫn “3 ghi chú”. Thêm OnPropertyChanged(Query) có chắc sửa được không? Nêu dependency và test cần chạy.

**Tự đối chiếu:** VisibleCountText phụ thuộc VisibleNotes.Count, nên khi collection thay đổi phải notify đúng property hoặc expose một observable count/state khác. Notification Query không tự nói với binding engine rằng mọi getter khác cũng đổi. Test ViewModel notification và UI count label, giữ exact ID assertion.

### 18.3. Đề C — Share boolean

Adapter trả true sau `RequestAsync`, ViewModel đặt “Đã gửi thành công” và clear selection. Hãy viết lại outcome/status và nêu hai bằng chứng còn thiếu để gọi delivered.

**Tự đối chiếu:** outcome ReturnedWithoutError hoặc type có semantics rõ, status trung tính; Query/SelectedId không reset. Cần API native/ứng dụng đích có contract quan sát phù hợp và receipt về tác động cuối nếu sản phẩm yêu cầu. Mở chooser hay chọn target không tự chứng minh dữ liệu đã tới server của ứng dụng nhận.

### 18.4. Đề D — Unsupported không có lối ra

Fake gateway trả Unsupported; app hiện alert “Thiết bị không hỗ trợ” có một nút OK. Vì sao chưa đạt yêu cầu? Thiết kế fallback mà không tự động đưa dữ liệu vào clipboard.

**Tự đối chiếu:** yêu cầu có lựa chọn thay thế. Hiện text N03, nút Copy chủ động và đường xem/chọn thủ công nếu copy fail. Không tự copy khi share lỗi; người dùng chọn action chuyển dữ liệu. Test text snapshot, hai state cần giữ và clipboard result.

### 18.5. Đề E — Singleton giải quyết mọi recovery?

Nhóm dùng singleton NotesViewModel, rotation pass rồi ghi “khôi phục sau mọi restart”. Hãy giới hạn kết luận và thiết kế test mới nếu muốn cold relaunch.

**Tự đối chiếu:** singleton chỉ sống trong container/process hiện tại. Báo rotation đã chạy trên target và page lifetime đã quan sát. Cold relaunch cần state store bền vững, versioned snapshot, validation ID, process mới và test observed data. Không phục hồi một share Task hoặc tự mở lại system sheet.

### 18.6. Đề F — Native callback không đồng nhất

iOS adapter quan sát được completion của một activity; Android adapter chỉ biết chooser đã được mở trong baseline. Nhóm muốn trả cùng `SharedSuccessfully=true`. Hãy thiết kế contract trung thực và kết luận về chi phí riêng.

**Tự đối chiếu:** giữ outcome tối thiểu chung hoặc trả typed outcome có origin/capability, không nâng Android observation thành guarantee iOS và ngược lại. Ghi phần adapter/callback riêng, maintenance/test cost và những phần state/XAML vẫn chia sẻ. Đây là evidence về một boundary cụ thể, chưa phải lý do tự động chọn hoặc loại MAUI toàn app.

## 19. Điều kiện chọn MAUI sau màn hình này

### 19.1. Điều kiện có thể xem là tín hiệu tích cực

MAUI là ứng viên phù hợp cho nhóm trong phạm vi này nếu:

- Nhóm sở hữu C#/XAML và debug được Android/iOS integration khi cần.
- Màn hình tìm kiếm/chọn theo ID đạt cùng outcome trên target bắt buộc.
- Binding/notification có cấu trúc dễ kiểm và lỗi không bị che sau reflection/runtime behavior.
- Share wrapper và fallback đáp ứng requirement text-share mà không cần nhiều nhánh app riêng.
- Rotation/layout/accessibility đạt trên cấu hình đã thử.
- Native build/toolchain có thể tái lập và có owner.
- Effort log cho thấy lợi ích shared state/XAML còn sau khi tính test/debug/platform work.

Mỗi điều kiện cần status và evidence ID. Nếu chưa chạy thì là NOT_RUN/UNKNOWN, không là một lợi ích được chứng minh chỉ vì code mẫu đã tồn tại.

### 19.2. Điều kiện cần đổi ranh giới hoặc thử thêm

Nếu XAML chung tạo chi phí layout/accessibility riêng lớn, thử giữ shared state và dùng presentation khác cho một screen khó. Nếu share wrapper thiếu outcome quan trọng, giữ gateway interface và thêm native adapter có owner. Nếu toolchain iOS bị chặn, giải quyết môi trường hoặc đánh giá rủi ro đó trước khi nói về velocity.

Nếu mọi feature mới cần nhiều điều kiện platform rải trong ViewModel, ranh giới hiện tại có thể đang sai. Chuyển OS policy vào adapter, tách typed state và đo lại change impact. Nếu sau khi tách vẫn có hai workflow rất khác, shared UI có thể không còn là mức chia sẻ phù hợp.

### 19.3. Những điều màn hình ba note chưa chứng minh

| Chưa biết | Vì sao không suy ra từ thử nghiệm này? | Bằng chứng tiếp theo |
| --- | --- | --- |
| List lớn/ảnh nặng | Chỉ có ba text rows | Dataset/scroll/memory benchmark riêng |
| Offline persistence nghiệp vụ | Fixture local, snapshot UI nhỏ | Database/transaction/crash tests |
| Background sync | Không có queue/network worker | Native scheduler + durable work POC |
| Auth/account isolation | Không có session/account | Account-switch/security slice |
| Camera/BLE/location | Không gọi capability đó | Device/permission/interrupt tests |
| Cold startup/performance toàn app | Một page không đại diện dependency graph | Release workload đo lặp |
| Store release/upgrade | Chưa phát hành hoặc migrate | Signed pipeline/upgrade tests |
| Bảo trì dài hạn | Chưa qua nhiều framework/OS upgrade | Upgrade exercise và effort theo release |
| Mọi thiết bị iOS/Android | Matrix chỉ có target đã chọn | Coverage theo product support policy |

Một kết luận đúng mức nói rõ màn hình giúp kiểm cơ chế gì. Không viết “MAUI phù hợp cho toàn bộ sản phẩm” khi chưa biết các capability chi phối sản phẩm đó.

### 19.4. Mẫu kết luận có evidence

```text
DECISION SCOPE: thu-nghiem-maui, một màn hình ba ghi chú
ANDROID RESULT: [status + build/device/evidence]
IOS RESULT: [status + build/device/evidence]
SHARED PARTS: [XAML, model/state, filter/commands]
PLATFORM PARTS: [wrapper/config/adapters thực tế]
STATE RESULT: [họp -> N02/N03; selected N03 qua rotation]
SHARE RESULT: [payload, dismiss, fallback; semantics có giới hạn]
EFFORT: [observed shared/Android/iOS/setup/debug/test]
NEW ACTION COST: [change impact và observed time]
MAUI CHOICE: CONTINUE / ADAPT BOUNDARY / EXTEND EXPERIMENT / STOP
REASONS: [evidence IDs]
UNKNOWN: [không suy thành PASS]
NEXT TEST: [câu hỏi, target, owner, exit condition]
```

CONTINUE nghĩa là tiếp tục trong phạm vi đã chứng minh và có kế hoạch đóng unknown; nó không đổi artifact lab thành production-ready. STOP cũng cần lý do cụ thể của screen/target/constraint, không biến một bug binding do app thành kết luận mọi MAUI app đều fail.

## 20. Deliverables và tiêu chí hoàn thành bài thực hành

### 20.1. Bộ nộp tối thiểu

1. XAML của màn hình, đánh dấu SearchBar/list/command bindings.
2. Model/row/view-model và sơ đồ state ownership.
3. Gateway share/copy, DI registration và phần platform-aware/native thực sự dùng.
4. Screenshot hoặc recording trước/sau query, mở N03 và rotation.
5. Evidence hủy share trên Android/iOS, state trước/sau.
6. Unsupported-path test có nhãn SIMULATED hoặc DEVICE đúng nguồn.
7. Time log và bảng effort shared/Android/iOS.
8. Defect ledger từng platform với exact IDs/query.
9. Change-impact report cho hành động mới.
10. Kết luận chọn MAUI đúng phạm vi, ghi unknown và bước kiểm tiếp theo.

Không nộp signing secrets, token, dữ liệu người dùng thật hoặc recording có thông tin cá nhân. Fixture được cung cấp đã đủ cho mọi assertion bắt buộc của screen.

### 20.2. Rubric đánh giá

| Tiêu chí | Trọng số | Evidence cần có |
| --- | ---: | --- |
| XAML/binding/notification | 20% | Typed paths, đúng context, UI cập nhật |
| Identity/state qua rotation | 25% | N03 đúng ID/body, Query giữ |
| Share/fallback contract | 20% | Snapshot đúng, dismiss không reset, alternative |
| Android/iOS integration | 15% | Target runs và platform mapping |
| Effort/defect/change impact | 10% | Time log, triage, action mới |
| Kết luận và giới hạn | 10% | Điều kiện chọn MAUI, unknown trung thực |

Hard gates của bài là đúng fixture, search “họp” ra N02/N03, mở N03 giữ đúng qua rotation, cancel share không mất query/selection và có fallback thao tác được. Nếu một target bắt buộc chưa chạy, ghi incomplete/BLOCKED cho target đó; điểm trình bày không thay được evidence.

### 20.3. Readiness của implementation minh họa

Code trong bài đã chỉ ra các boundary nhưng cần ghép namespace/import/project target, pin package/toolchain và hoàn thiện error/presentation policy trong app thật. Helpers test và native spikes không phải một project đã build. Các layout edge cases, Preferences failure, multi-window và native outcome nằm trong danh sách kiểm chủ động, không được tự đánh PASS.

Thử nghiệm `thu-nghiem-maui` có giá trị khi người học giải thích được **N03 đi qua binding, command, state restore và share payload như thế nào**, đồng thời đo được chi phí giữ contract đó trên Android/iOS. Mức chia sẻ có lợi được thể hiện ở behavior đúng và change impact quan sát được, không chỉ ở việc có một file XAML.
